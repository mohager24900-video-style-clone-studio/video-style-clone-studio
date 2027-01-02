import { Router } from 'express';
import { getProductionPreflight } from '../services/production.js';

const router = Router();

router.get('/preflight/:planId', async (req, res) => {
  try {
    return res.json(await getProductionPreflight({ planId: req.params.planId }));
  } catch (error) {
    const status = error.code === 'ENOENT' ? 404 : 400;
    return res.status(status).json({ error: error.message || 'تعذر التحقق من جاهزية الإنتاج.' });
  }
});

export default router;
