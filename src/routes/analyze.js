import { Router } from 'express';
import multer from 'multer';
import fs from 'fs/promises';
import path from 'path';
import { analyzeVideoFile, analyzeMultipleVideos } from '../services/videoAnalyzer.js';

const uploadDir = path.resolve('uploads');
const upload = multer({
  dest: uploadDir,
  limits: { fileSize: 200 * 1024 * 1024 }
});

const router = Router();

router.post('/', upload.any(), async (req, res) => {
  const files = Array.isArray(req.files) ? req.files : [];
  if (!files.length) {
    return res.status(400).json({ error: 'يرجى رفع فيديو واحد على الأقل.' });
  }
  if (files.length > 3) {
    return res.status(400).json({ error: 'الحد الأقصى 3 فيديوهات مرجعية في المرة الواحدة.' });
  }

  try {
    const inputs = files.map((f) => ({
      filePath: f.path,
      mimeType: f.mimetype || 'video/mp4',
      originalName: f.originalname
    }));

    const result =
      inputs.length === 1
        ? await analyzeVideoFile({ ...inputs[0], saveRecord: true })
        : await analyzeMultipleVideos(inputs);

    return res.json(result);
  } catch (err) {
    return res.status(500).json({ error: err?.message || 'فشل تحليل الفيديو.' });
  } finally {
    await Promise.all(files.map((f) => fs.unlink(f.path).catch(() => {})));
  }
});

export default router;
