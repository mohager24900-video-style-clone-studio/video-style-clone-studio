import { Router } from 'express';
import { generateScenePlan } from '../services/scenePlanner.js';

const router = Router();

router.post('/', async (req, res) => {
  const { blueprintId, idea, durationSec } = req.body || {};
  if (!blueprintId) {
    return res.status(400).json({ error: 'يرجى إرسال blueprintId.' });
  }
  try {
    const result = await generateScenePlan({ blueprintId, idea, durationSec });
    return res.json(result);
  } catch (err) {
    return res.status(500).json({ error: err?.message || 'فشل توليد خطة المشاهد.' });
  }
});

export default router;
