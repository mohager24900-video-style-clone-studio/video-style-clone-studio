import fs from 'fs/promises';
import path from 'path';

function safeId(value) {
  const id = String(value || '');
  if (!/^[a-zA-Z0-9_-]+$/.test(id)) throw new Error('معرّف الخطة غير صالح.');
  return id;
}

export async function getProductionPreflight({ planId }) {
  const id = safeId(planId);
  const outputDir = path.resolve('outputs');
  const planPath = path.join(outputDir, `${id}.json`);
  const assetsDir = path.join(outputDir, 'assets', id);
  const manifestPath = path.join(assetsDir, 'manifest.json');

  const planRecord = JSON.parse(await fs.readFile(planPath, 'utf8'));
  const scenes = planRecord?.plan?.scenes;
  if (!Array.isArray(scenes) || scenes.length === 0) {
    throw new Error('الخطة لا تحتوي على مشاهد صالحة.');
  }

  let manifest;
  try {
    manifest = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
  } catch (error) {
    if (error.code === 'ENOENT') {
      return {
        planId: id,
        ready: false,
        expectedScenes: scenes.length,
        approvedCount: 0,
        missingScenes: scenes.map((scene) => Number(scene.scene_number)).filter(Number.isInteger).sort((a, b) => a - b),
        approvedAssets: [],
        message: 'لا يوجد ملف مراجعة للأصول لهذه الخطة.'
      };
    }
    throw error;
  }

  const approvedAssets = [];
  const missingScenes = [];
  const sceneNumbers = scenes.map((scene) => Number(scene.scene_number))
    .filter((number) => Number.isInteger(number) && number > 0)
    .sort((a, b) => a - b);

  for (const sceneNumber of sceneNumbers) {
    const asset = manifest.assets?.find((item) =>
      Number(item.scene) === sceneNumber &&
      item.status === 'generated' &&
      item.reviewStatus === 'approved'
    );
    if (!asset || typeof asset.filename !== 'string' || path.basename(asset.filename) !== asset.filename) {
      missingScenes.push(sceneNumber);
      continue;
    }

    const filePath = path.join(assetsDir, asset.filename);
    try {
      await fs.access(filePath);
      approvedAssets.push({
        scene: sceneNumber,
        filename: asset.filename,
        url: `/generated-assets/${id}/${encodeURIComponent(asset.filename)}`
      });
    } catch {
      missingScenes.push(sceneNumber);
    }
  }

  return {
    planId: id,
    ready: missingScenes.length === 0 && approvedAssets.length === scenes.length,
    expectedScenes: scenes.length,
    approvedCount: approvedAssets.length,
    missingScenes,
    approvedAssets,
    message: missingScenes.length === 0 && approvedAssets.length === scenes.length
      ? 'جميع صور المشاهد موجودة ومعتمدة؛ الخطة جاهزة لمرحلة التجميع.'
      : 'لم تكتمل الموافقة على جميع صور المشاهد أو أن بعض الملفات غير موجودة.'
  };
}
