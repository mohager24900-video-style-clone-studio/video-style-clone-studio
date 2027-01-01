import { Router } from 'express';
import { generateSceneAssets } from '../services/assetGenerator.js';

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

export default router;
