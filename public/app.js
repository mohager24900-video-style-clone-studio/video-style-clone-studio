const videoInput = document.getElementById('videoInput');
const fileChips = document.getElementById('fileChips');
const ideaInput = document.getElementById('ideaInput');
const durationInput = document.getElementById('durationInput');
const analyzeBtn = document.getElementById('analyzeBtn');
const analyzeStatus = document.getElementById('analyzeStatus');
const errorBox = document.getElementById('errorBox');

const blueprintCard = document.getElementById('blueprintCard');
const blueprintIdBadge = document.getElementById('blueprintIdBadge');
const blueprintJson = document.getElementById('blueprintJson');
const planBtn = document.getElementById('planBtn');
const planStatus = document.getElementById('planStatus');

const planCard = document.getElementById('planCard');
const scenesContainer = document.getElementById('scenesContainer');
const planJson = document.getElementById('planJson');

let currentBlueprintId = null;

function showError(msg) {
  errorBox.textContent = msg;
  errorBox.classList.remove('hidden');
}

function clearError() {
  errorBox.textContent = '';
  errorBox.classList.add('hidden');
}

videoInput.addEventListener('change', () => {
  clearError();
  const files = Array.from(videoInput.files || []);
  fileChips.innerHTML = '';

  if (files.length > 3) {
    showError('الحد الأقصى 3 فيديوهات مرجعية. سيتم إرسال أول 3 ملفات فقط.');
  }

  files.slice(0, 3).forEach((f, idx) => {
    const chip = document.createElement('span');
    chip.className = 'chip';
    chip.textContent = `مرجع ${idx + 1}: ${f.name}`;
    fileChips.appendChild(chip);
  });
});

analyzeBtn.addEventListener('click', async () => {
  clearError();
  const files = Array.from(videoInput.files || []).slice(0, 3);
  if (!files.length) {
    showError('يرجى اختيار فيديو مرجعي واحد على الأقل.');
    return;
  }

  const formData = new FormData();
  files.forEach((file) => formData.append('videos', file));

  analyzeBtn.disabled = true;
  analyzeStatus.textContent = `جاري رفع وتحليل ${files.length} فيديو...`;

  try {
    const res = await fetch('/api/analyze', { method: 'POST', body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'فشل تحليل الفيديو.');

    currentBlueprintId = data.id;
    analyzeStatus.textContent = `تم الحفظ: ${data.id}`;
    blueprintIdBadge.textContent = data.id;
    blueprintJson.textContent = JSON.stringify(data, null, 2);
    blueprintCard.classList.remove('hidden');
    planCard.classList.add('hidden');
    planStatus.textContent = '';
  } catch (err) {
    showError(err.message || 'حدث خطأ أثناء التحليل.');
    analyzeStatus.textContent = '';
  } finally {
    analyzeBtn.disabled = false;
  }
});

planBtn.addEventListener('click', async () => {
  clearError();
  if (!currentBlueprintId) {
    showError('قم بتحليل الفيديوهات أولاً.');
    return;
  }

  const idea = ideaInput.value.trim();
  const durationSec = Number(durationInput.value) || 35;

  planBtn.disabled = true;
  planStatus.textContent = 'جاري إكمال الفكرة وتوليد خطة المشاهد...';

  try {
    const res = await fetch('/api/plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        blueprintId: currentBlueprintId,
        idea,
        durationSec
      })
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'فشل توليد خطة المشاهد.');

    planStatus.textContent = `تم حفظ الخطة: ${data.id}`;
    scenesContainer.innerHTML = '';

    const scenes = data?.plan?.scenes || [];
    scenes.forEach((scene) => {
      const div = document.createElement('div');
      div.className = 'scene';
      div.innerHTML = `
        <strong>مشهد ${scene.scene_number ?? ''} (${scene.start_sec ?? 0}s - ${scene.end_sec ?? 0}s)</strong>
        <div><strong>التعليق:</strong> ${scene.narration_ar || ''}</div>
        <div><strong>برومبت الصورة:</strong> <span dir="ltr">${scene.image_prompt || ''}</span></div>
        <div><strong>حركة الكاميرا:</strong> <span dir="ltr">${scene.camera_motion || ''}</span></div>
      `;
      scenesContainer.appendChild(div);
    });

    planJson.textContent = JSON.stringify(data, null, 2);
    planCard.classList.remove('hidden');
  } catch (err) {
    showError(err.message || 'حدث خطأ أثناء توليد الخطة.');
    planStatus.textContent = '';
  } finally {
    planBtn.disabled = false;
  }
});
