import fs from 'fs/promises';
import path from 'path';
import { createGeminiClient, getGeminiModel } from '../config/gemini.js';

const PLANNER_PROMPT = `
أنت مخرج وسيناريست محترف. ادمج "فكرة المستخدم" مع "Style Blueprint" المرجعي لتكمل الفكرة وتبني خطة مشاهد متكاملة بصيغة JSON صالح فقط:
{
  "idea_expansion": {
    "working_title": "",
    "core_angle": "",
    "hook_summary": ""
  },
  "target_duration_sec": 30,
  "aspect_ratio": "9:16",
  "style_lock": "",
  "scenes": [
    {
      "scene_number": 1,
      "start_sec": 0,
      "end_sec": 6,
      "narration_ar": "",
      "image_prompt": "",
      "camera_motion": "",
      "negative_prompt": ""
    }
  ]
}
`;

export async function generateScenePlan({ blueprintId, idea = '', durationSec = 30 }) {
  const safeId = path.basename(blueprintId).replace(/[^a-zA-Z0-9_-]/g, '');
  const filePath = path.resolve('outputs', `${safeId}.json`);
  const raw = await fs.readFile(filePath, 'utf8');
  const record = JSON.parse(raw);

  const ai = createGeminiClient();
  const model = getGeminiModel();

  const response = await ai.models.generateContent({
    model,
    contents: [
      PLANNER_PROMPT,
      `Idea / Topic: ${idea || 'استكمل الموضوع الأنسب تلقائياً من المرجع'}\nTarget Duration (sec): ${durationSec}\nBlueprint:\n${JSON.stringify(record.blueprint, null, 2)}`
    ],
    config: { responseMimeType: 'application/json' }
  });

  const plan = JSON.parse(response.text);
  const planId = `plan_${Date.now()}`;
  const output = {
    id: planId,
    blueprintId: record.id,
    idea,
    createdAt: new Date().toISOString(),
    model,
    plan
  };

  await fs.writeFile(
    path.resolve('outputs', `${planId}.json`),
    JSON.stringify(output, null, 2),
    'utf8'
  );
  return output;
}
