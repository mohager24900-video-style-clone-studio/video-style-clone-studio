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
let currentPlanId = null;
const generateAssetsBtn = document.getElementById('generateAssetsBtn');
const assetsStatus = document.getElementById('assetsStatus');
const assetsCard = document.getElementById('assetsCard');
const assetsGrid = document.getElementById('assetsGrid');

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

    currentPlanId = data.id;
    planStatus.textContent = `تم حفظ الخطة: ${data.id}`;
    assetsCard.classList.add('hidden');
    assetsGrid.innerHTML = '';
    assetsStatus.textContent = '';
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


generateAssetsBtn.addEventListener('click', async () => {
  clearError();
  if (!currentPlanId) {
    showError('ولّد خطة المشاهد أولاً.');
    return;
  }
  generateAssetsBtn.disabled = true;
  assetsStatus.textContent = 'جاري توليد صور المشاهد. قد تستغرق العملية بعض الوقت...';
  assetsGrid.innerHTML = '';
  try {
    const response = await fetch('/api/assets/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ planId: currentPlanId })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'تعذر توليد الصور.');
    assetsCard.classList.remove('hidden');
    const completed = (data.assets || []).filter((item) => item.status === 'generated').length;
    assetsStatus.textContent = `تم توليد ${completed} من ${(data.assets || []).length} صورة.`;
    (data.assets || []).forEach((asset) => {
      const card = document.createElement('article');
      card.className = 'scene';
      const heading = document.createElement('strong');
      heading.textContent = `المشهد ${asset.scene}`;
      card.appendChild(heading);
      if (asset.status === 'generated') {
        const image = document.createElement('img');
        image.src = asset.url;
        image.alt = `صورة المشهد ${asset.scene}`;
        image.loading = 'lazy';
        image.style.cssText = 'width:100%;max-height:420px;object-fit:contain;border-radius:10px;background:#070b16;';
        card.appendChild(image);
        const status = document.createElement('p');
        status.textContent = asset.reviewStatus === 'approved' ? 'مقبولة' : asset.reviewStatus === 'rejected' ? 'مرفوضة' : 'بانتظار المراجعة';
        card.appendChild(status);
        const actions = document.createElement('div');
        actions.style.cssText = 'display:grid;grid-template-columns:1fr 1fr;gap:8px;';
        async function saveReview(decision) {
          accept.disabled = true;
          reject.disabled = true;
          try {
            const reviewResponse = await fetch('/api/assets/review', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ planId: currentPlanId, sceneNumber: asset.scene, decision })
            });
            const reviewData = await reviewResponse.json();
            if (!reviewResponse.ok) throw new Error(reviewData.error || 'تعذر حفظ المراجعة.');
            status.textContent = decision === 'approved' ? 'مقبولة ومحفوظة' : 'مرفوضة ومحفوظة';
          } catch (error) {
            status.textContent = error.message;
            accept.disabled = false;
            reject.disabled = false;
          }
        }
        const accept = document.createElement('button');
        accept.type = 'button';
        accept.textContent = 'قبول';
        accept.className = 'btn-secondary';
        const reject = document.createElement('button');
        reject.type = 'button';
        reject.textContent = 'رفض';
        reject.style.background = '#b91c1c';
        accept.addEventListener('click', () => saveReview('approved'));
        reject.addEventListener('click', () => saveReview('rejected'));
        actions.append(accept, reject);
        card.appendChild(actions);
      } else {
        const error = document.createElement('p');
        error.textContent = asset.error || 'فشل توليد الصورة.';
        card.appendChild(error);
      }
      assetsGrid.appendChild(card);
    });
  } catch (error) {
    showError(error.message || 'حدث خطأ أثناء توليد الصور.');
    assetsStatus.textContent = '';
  } finally {
    generateAssetsBtn.disabled = false;
  }
});
