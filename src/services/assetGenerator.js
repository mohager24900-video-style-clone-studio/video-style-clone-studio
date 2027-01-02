import fs from 'fs/promises';
import path from 'path';

const IMAGE_BASE = 'https://image.pollinations.ai/prompt/';

function safePlanId(value) {
  const id = path.basename(String(value || '')).replace(/[^a-zA-Z0-9_-]/g, '');
  if (!id || id !== value) throw new Error('معرّف الخطة غير صالح.');
  return id;
}

async function readManifest(planId) {
  const file = path.resolve('outputs', 'assets', planId, 'manifest.json');
  try { return JSON.parse(await fs.readFile(file, 'utf8')); }
  catch (error) { if (error.code === 'ENOENT') return null; throw error; }
}

async function writeManifest(planId, manifest) {
  const dir = path.resolve('outputs', 'assets', planId);
  await fs.mkdir(dir, { recursive: true });
  await fs.writeFile(path.join(dir, 'manifest.json'), JSON.stringify(manifest, null, 2), 'utf8');
}

export async function generateSceneAssets({ planId }) {
  const safeId = safePlanId(planId);
  const record = JSON.parse(await fs.readFile(path.resolve('outputs', `${safeId}.json`), 'utf8'));
  const scenes = record?.plan?.scenes;
  if (!Array.isArray(scenes) || scenes.length === 0) throw new Error('لا توجد مشاهد في الخطة.');

  const assetsDir = path.resolve('outputs', 'assets', safeId);
  await fs.mkdir(assetsDir, { recursive: true });
  const aspectRatio = record.plan.aspect_ratio || '16:9';
  const [width, height] = aspectRatio === '9:16' ? [768, 1344] : [1280, 720];
  const previous = await readManifest(safeId);
  const results = [];

  for (const scene of scenes) {
    const number = Number(scene.scene_number);
    if (!Number.isInteger(number) || number < 1) continue;
    const prompt = [record.plan.style_lock, scene.image_prompt, scene.negative_prompt].filter(Boolean).join(', ');
    if (!prompt.trim()) {
      results.push({ scene: number, status: 'error', error: 'مشهد بلا image_prompt.' });
      continue;
    }
    const old = previous?.assets?.find((item) => item.scene === number);
    if (old && ['approved', 'rejected'].includes(old.reviewStatus)) {
      results.push(old);
      continue;
    }
    const url = `${IMAGE_BASE}${encodeURIComponent(prompt)}?width=${width}&height=${height}&nologo=true`;
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(120000) });
      if (!response.ok) throw new Error(`Image provider HTTP ${response.status}`);
      const bytes = Buffer.from(await response.arrayBuffer());
      if (!bytes.length) throw new Error('مزود الصور أعاد ملفاً فارغاً.');
      const filename = `scene_${String(number).padStart(2, '0')}.jpg`;
      await fs.writeFile(path.join(assetsDir, filename), bytes);
      results.push({ scene: number, status: 'generated', reviewStatus: 'pending', filename, url: `/generated-assets/${safeId}/${filename}` });
    } catch (error) {
      results.push({ scene: number, status: 'error', error: error.message });
    }
  }

  const manifest = { planId: safeId, createdAt: previous?.createdAt || new Date().toISOString(), updatedAt: new Date().toISOString(), assets: results };
  await writeManifest(safeId, manifest);
  return manifest;
}

export async function reviewSceneAsset({ planId, sceneNumber, decision }) {
  const safeId = safePlanId(planId);
  if (!Number.isInteger(Number(sceneNumber)) || Number(sceneNumber) < 1) throw new Error('رقم المشهد غير صالح.');
  if (!['approved', 'rejected'].includes(decision)) throw new Error('قرار المراجعة غير صالح.');
  const manifest = await readManifest(safeId);
  if (!manifest) throw new Error('لم يتم العثور على أصول هذه الخطة.');
  const asset = manifest.assets.find((item) => item.scene === Number(sceneNumber));
  if (!asset || asset.status !== 'generated') throw new Error('لم يتم العثور على صورة صالحة لهذا المشهد.');
  asset.reviewStatus = decision;
  asset.reviewedAt = new Date().toISOString();
  manifest.updatedAt = new Date().toISOString();
  await writeManifest(safeId, manifest);
  return asset;
}

export async function getSceneAssets({ planId }) {
  const safeId = safePlanId(planId);
  return await readManifest(safeId) || { planId: safeId, assets: [] };
}
