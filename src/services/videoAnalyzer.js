import fs from 'fs/promises';
import path from 'path';
import { createPartFromUri } from '@google/genai';
import { createGeminiClient, getGeminiModel } from '../config/gemini.js';

const BLUEPRINT_PROMPT = `
أنت محلل فيديو ومونتاج محترف. حلّل الفيديو المرفق بعمق وأعد JSON صالحاً فقط:
{
  "title_guess": "",
  "visual_style": { "camera_or_animation_type": "", "lighting_and_color": "", "composition_and_framing": "" },
  "editing_and_pacing": { "cut_rhythm": "", "transitions": "", "motion_effects": "" },
  "audio_and_voice": { "narration_tone": "", "pacing_wpm_feel": "", "music_and_sfx": "" },
  "storytelling_structure": { "hook": "", "body_arc": "", "cta_or_ending": "" },
  "image_prompt_rules": { "base_style_prefix": "", "negative_constraints": [] }
}
`;

const MERGE_PROMPT = `
أنت مدير إنتاج بصري. ادمج تحليلات الفيديوهات المرجعية التالية في Style Blueprint موحد ومتوازن يستفيد من نقاط القوة في كل مرجع، وأعد JSON صالحاً فقط بنفس البنية:
{
  "title_guess": "",
  "visual_style": { "camera_or_animation_type": "", "lighting_and_color": "", "composition_and_framing": "" },
  "editing_and_pacing": { "cut_rhythm": "", "transitions": "", "motion_effects": "" },
  "audio_and_voice": { "narration_tone": "", "pacing_wpm_feel": "", "music_and_sfx": "" },
  "storytelling_structure": { "hook": "", "body_arc": "", "cta_or_ending": "" },
  "image_prompt_rules": { "base_style_prefix": "", "negative_constraints": [] }
}
`;

export async function analyzeVideoFile({ filePath, mimeType, originalName, saveRecord = true }) {
  const ai = createGeminiClient();
  const model = getGeminiModel();
  let uploadedFile = null;

  try {
    uploadedFile = await ai.files.upload({
      file: filePath,
      config: { mimeType }
    });

    let fileState = await ai.files.get({ name: uploadedFile.name });
    const startTime = Date.now();

    while (fileState.state === 'PROCESSING') {
      if (Date.now() - startTime > 180_000) {
        throw new Error('انتهت مهلة معالجة الفيديو.');
      }
      await new Promise((r) => setTimeout(r, 3000));
      fileState = await ai.files.get({ name: uploadedFile.name });
    }

    if (fileState.state === 'FAILED') {
      throw new Error('فشلت معالجة الفيديو لدى Gemini API.');
    }

    const fileUri = fileState.uri || uploadedFile.uri;
    const resolvedMime = fileState.mimeType || uploadedFile.mimeType || mimeType;
    if (!fileUri) {
      throw new Error('لم يُرجع Gemini Files API رابط URI صالحاً للفيديو.');
    }

    const filePart =
      typeof createPartFromUri === 'function'
        ? createPartFromUri(fileUri, resolvedMime)
        : { fileData: { fileUri, mimeType: resolvedMime } };

    const response = await ai.models.generateContent({
      model,
      contents: [filePart, BLUEPRINT_PROMPT],
      config: { responseMimeType: 'application/json' }
    });

    const rawText = response.text;
    if (!rawText) {
      throw new Error('لم يُرجع Gemini أي نص تحليلي للفيديو.');
    }

    const blueprint = JSON.parse(rawText);
    const blueprintId = `blueprint_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const record = {
      id: blueprintId,
      sourceFile: originalName,
      analyzedAt: new Date().toISOString(),
      model,
      blueprint
    };

    if (saveRecord) {
      const outputsDir = path.resolve('outputs');
      await fs.mkdir(outputsDir, { recursive: true });
      await fs.writeFile(
        path.join(outputsDir, `${blueprintId}.json`),
        JSON.stringify(record, null, 2),
        'utf8'
      );
    }
    return record;
  } finally {
    if (uploadedFile?.name) {
      try {
        await ai.files.delete({ name: uploadedFile.name });
      } catch {}
    }
  }
}

export async function analyzeMultipleVideos(files) {
  const analyses = [];
  for (const file of files) {
    const rec = await analyzeVideoFile({ ...file, saveRecord: false });
    analyses.push(rec);
  }

  let mergedBlueprint = analyses[0]?.blueprint || {};
  const ai = createGeminiClient();
  const model = getGeminiModel();

  if (analyses.length > 1) {
    const response = await ai.models.generateContent({
      model,
      contents: [
        MERGE_PROMPT,
        JSON.stringify(analyses.map((a) => ({ sourceFile: a.sourceFile, blueprint: a.blueprint })), null, 2)
      ],
      config: { responseMimeType: 'application/json' }
    });
    if (response.text) {
      mergedBlueprint = JSON.parse(response.text);
    }
  }

  const outputsDir = path.resolve('outputs');
  await fs.mkdir(outputsDir, { recursive: true });
  const id = `blueprint_multi_${Date.now()}`;
  const record = {
    id,
    sourceFiles: analyses.map((a) => a.sourceFile),
    referencesCount: analyses.length,
    analyzedAt: new Date().toISOString(),
    model,
    blueprint: mergedBlueprint,
    individualReferences: analyses
  };

  await fs.writeFile(
    path.join(outputsDir, `${id}.json`),
    JSON.stringify(record, null, 2),
    'utf8'
  );
  return record;
}
