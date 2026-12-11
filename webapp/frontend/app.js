let items = [];
let currentIndex = -1;
let current = null;

const els = {
  list: document.getElementById('list'),
  stats: document.getElementById('stats'),
  search: document.getElementById('search'),
  filterLabel: document.getElementById('filter-label'),
  filterSession: document.getElementById('filter-session'),
  filterUnlabeled: document.getElementById('filter-unlabeled'),
  reload: document.getElementById('reload'),
  scan: document.getElementById('scan'),
  detailEmpty: document.getElementById('detail-empty'),
  detailBody: document.getElementById('detail-body'),
  meta: document.getElementById('meta'),
  player: document.getElementById('player'),
  text: document.getElementById('text'),
  save: document.getElementById('save'),
  prev: document.getElementById('prev'),
  next: document.getElementById('next'),
  status: document.getElementById('status'),
  history: document.getElementById('history'),
};

let ws = null;

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[c]));
}

function initWave() {
  if (ws) { ws.destroy(); }
  ws = WaveSurfer.create({
    container: '#waveform',
    height: 90,
    waveColor: '#88aacc',
    progressColor: '#3366aa',
  });
}

async function fetchList() {
  const params = new URLSearchParams();
  if (els.search.value) params.set('q', els.search.value);
  if (els.filterLabel.value) params.set('label', els.filterLabel.value);
  if (els.filterSession.value) params.set('session', els.filterSession.value);
  if (els.filterUnlabeled.checked) params.set('unlabeled', 'true');
  params.set('limit', '1000');

  const res = await fetch('/api/audios?' + params.toString());
  const data = await res.json();
  items = data.items;
  els.stats.textContent = `共 ${data.total} 条，当前显示 ${items.length} 条`;
  renderList();
}

function renderList() {
  els.list.innerHTML = '';
  items.forEach((a, i) => {
    const div = document.createElement('div');
    div.className = 'item' + (i === currentIndex ? ' active' : '');
    const t = a.text && a.text.trim() ? a.text : '（未标注）';
    div.innerHTML =
      `<div class="text">${escapeHtml(t)}</div>` +
      `<div class="path">${escapeHtml(a.file_path)}</div>`;
    div.onclick = () => selectIndex(i);
    els.list.appendChild(div);
  });
}

async function selectIndex(i) {
  if (i < 0 || i >= items.length) return;
  currentIndex = i;
  current = items[i];
  renderList();
  await loadDetail(current);
}

async function loadDetail(a) {
  els.detailEmpty.hidden = true;
  els.detailBody.hidden = false;
  els.status.textContent = '';

  els.meta.textContent =
    `id=${a.id}  ` +
    `${a.duration_sec != null ? a.duration_sec.toFixed(2) : '?'}s  ` +
    `${a.sample_rate ?? '?'}Hz  ` +
    `peak=${a.peak != null ? a.peak.toFixed(3) : '?'}  ` +
    `rms=${a.rms != null ? a.rms.toFixed(4) : '?'}`;

  els.text.value = a.text || '';

  const url = `/api/audios/${a.id}/audio`;
  els.player.src = url;
  initWave();
  ws.load(url);

  const hres = await fetch(`/api/annotations/${a.id}/history`);
  const hist = await hres.json();
  els.history.innerHTML = hist.length
    ? hist.map(h =>
        `<li>${escapeHtml(h.changed_at || '')}: ` +
        `「${escapeHtml(h.old_text ?? '')}」 → 「${escapeHtml(h.new_text ?? '')}」</li>`
      ).join('')
    : '<li>暂无修改</li>';
}

