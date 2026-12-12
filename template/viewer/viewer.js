import { createStudio } from './render.js';

const params = new URLSearchParams(window.location.search);
const isHeadless = params.get('headless') === '1';
if (isHeadless) document.body.classList.add('headless');

const canvas = document.getElementById('stage');
const statusEl = document.getElementById('status');
const modeBtn = document.getElementById('btn-mode');

const config = await (await fetch('./config.json?t=' + Date.now())).json();
const studio = createStudio(canvas, config);

const MODE_NAMES = ['赛璐璐', '白模', '线框'];
const MODE_MAP = { toon: 0, clay: 1, wire: 2 };
let modeIdx = MODE_MAP[params.get('mode')] ?? 0;
let activePreset = params.get('view') || 'front';

const currentView = {
  yaw: 0,
  pitch: 0,
  target: [0, 0.92, 0],
  span: 1.98,
};

function applyPreset(name) {
  activePreset = name;
  document.querySelectorAll('#hud button[data-view]').forEach((b) => {
    b.classList.toggle('active', b.dataset.view === name);
  });
  if (name !== 'turnaround' && config.views[name]) {
    const v = config.views[name];
    currentView.yaw = v.yaw;
    currentView.pitch = v.pitch;
    currentView.target = [...v.target];
    currentView.span = v.span;
  }
  redraw();
}

function redraw() {
  if (activePreset === 'turnaround') {
    studio.drawTurnaround(config.views);
  } else {
    studio.drawSingle(currentView);
  }
}

function onResize() {
  studio.resize(window.innerWidth, window.innerHeight, isHeadless ? 1.0 : Math.min(2.0, window.devicePixelRatio || 1));
  redraw();
}

try {
  await studio.loadModel();
  studio.setMode(modeIdx);
  modeBtn.textContent = `M 模式: ${MODE_NAMES[modeIdx]}`;
  onResize();
  applyPreset(activePreset);
  statusEl.textContent = `已加载 ${config.output_glb} | 左键旋转 · 滚轮缩放 · 右键平移`;
} catch (err) {
  console.error(err);
  statusEl.textContent = `加载失败: ${err && err.message ? err.message : err}`;
}

window.addEventListener('resize', onResize);

// Pointer orbit/pan/zoom
let drag = null;
canvas.addEventListener('contextmenu', (e) => e.preventDefault());
canvas.addEventListener('pointerdown', (e) => {
  if (activePreset === 'turnaround') activePreset = 'front';
  drag = { btn: e.button, x: e.clientX, y: e.clientY };
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x;
  const dy = e.clientY - drag.y;
  drag.x = e.clientX;
  drag.y = e.clientY;
  if (drag.btn === 0) {
    currentView.yaw -= dx * 0.008;
    currentView.pitch = Math.max(-1.35, Math.min(1.35, currentView.pitch + dy * 0.008));
  } else if (drag.btn === 2) {
    const s = currentView.span / window.innerHeight;
    currentView.target[0] -= dx * s * Math.cos(currentView.yaw);
    currentView.target[2] += dx * s * Math.sin(currentView.yaw);
    currentView.target[1] += dy * s;
  }
  redraw();
});
canvas.addEventListener('pointerup', () => { drag = null; });
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  if (activePreset === 'turnaround') activePreset = 'front';
  currentView.span = Math.max(0.18, Math.min(4.5, currentView.span * Math.exp(e.deltaY * 0.001)));
  redraw();
}, { passive: false });

document.querySelectorAll('#hud button[data-view]').forEach((btn) => {
  btn.addEventListener('click', () => applyPreset(btn.dataset.view));
});
modeBtn.addEventListener('click', () => {
  modeIdx = (modeIdx + 1) % 3;
  studio.setMode(modeIdx);
  modeBtn.textContent = `M 模式: ${MODE_NAMES[modeIdx]}`;
  redraw();
});

const KEY_VIEWS = { '1': 'front', '2': 'side', '3': 'back', '4': 'three_quarter', '5': 'face', '6': 'face_side', '7': 'hand', '8': 'feet', 'c': 'turnaround' };
window.addEventListener('keydown', (e) => {
  const k = e.key.toLowerCase();
  if (KEY_VIEWS[k]) applyPreset(KEY_VIEWS[k]);
  if (k === 'm') modeBtn.click();
});
