import fs from "fs";
import path from "path";

const inputPath = path.resolve("outputs/image-prompts.json");
const outDir = path.resolve("outputs/images");

if (!fs.existsSync(inputPath)) {
  console.error("Missing outputs/image-prompts.json");
  process.exit(1);
}

const data = JSON.parse(fs.readFileSync(inputPath, "utf8"));
const prompts = Array.isArray(data.prompts) ? data.prompts : [];
const ratio = data.aspect_ratio || "16:9";
const [width, height] = ratio === "9:16" ? [768, 1344] : [1280, 720];

const styleSuffix =
  "clean minimalist editorial illustration, flat lighting, static framing, no watermarks, no extra text";

async function run() {
  for (const item of prompts) {
    const sceneNum = String(item.scene ?? 1).padStart(2, "0");
    const fullPrompt = `${item.prompt}, ${styleSuffix}`.trim();
    const url = `https://image.pollinations.ai/prompt/${encodeURIComponent(fullPrompt)}?width=${width}&height=${height}&nologo=true`;

    const res = await fetch(url);
    if (!res.ok) {
      console.error(`Scene ${sceneNum} failed: HTTP ${res.status}`);
      continue;
    }

    const buf = Buffer.from(await res.arrayBuffer());
    const filePath = path.join(outDir, `scene_${sceneNum}.jpg`);
    fs.writeFileSync(filePath, buf);
    console.log(`Saved ${filePath} (${buf.length} bytes)`);
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
