import { GoogleGenAI } from '@google/genai';

export function createGeminiClient() {
  const apiKey = process.env.GEMINI_API_KEY;
  if (!apiKey || !apiKey.trim()) {
    throw new Error('GEMINI_API_KEY غير مضبوط في متغيرات البيئة (.env).');
  }
  return new GoogleGenAI({ apiKey: apiKey.trim() });
}

export function getGeminiModel() {
  return process.env.GEMINI_MODEL?.trim() || 'gemini-3.5-flash-lite';
}
