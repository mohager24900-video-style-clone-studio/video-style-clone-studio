import fs from 'fs/promises';
import path from 'path';

const IMAGE_BASE = 'https://image.pollinations.ai/prompt/';

export async function generateSceneAssets({ planId }) {
  const safeId = path.basename(String(planId || '')).replace(/[^a-zA-Z0-9_-]/g, '');
  if (!safeId || safeId !== planId) throw new Error('معرّف الخطة غير صالح.');

  const planPath = path.resolve('outputs', `${safeId}.json`);
  const record = JSON.parse(await fs.readFile(planPath, 'utf8'));
  const scenes = record?.plan?.scenes;
  if (!Array.isArray(scenes) || scenes.length === 0) throw new Error('لا توجد مشاهد في الخطة.');

  const assetsDir = path.resolve('outputs', 'assets', safeId);
  await fs.mkdir(assetsDir, { recursive: true });
  const aspectRatio = record.plan.aspect_ratio || '16:9';
  const [width, height] = aspectRatio === '9:16' ? [768, 1344] : [1280, 720];
  const results = [];

  for (const scene of scenes) {
    const number = Number(scene.scene_number);
    if (!Number.isInteger(number) || number < 1) continue;
    const prompt = [record.plan.style_lock, scene.image_prompt, scene.negative_prompt]
      .filter(Boolean).join(', ');
    if (!prompt.trim()) {
      results.push({ scene: number, status: 'error', error: 'مشهد بلا image_prompt.' });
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
      results.push({ scene: number, status: 'generated', filename, url: `/generated-assets/${safeId}/${filename}` });
    } catch (error) {
      results.push({ scene: number, status: 'error', error: error.message });
    }
  }

  const manifest = { planId: safeId, createdAt: new Date().toISOString(), assets: results };
  await fs.writeFile(path.join(assetsDir, 'manifest.json'), JSON.stringify(manifest, null, 2));
  return manifest;
}
