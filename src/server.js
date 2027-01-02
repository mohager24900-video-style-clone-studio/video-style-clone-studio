import 'dotenv/config';
import express from 'express';
import path from 'path';
import analyzeRouter from './routes/analyze.js';
import planRouter from './routes/plan.js';
import assetsRouter from './routes/assets.js';
import productionRouter from './routes/production.js';

const app = express();
const port = Number(process.env.PORT || 3000);
const host = '0.0.0.0';

app.use(express.json({ limit: '2mb' }));
app.use(express.static(path.resolve('public')));
app.get('/api/health', (_req, res) => res.json({ ok: true, stage: 2 }));
app.use('/api/analyze', analyzeRouter);
app.use('/api/plan', planRouter);
app.use('/api/assets', assetsRouter);
app.use('/api/production', productionRouter);
app.use('/generated-assets', express.static(path.resolve('outputs/assets')));

app.use('/api', (_req, res) => {
  res.status(404).json({ error: 'مسار API غير موجود.' });
});

app.use((err, _req, res, _next) => {
  res.status(500).json({ error: err?.message || 'خطأ داخلي في الخادم.' });
});

app.listen(port, host, () => console.log(`Server running at http://${host}:${port}`));