async function save() {
  if (!current) return;
  const text = els.text.value;
  const res = await fetch(`/api/annotations/${current.id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  });
  if (res.ok) {
    current.text = text;
    els.status.textContent = '已保存 ' + new Date().toLocaleTimeString();
    renderList();
  } else {
    els.status.textContent = '保存失败';
  }
}

async function scan() {
  els.status.textContent = '扫描中...';
  const res = await fetch('/api/import/scan', { method: 'POST' });
  const data = await res.json();
  els.status.textContent = `新增 ${data.added}，跳过 ${data.skipped}`;
  fetchList();
}

function debounce(fn, ms) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn(...args), ms);
  };
}

els.reload.onclick = fetchList;
els.scan.onclick = scan;
els.search.oninput = debounce(fetchList, 300);
els.filterLabel.oninput = debounce(fetchList, 300);
els.filterSession.oninput = debounce(fetchList, 300);
els.filterUnlabeled.onchange = fetchList;
els.save.onclick = save;
els.prev.onclick = () => selectIndex(currentIndex - 1);
els.next.onclick = () => selectIndex(currentIndex + 1);

document.addEventListener('keydown', (e) => {
  const tag = e.target.tagName;
  if (tag === 'TEXTAREA' || tag === 'INPUT') {
    if (e.ctrlKey && e.key.toLowerCase() === 's') {
      e.preventDefault();
      save();
    }
    return;
  }
  if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
    e.preventDefault();
    selectIndex(currentIndex - 1);
  }
  if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
    e.preventDefault();
    selectIndex(currentIndex + 1);
  }
  if (e.key === ' ') {
    e.preventDefault();
    if (els.player.paused) els.player.play();
    else els.player.pause();
  }
});

fetchList();

// ============ 路径编辑 ============
els.pathInput = document.getElementById('path-input');
els.pathSave = document.getElementById('path-save');
els.pathStatus = document.getElementById('path-status');

els.pathSave.onclick = async () => {
  if (!current) return;
  const newPath = els.pathInput.value.trim();
  if (!newPath || newPath === current.file_path) {
    els.pathStatus.textContent = '';
    return;
  }
  els.pathStatus.textContent = '移动中...';
  const res = await fetch(`/api/audios/${current.id}/path`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ new_path: newPath }),
  });
  if (res.ok) {
    const updated = await res.json();
    current.file_path = updated.file_path;
    els.pathStatus.textContent = '已移动';
    // 重新加载音频流
    els.player.src = `/api/audios/${current.id}/audio?t=${Date.now()}`;
    initWave();
    ws.load(`/api/audios/${current.id}/audio?t=${Date.now()}`);
    renderList();
  } else {
    const err = await res.json().catch(() => ({}));
    els.pathStatus.textContent = '失败：' + (err.detail || res.status);
  }
};

// 在 loadDetail 里补一行
const _oldLoadDetail = loadDetail;
loadDetail = async function (a) {
  await _oldLoadDetail(a);
  els.pathInput.value = a.file_path || '';
  els.pathStatus.textContent = '';
};

// ============ 录音 ============
const rec = {
  modal: document.getElementById('record-modal'),
  label: document.getElementById('rec-label'),
  session: document.getElementById('rec-session'),
  filename: document.getElementById('rec-filename'),
  text: document.getElementById('rec-text'),
  duration: document.getElementById('rec-duration'),
  overwrite: document.getElementById('rec-overwrite'),
  status: document.getElementById('rec-status'),
  start: document.getElementById('rec-start'),
  stop: document.getElementById('rec-stop'),
  play: document.getElementById('rec-play'),
  save: document.getElementById('rec-save'),
  saveNext: document.getElementById('rec-save-next'),
  close: document.getElementById('rec-close'),
  labelSuggest: document.getElementById('label-suggest'),
  sessionSuggest: document.getElementById('session-suggest'),
};

let recState = {
  ctx: null,
  stream: null,
  source: null,
  processor: null,
  chunks: [],
  sampleRate: 16000,
  recording: false,
  blob: null,
  autoStopTimer: null,
};

const DIGIT_TEXT = {
  '0': '零', '1': '一', '2': '二', '3': '三', '4': '四',
  '5': '五', '6': '六', '7': '七', '8': '八', '9': '九',
};

function refreshSuggestions() {
  const labels = new Set();
  const sessions = new Set();
  items.forEach(a => {
    const parts = (a.file_path || '').split('/');
    if (parts.length > 1) labels.add(parts[0]);
    const seg = (a.file_path.split('/').pop() || '').split('_');
    if (seg.length >= 2) sessions.add(seg[1]);
  });
  rec.labelSuggest.innerHTML = [...labels].map(v => `<option value="${v}">`).join('');
  rec.sessionSuggest.innerHTML = [...sessions].map(v => `<option value="${v}">`).join('');
}

document.getElementById('open-record').onclick = () => {
  refreshSuggestions();
  rec.modal.hidden = false;
  rec.status.textContent = '未开始';
  rec.status.className = 'rec-status';
  resetRecState();
};

rec.close.onclick = () => {
  if (recState.recording) stopRecording();
  rec.modal.hidden = true;
};

function resetRecState() {
  if (recState.blob) URL.revokeObjectURL(recState.blob.url);
  recState.blob = null;
  recState.chunks = [];
  rec.play.disabled = true;
  rec.save.disabled = true;
  rec.saveNext.disabled = true;
  rec.stop.disabled = true;
  rec.start.disabled = false;
}

async function startRecording() {
  try {
    recState.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        sampleRate: 16000,
        echoCancellation: false,
        noiseSuppression: false,
        autoGainControl: false,
      },
    });
  } catch (e) {
    rec.status.textContent = '无法打开麦克风：' + e.message;
    return;
  }

  recState.ctx = new (window.AudioContext || window.webkitAudioContext)({
    sampleRate: 16000,
  });
  recState.sampleRate = recState.ctx.sampleRate;
  recState.source = recState.ctx.createMediaStreamSource(recState.stream);
  recState.processor = recState.ctx.createScriptProcessor(4096, 1, 1);
  recState.chunks = [];

  recState.processor.onaudioprocess = (e) => {
    const ch = e.inputBuffer.getChannelData(0);
    recState.chunks.push(new Float32Array(ch));
  };

  recState.source.connect(recState.processor);
  recState.processor.connect(recState.ctx.destination);

  recState.recording = true;
  rec.start.disabled = true;
  rec.stop.disabled = false;
  rec.status.textContent = '录音中...';
  rec.status.className = 'rec-status recording';

  const dur = Math.max(0.3, Math.min(10, parseFloat(rec.duration.value) || 1.2));
  recState.autoStopTimer = setTimeout(stopRecording, dur * 1000);
}

function stopRecording() {
  if (!recState.recording) return;
  recState.recording = false;
  clearTimeout(recState.autoStopTimer);

  try { recState.processor.disconnect(); } catch (e) {}
  try { recState.source.disconnect(); } catch (e) {}
  try { recState.stream.getTracks().forEach(t => t.stop()); } catch (e) {}
  try { recState.ctx.close(); } catch (e) {}

  const merged = mergeChunks(recState.chunks);
  const wavBlob = encodeWav(merged, recState.sampleRate);
  const url = URL.createObjectURL(wavBlob);
  recState.blob = { blob: wavBlob, url };

  rec.stop.disabled = true;
  rec.start.disabled = false;
  rec.play.disabled = false;
  rec.save.disabled = false;
  rec.saveNext.disabled = false;

  const dur = merged.length / recState.sampleRate;
  rec.status.textContent = `录制完成，时长 ${dur.toFixed(2)}s`;
  rec.status.className = 'rec-status done';
}

function mergeChunks(chunks) {
  let total = 0;
  for (const c of chunks) total += c.length;
  const out = new Float32Array(total);
  let off = 0;
  for (const c of chunks) {
    out.set(c, off);
    off += c.length;
  }
  return out;
}

function encodeWav(samples, sampleRate) {
  const numChannels = 1;
  const bitsPerSample = 16;
  const blockAlign = numChannels * bitsPerSample / 8;
  const byteRate = sampleRate * blockAlign;
  const dataSize = samples.length * blockAlign;
  const buffer = new ArrayBuffer(44 + dataSize);
  const view = new DataView(buffer);

  function writeStr(off, s) {
    for (let i = 0; i < s.length; i++) view.setUint8(off + i, s.charCodeAt(i));
  }

  writeStr(0, 'RIFF');
  view.setUint32(4, 36 + dataSize, true);
  writeStr(8, 'WAVE');
  writeStr(12, 'fmt ');
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, numChannels, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, byteRate, true);
  view.setUint16(32, blockAlign, true);
  view.setUint16(34, bitsPerSample, true);
  writeStr(36, 'data');
  view.setUint32(40, dataSize, true);

  let off = 44;
  for (let i = 0; i < samples.length; i++) {
    let s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(off, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
    off += 2;
  }
  return new Blob([buffer], { type: 'audio/wav' });
}

rec.play.onclick = () => {
  if (!recState.blob) return;
  const a = new Audio(recState.blob.url);
  a.play();
};

rec.start.onclick = startRecording;
rec.stop.onclick = stopRecording;

async function saveRecording() {
  if (!recState.blob) return null;
  const label = rec.label.value.trim();
  const session = rec.session.value.trim();
  if (!label || !session) {
    rec.status.textContent = 'label 和 session 不能为空';
    return null;
  }

  const fd = new FormData();
  fd.append('file', recState.blob.blob, 'rec.wav');
  fd.append('label', label);
  fd.append('session', session);
  fd.append('filename', rec.filename.value.trim());
  fd.append('text', rec.text.value.trim() || DIGIT_TEXT[label] || '');
  fd.append('overwrite', rec.overwrite.checked ? 'true' : 'false');

  rec.status.textContent = '上传中...';
  const res = await fetch('/api/recordings/upload', {
    method: 'POST',
    body: fd,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    rec.status.textContent = '上传失败：' + (err.detail || res.status);
    return null;
  }
  const saved = await res.json();
  rec.status.textContent = `已保存：${saved.file_path}`;
  return saved;
}

rec.save.onclick = async () => {
  const saved = await saveRecording();
  if (saved) {
    resetRecState();
    await fetchList();
  }
};

rec.saveNext.onclick = async () => {
  const saved = await saveRecording();
  if (saved) {
    resetRecState();
    await fetchList();
    // 自动编号下一条
    rec.filename.value = '';
    await startRecording();
  }
};