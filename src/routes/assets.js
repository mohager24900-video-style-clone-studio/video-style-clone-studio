import { Router } from 'express';
import { generateSceneAssets, reviewSceneAsset, getSceneAssets } from '../services/assetGenerator.js';

const router = Router();

router.post('/generate', async (req, res) => {
  const { planId } = req.body || {};
  if (!planId) return res.status(400).json({ error: 'يرجى إرسال planId.' });
  try {
    const manifest = await generateSceneAssets({ planId });
    const failed = manifest.assets.filter((asset) => asset.status === 'error').length;
    return res.status(failed === manifest.assets.length ? 502 : 200).json(manifest);
  } catch (error) {
    const status = error.code === 'ENOENT' ? 404 : 500;
    return res.status(status).json({ error: error.message || 'فشل توليد الصور.' });
  }
});

router.get('/:planId', async (req, res) => {
  try { return res.json(await getSceneAssets({ planId: req.params.planId })); }
  catch (error) { return res.status(500).json({ error: error.message || 'تعذر قراءة الأصول.' }); }
});

router.post('/review', async (req, res) => {
  const { planId, sceneNumber, decision } = req.body || {};
  if (!planId || sceneNumber === undefined || !decision) {
    return res.status(400).json({ error: 'يرجى إرسال planId وsceneNumber وdecision.' });
  }
  try { return res.json(await reviewSceneAsset({ planId, sceneNumber, decision })); }
  catch (error) {
    const status = error.code === 'ENOENT' ? 404 : 400;
    return res.status(status).json({ error: error.message || 'تعذرت مراجعة الصورة.' });
  }
});

export default router;
