// tuning-panel.js — 開発用のパラメーター調整パネル（依存なし・1ファイル）
//
// 使い方は SKILL.md を参照。見た目（無彩色・控えめ）はこのファイルの CSS で固定しており、
// アプリのデザインシステムは当てない。調整するのはアプリであって、このパネルではない。

const CSS_UNITS = new Set(['px', 'ms', 's', '%', 'deg', 'em', 'rem', 'vw', 'vh', 'fr']);

export function createTuningPanel(options = {}) {
  const {
    id = 'app',
    title = 'Tune',
    sections: sectionDefs = [],
    enabled = true,
    persist = true,
    position = 'bottom-right',
    hotkey = null,
  } = options;

  const sections = sectionDefs.map((s) => ({
    id: s.id,
    label: s.label ?? s.id,
    help: s.help,
    params: (s.params || []).map((p) => normalize(s, p)),
  }));
  const params = new Map();
  for (const s of sections) for (const p of s.params) params.set(p.path, p);

  const values = new Map();
  for (const p of params.values()) if (p.type !== 'action') values.set(p.path, p.value);

  const pathListeners = new Map();
  const listeners = new Set();
  const rows = new Map();
  const storeKey = `tuning-panel:${id}`;
  const state = { open: false, mode: 'diff', collapsed: null };
  let ui = null;
  let saveTimer = 0;

  // ---- 値 ----

  const isChanged = (path) => !same(values.get(path), params.get(path).value);
  const changedPaths = (sectionId) =>
    [...values.keys()].filter((k) => isChanged(k) && (!sectionId || params.get(k).sectionId === sectionId));

  function set(path, raw) {
    const p = params.get(path);
    if (!p || p.type === 'action') return;
    const v = coerce(p, raw);
    if (same(values.get(path), v)) return;
    values.set(path, v);
    applyCss(p);
    rows.get(path)?.update();
    refreshCounts();
    pathListeners.get(path)?.forEach((fn) => fn(v));
    listeners.forEach((fn) => fn(path, v));
    scheduleSave();
  }

  function reset(path) {
    if (path) return set(path, params.get(path).value);
    for (const k of values.keys()) set(k, params.get(k).value);
  }

  function applyCss(p) {
    if (!enabled || !p.css || typeof document === 'undefined') return;
    const targets = p.cssTarget ? document.querySelectorAll(p.cssTarget) : [document.documentElement];
    const v = values.get(p.path);
    for (const el of targets) {
      if (isChanged(p.path)) el.style.setProperty(p.css, cssValue(p, v));
      else el.style.removeProperty(p.css);
    }
  }

  // ---- コピー（エージェントに渡す文面） ----

  function copyText(mode = state.mode, sectionId) {
    const scope = sectionId ? sections.find((s) => s.id === sectionId) : null;
    const paths = [...values.keys()].filter((k) => !scope || params.get(k).sectionId === scope.id);
    const picked = mode === 'diff' ? paths.filter(isChanged) : paths;
    const where = scope ? `: ${scope.label}` : '';
    const head = mode === 'diff' ? `# 調整値の差分${where}（${picked.length}件）` : `# 調整値${where}（${picked.length}件）`;
    if (!picked.length) return `${head}\n（変更なし）`;
    const lines = picked.map((k) => {
      const p = params.get(k);
      const now = fmt(p, values.get(k));
      const src = p.source ? ` — ${p.source}` : '';
      if (mode === 'diff') return `${k}: ${fmt(p, p.value)} → ${now}${src}`;
      return `${k}: ${now}${isChanged(k) ? `（既定 ${fmt(p, p.value)}）` : ''}${src}`;
    });
    return [head, ...lines].join('\n');
  }

  async function copy(mode = state.mode, sectionId) {
    const text = copyText(mode, sectionId);
    await writeClipboard(text);
    return text;
  }

  // ---- 保存 ----

  function restore() {
    try {
      const raw = JSON.parse(localStorage.getItem(storeKey) || 'null');
      if (!raw) return;
      for (const [k, v] of Object.entries(raw.values || {})) {
        const p = params.get(k);
        if (p && p.type !== 'action' && typeof v === typeof p.value) values.set(k, v);
      }
      state.open = !!raw.open;
      state.mode = raw.mode === 'all' ? 'all' : 'diff';
      if (Array.isArray(raw.collapsed)) state.collapsed = new Set(raw.collapsed);
    } catch {}
  }

  function scheduleSave() {
    if (!enabled || !persist) return;
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      try {
        const over = {};
        for (const k of changedPaths()) over[k] = values.get(k);
        localStorage.setItem(
          storeKey,
          JSON.stringify({ values: over, open: state.open, mode: state.mode, collapsed: [...(state.collapsed || [])] }),
        );
      } catch {}
    }, 150);
  }

  // ---- API ----

  const api = {
    get: (path) => values.get(path),
    set,
    reset,
    values: () => Object.fromEntries(values),
    diff: () => changedPaths().map((k) => ({ path: k, from: params.get(k).value, to: values.get(k) })),
    on(path, fn) {
      if (!pathListeners.has(path)) pathListeners.set(path, new Set());
      pathListeners.get(path).add(fn);
      return () => pathListeners.get(path).delete(fn);
    },
    subscribe(fn) {
      listeners.add(fn);
      return () => listeners.delete(fn);
    },
    copyText,
    copy,
    open: () => setOpen(true),
    close: () => setOpen(false),
    toggle: () => setOpen(!state.open),
    destroy() {
      ui?.host.remove();
      if (ui?.onKey) window.removeEventListener('keydown', ui.onKey);
      for (const p of params.values()) if (p.css) { values.set(p.path, p.value); applyCss(p); }
      ui = null;
    },
  };

  if (!enabled || typeof document === 'undefined') return api;

  if (persist) restore();
  if (!state.collapsed) state.collapsed = new Set(sections.length > 3 ? sections.slice(1).map((s) => s.id) : []);
  for (const p of params.values()) applyCss(p);
  build();
  return api;

  // ---- 画面 ----

  function setOpen(open) {
    state.open = open;
    if (ui) {
      ui.panel.hidden = !open;
      ui.toggle.setAttribute('aria-expanded', String(open));
    }
    scheduleSave();
  }

  function refreshCounts() {
    if (!ui) return;
    const n = changedPaths().length;
    ui.diffBtn.textContent = n ? `差分 ${n}` : '差分';
    ui.resetAll.disabled = !n && !ui.undo;
    for (const s of sections) {
      const c = changedPaths(s.id).length;
      ui.secCounts.get(s.id).textContent = c ? String(c) : '';
    }
  }

  function setMode(mode) {
    state.mode = mode;
    ui.diffBtn.setAttribute('aria-pressed', String(mode === 'diff'));
    ui.allBtn.setAttribute('aria-pressed', String(mode === 'all'));
    scheduleSave();
  }

  function build() {
    const host = document.createElement('div');
    host.setAttribute('data-tuning-panel', id);
    const root = host.attachShadow({ mode: 'open' });
    // パネル内のキー入力をアプリのショートカットに渡さない
    for (const t of ['keydown', 'keyup', 'keypress']) host.addEventListener(t, (e) => e.stopPropagation());

    const [v, hz] = position.split('-');
    const style = document.createElement('style');
    style.textContent = STYLE.replaceAll('__V__', v).replaceAll('__H__', hz);
    root.append(style);

    const toggle = h('button', {
      class: 'toggle', type: 'button', title: hotkey ? `調整パネル（${hotkey}）` : '調整パネル',
      'aria-label': '調整パネル', 'aria-expanded': 'false', html: ICON.sliders,
    });
    toggle.onclick = () => api.toggle();

    const diffBtn = h('button', { class: 'seg', type: 'button', text: '差分' });
    const allBtn = h('button', { class: 'seg', type: 'button', text: '全部' });
    diffBtn.onclick = () => setMode('diff');
    allBtn.onclick = () => setMode('all');
    const copyAll = iconButton(ICON.copy, 'コピー', () => copy().then(() => flash(copyAll)));
    const resetAll = iconButton(ICON.reset, 'すべて既定値に戻す', () => {
      if (ui.undo) {
        for (const [k, val] of ui.undo) set(k, val);
        endUndo();
        return;
      }
      const snapshot = changedPaths().map((k) => [k, values.get(k)]);
      reset();
      ui.undo = snapshot;
      resetAll.innerHTML = '';
      resetAll.append(h('span', { class: 'undo', text: '戻す' }));
      resetAll.title = '元に戻す';
      ui.undoTimer = setTimeout(endUndo, 4000);
      refreshCounts();
    });
    const closeBtn = iconButton(ICON.close, '閉じる', () => api.close());

    const head = h('div', { class: 'head' },
      h('span', { class: 'title', text: title }),
      h('div', { class: 'segs', role: 'group', 'aria-label': 'コピーする範囲' }, diffBtn, allBtn),
      copyAll, resetAll, closeBtn,
    );
    const body = h('div', { class: 'body' });
    const secCounts = new Map();
    for (const s of sections) body.append(buildSection(s, secCounts));

    const panel = h('div', { class: 'panel', role: 'dialog', 'aria-label': '調整パネル' }, head, body);
    panel.hidden = !state.open;
    root.append(panel, toggle);
    document.body.append(host);

    ui = { host, panel, toggle, diffBtn, allBtn, resetAll, secCounts, undo: null, undoTimer: 0 };
    toggle.setAttribute('aria-expanded', String(state.open));
    setMode(state.mode);
    refreshCounts();

    if (hotkey) {
      ui.onKey = (e) => {
        if (matchHotkey(e, hotkey)) { e.preventDefault(); api.toggle(); }
      };
      window.addEventListener('keydown', ui.onKey);
    }

    function endUndo() {
      clearTimeout(ui.undoTimer);
      ui.undo = null;
      resetAll.innerHTML = ICON.reset;
      resetAll.title = 'すべて既定値に戻す';
      refreshCounts();
    }
  }

  function buildSection(s, secCounts) {
    const count = h('span', { class: 'count' });
    secCounts.set(s.id, count);
    const open = !state.collapsed.has(s.id);
    const summary = h('button', { class: 'sec-toggle', type: 'button', 'aria-expanded': String(open) },
      h('span', { class: 'chev', html: ICON.chev }),
      h('span', { class: 'sec-label', text: s.label }),
      count,
    );
    const copyBtn = iconButton(ICON.copy, `「${s.label}」をコピー`, () => copy(state.mode, s.id).then(() => flash(copyBtn)));
    const rowsEl = h('div', { class: 'rows' });
    rowsEl.hidden = !open;
    summary.onclick = () => {
      const nowOpen = rowsEl.hidden;
      rowsEl.hidden = !nowOpen;
      summary.setAttribute('aria-expanded', String(nowOpen));
      if (nowOpen) state.collapsed.delete(s.id); else state.collapsed.add(s.id);
      scheduleSave();
    };
    const headEls = [summary];
    let secHelp = null;
    if (s.help) {
      secHelp = h('p', { class: 'help', text: s.help });
      secHelp.hidden = true;
      headEls.push(helpButton(secHelp));
    }
    headEls.push(copyBtn);
    if (secHelp) rowsEl.append(secHelp);
    for (const p of s.params) rowsEl.append(buildRow(p));
    return h('section', { class: 'sec' }, h('div', { class: 'sec-head' }, ...headEls), rowsEl);
  }

  function buildRow(p) {
    if (p.type === 'action') {
      const b = h('button', { class: 'action', type: 'button', text: p.label });
      b.onclick = () => p.onClick?.(api);
      return h('div', { class: 'row action-row' }, b);
    }
    const dot = h('button', { class: 'dot', type: 'button', title: '既定値に戻す', 'aria-label': `${p.label}を既定値に戻す` });
    dot.onclick = () => reset(p.path);
    const label = h('span', { class: 'label', text: p.label, title: p.path });
    label.ondblclick = () => reset(p.path);
    const labelCell = h('div', { class: 'label-cell' }, dot, label);
    let help = null;
    if (p.help) {
      help = h('p', { class: 'help', text: p.help });
      help.hidden = true;
      labelCell.append(helpButton(help));
    }

    const ctl = h('div', { class: 'ctl' });
    let update;
    if (p.type === 'number') {
      const range = h('input', { type: 'range', min: p.min, max: p.max, step: p.step, 'aria-label': p.label });
      const num = h('input', { class: 'num', type: 'number', step: p.step, 'aria-label': p.label });
      range.oninput = () => set(p.path, range.valueAsNumber);
      num.onchange = () => { if (num.value !== '') set(p.path, num.valueAsNumber); else update(); };
      ctl.append(range, num, h('span', { class: 'unit', text: p.unit || '' }));
      update = () => {
        const v = values.get(p.path);
        range.value = String(v);
        if (activeIn(num) !== num) num.value = fmtNum(p, v);
      };
    } else if (p.type === 'boolean') {
      const cb = h('input', { type: 'checkbox', 'aria-label': p.label });
      cb.onchange = () => set(p.path, cb.checked);
      ctl.append(cb);
      update = () => { cb.checked = values.get(p.path); };
    } else if (p.type === 'select') {
      const sel = h('select', { 'aria-label': p.label });
      for (const o of p.options) {
        const [val, text] = typeof o === 'object' ? [o.value, o.label ?? o.value] : [o, o];
        sel.append(h('option', { value: val, text }));
      }
      sel.onchange = () => set(p.path, sel.value);
      ctl.append(sel);
      update = () => { sel.value = values.get(p.path); };
    } else if (p.type === 'color') {
      const swatch = h('input', { type: 'color', 'aria-label': p.label });
      const hex = h('input', { class: 'text', type: 'text', spellcheck: 'false', 'aria-label': p.label });
      swatch.oninput = () => set(p.path, swatch.value);
      hex.onchange = () => set(p.path, hex.value.trim());
      ctl.append(swatch, hex);
      update = () => {
        const v = values.get(p.path);
        if (/^#[0-9a-f]{6}$/i.test(v)) swatch.value = v;
        if (activeIn(hex) !== hex) hex.value = v;
      };
    } else {
      const txt = h('input', { class: 'text wide', type: 'text', spellcheck: 'false', 'aria-label': p.label });
      txt.onchange = () => set(p.path, txt.value);
      ctl.append(txt);
      update = () => { if (activeIn(txt) !== txt) txt.value = values.get(p.path); };
    }

    const row = h('div', { class: `row ${p.type}` }, labelCell, ctl);
    const wrap = h('div', {}, row);
    if (help) wrap.append(help);
    const fullUpdate = () => {
      update();
      row.classList.toggle('changed', isChanged(p.path));
    };
    rows.set(p.path, { update: fullUpdate });
    fullUpdate();
    return wrap;
  }

  function iconButton(icon, label, onClick) {
    const b = h('button', { class: 'icon', type: 'button', title: label, 'aria-label': label, html: icon });
    b.onclick = onClick;
    return b;
  }

  function helpButton(helpEl) {
    const b = h('button', { class: 'q', type: 'button', text: '?', title: '説明', 'aria-label': '説明', 'aria-expanded': 'false' });
    b.onclick = () => {
      helpEl.hidden = !helpEl.hidden;
      b.setAttribute('aria-expanded', String(!helpEl.hidden));
    };
    return b;
  }

  function flash(btn) {
    const prev = btn.innerHTML;
    btn.innerHTML = ICON.check;
    setTimeout(() => { btn.innerHTML = prev; }, 900);
  }
}

// ---- 補助 ----

function normalize(section, p) {
  const type = p.type || inferType(p);
  const out = { ...p, type, path: `${section.id}.${p.key}`, sectionId: section.id, label: p.label ?? p.key };
  if (type === 'number') {
    const v = Number(p.value);
    out.value = v;
    out.min = p.min ?? Math.min(0, v * 2);
    out.max = p.max ?? (v === 0 ? 1 : Math.max(0, v * 2));
    out.step = p.step ?? (Number.isInteger(v) && out.max - out.min > 10 ? 1 : 0.01);
  }
  if (type === 'color' && typeof p.value === 'string') out.value = p.value.toLowerCase();
  return out;
}

function inferType(p) {
  if (typeof p.onClick === 'function') return 'action';
  if (Array.isArray(p.options)) return 'select';
  if (typeof p.value === 'number') return 'number';
  if (typeof p.value === 'boolean') return 'boolean';
  if (typeof p.value === 'string' && /^#[0-9a-f]{6}$/i.test(p.value)) return 'color';
  return 'text';
}

function coerce(p, v) {
  if (p.type === 'number') {
    const n = Number(v);
    return Number.isFinite(n) ? Number(n.toFixed(decimals(p.step))) : p.value;
  }
  if (p.type === 'boolean') return !!v;
  if (p.type === 'color') return String(v).toLowerCase();
  return String(v);
}

function same(a, b) {
  return a === b || (typeof a === 'number' && typeof b === 'number' && Math.abs(a - b) < 1e-9);
}

function decimals(step) {
  const s = String(step);
  return s.includes('e-') ? Number(s.split('e-')[1]) : (s.split('.')[1] || '').length;
}

function fmtNum(p, v) {
  return Number(v).toFixed(decimals(p.step));
}

function fmt(p, v) {
  if (p.type === 'number') return `${fmtNum(p, v)}${p.unit || ''}`;
  return String(v);
}

function cssValue(p, v) {
  if (p.type === 'number') return CSS_UNITS.has(p.unit) ? `${v}${p.unit}` : String(v);
  if (p.type === 'boolean') return v ? '1' : '0';
  return String(v);
}

function activeIn(el) {
  return el.getRootNode().activeElement;
}

function matchHotkey(e, combo) {
  const parts = combo.toLowerCase().split('+');
  const key = parts.pop();
  const want = { alt: parts.includes('alt'), ctrl: parts.includes('ctrl'), meta: parts.includes('meta'), shift: parts.includes('shift') };
  if (e.altKey !== want.alt || e.ctrlKey !== want.ctrl || e.metaKey !== want.meta || e.shiftKey !== want.shift) return false;
  const k = e.key.length === 1 ? e.key.toLowerCase() : e.key.toLowerCase();
  return k === key || e.code.toLowerCase() === `key${key}`;
}

async function writeClipboard(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.cssText = 'position:fixed;opacity:0;pointer-events:none';
    document.body.append(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch {}
    ta.remove();
    return ok;
  }
}

function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null) continue;
    if (k === 'text') el.textContent = v;
    else if (k === 'html') el.innerHTML = v;
    else el.setAttribute(k, String(v));
  }
  el.append(...children);
  return el;
}

const svg = (d) =>
  `<svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;

const ICON = {
  sliders: svg('<path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11"/><circle cx="6" cy="4.5" r="1.6" fill="var(--bg)"/><circle cx="10.5" cy="8" r="1.6" fill="var(--bg)"/><circle cx="5" cy="11.5" r="1.6" fill="var(--bg)"/>'),
  copy: svg('<rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 3.5v-.5a1 1 0 0 0-1-1h-6a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h.5"/>'),
  reset: svg('<path d="M3 8a5 5 0 1 0 1.6-3.7"/><path d="M3 2.5v2.5h2.5"/>'),
  close: svg('<path d="M4 4l8 8M12 4l-8 8"/>'),
  chev: svg('<path d="M6 4l4 4-4 4"/>'),
  check: svg('<path d="M3.5 8.5l3 3 6-7"/>'),
};

const STYLE = `
:host { all: initial; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
.toggle, .panel {
  --bg: rgba(250, 250, 250, 0.97);
  --fg: #2b2b2b;
  --muted: #7a7a7a;
  --faint: #b5b5b5;
  --line: rgba(0, 0, 0, 0.09);
  --hover: rgba(0, 0, 0, 0.05);
  --field: rgba(0, 0, 0, 0.04);
  --shadow: 0 6px 24px rgba(0, 0, 0, 0.12);
  font: 11px/1.35 system-ui, -apple-system, "Segoe UI", "Hiragino Sans", "Noto Sans JP", sans-serif;
  color: var(--fg);
  -webkit-font-smoothing: antialiased;
}
@media (prefers-color-scheme: dark) {
  .toggle, .panel {
    --bg: rgba(30, 30, 30, 0.97);
    --fg: #dcdcdc;
    --muted: #8f8f8f;
    --faint: #5c5c5c;
    --line: rgba(255, 255, 255, 0.09);
    --hover: rgba(255, 255, 255, 0.06);
    --field: rgba(255, 255, 255, 0.05);
    --shadow: 0 6px 24px rgba(0, 0, 0, 0.5);
  }
}
button { font: inherit; color: inherit; background: none; border: 0; padding: 0; margin: 0; cursor: pointer; }
button:focus-visible, input:focus-visible, select:focus-visible { outline: 1px solid var(--muted); outline-offset: 1px; }
button:disabled { opacity: 0.35; cursor: default; }

.toggle {
  position: fixed; __V__: 10px; __H__: 10px; z-index: 2147483647;
  width: 24px; height: 24px; border-radius: 6px;
  display: grid; place-items: center;
  background: var(--bg); color: var(--muted);
  border: 1px solid var(--line);
  opacity: 0.35; transition: opacity 0.15s;
}
.toggle:hover, .toggle:focus-visible, .toggle[aria-expanded="true"] { opacity: 1; }

.panel {
  position: fixed; __V__: 40px; __H__: 10px; z-index: 2147483647;
  width: min(288px, calc(100vw - 20px));
  max-height: calc(100vh - 56px);
  display: flex; flex-direction: column;
  background: var(--bg);
  border: 1px solid var(--line); border-radius: 8px;
  box-shadow: var(--shadow);
  -webkit-backdrop-filter: blur(8px); backdrop-filter: blur(8px);
}
.head {
  display: flex; align-items: center; gap: 2px;
  padding: 5px 6px 5px 10px;
  border-bottom: 1px solid var(--line);
}
.title { color: var(--muted); margin-right: auto; letter-spacing: 0.02em; }
.segs { display: flex; border-radius: 5px; background: var(--field); padding: 1px; margin-right: 2px; }
.seg { padding: 2px 7px; border-radius: 4px; color: var(--muted); font-variant-numeric: tabular-nums; }
.seg[aria-pressed="true"] { background: var(--bg); color: var(--fg); box-shadow: 0 0 0 1px var(--line); }
.icon { width: 22px; height: 22px; display: grid; place-items: center; border-radius: 5px; color: var(--muted); }
.icon:hover:not(:disabled) { background: var(--hover); color: var(--fg); }
.undo { font-size: 10px; white-space: nowrap; padding: 0 2px; }
.icon:has(.undo) { width: auto; padding: 0 4px; }

.body { overflow: auto; padding: 2px 0 6px; overscroll-behavior: contain; }
.sec + .sec { border-top: 1px solid var(--line); }
.sec-head { display: flex; align-items: center; gap: 2px; padding: 3px 6px 3px 4px; }
.sec-toggle { flex: 1; min-width: 0; display: flex; align-items: center; gap: 4px; padding: 3px 2px; border-radius: 4px; text-align: left; }
.sec-toggle:hover { background: var(--hover); }
.chev { display: grid; color: var(--faint); transition: transform 0.15s; }
.chev svg { width: 11px; height: 11px; }
.sec-toggle[aria-expanded="true"] .chev { transform: rotate(90deg); }
.sec-label { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.count { color: var(--muted); font-variant-numeric: tabular-nums; }
.count:not(:empty)::before { content: "· "; }
.sec-head .icon { width: 20px; height: 20px; }
.sec-head .icon svg { width: 12px; height: 12px; }

.rows { padding: 0 8px 4px 6px; }
.row { display: grid; grid-template-columns: 104px 1fr; align-items: center; gap: 6px; min-height: 24px; }
.label-cell { display: flex; align-items: center; gap: 3px; min-width: 0; }
.dot { width: 9px; height: 9px; flex: none; border-radius: 50%; display: grid; place-items: center; cursor: default; }
.dot::after { content: ""; width: 5px; height: 5px; border-radius: 50%; background: transparent; }
.row.changed .dot { cursor: pointer; }
.row.changed .dot::after { background: var(--fg); }
.row.changed .label { font-weight: 600; }
.label { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--fg); cursor: default; }
.q {
  flex: none; width: 13px; height: 13px; border-radius: 50%;
  border: 1px solid var(--line); color: var(--muted);
  font-size: 9px; line-height: 11px; text-align: center;
}
.q:hover, .q[aria-expanded="true"] { color: var(--fg); border-color: var(--muted); }
.help { margin: 0 0 5px 12px; padding: 4px 6px; color: var(--muted); background: var(--field); border-radius: 4px; white-space: pre-wrap; }
.rows > .help { margin-left: 2px; }

.ctl { display: flex; align-items: center; gap: 4px; min-width: 0; }
.unit { color: var(--muted); width: 16px; flex: none; }
input, select { font: inherit; color: var(--fg); margin: 0; }
.num, .text, select {
  height: 20px; border: 1px solid transparent; border-radius: 4px; background: var(--field);
  padding: 0 4px; font-variant-numeric: tabular-nums;
}
.num:hover, .text:hover, select:hover { border-color: var(--line); }
.num { width: 46px; text-align: right; -moz-appearance: textfield; }
.num::-webkit-outer-spin-button, .num::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.text { width: 72px; }
.text.wide, select { flex: 1; width: 100%; min-width: 0; }
input[type="range"] {
  flex: 1; min-width: 0; height: 16px; background: none; -webkit-appearance: none; appearance: none; cursor: pointer;
}
input[type="range"]::-webkit-slider-runnable-track { height: 2px; background: var(--line); border-radius: 1px; }
input[type="range"]::-moz-range-track { height: 2px; background: var(--line); border-radius: 1px; }
input[type="range"]::-webkit-slider-thumb {
  -webkit-appearance: none; width: 10px; height: 10px; margin-top: -4px; border-radius: 50%;
  background: var(--bg); border: 1px solid var(--muted);
}
input[type="range"]::-moz-range-thumb { width: 9px; height: 9px; border-radius: 50%; background: var(--bg); border: 1px solid var(--muted); }
input[type="range"]:hover::-webkit-slider-thumb { border-color: var(--fg); }
input[type="checkbox"] {
  -webkit-appearance: none; appearance: none; width: 24px; height: 14px; border-radius: 7px;
  background: var(--field); border: 1px solid var(--line); position: relative; cursor: pointer;
}
input[type="checkbox"]::after {
  content: ""; position: absolute; top: 1px; left: 1px; width: 10px; height: 10px; border-radius: 50%;
  background: var(--muted); transition: transform 0.12s;
}
input[type="checkbox"]:checked { background: var(--muted); }
input[type="checkbox"]:checked::after { transform: translateX(10px); background: var(--bg); }
input[type="color"] {
  -webkit-appearance: none; appearance: none; width: 20px; height: 20px; padding: 0; border: 1px solid var(--line);
  border-radius: 4px; background: none; cursor: pointer; flex: none;
}
input[type="color"]::-webkit-color-swatch-wrapper { padding: 2px; }
input[type="color"]::-webkit-color-swatch { border: 0; border-radius: 2px; }
input[type="color"]::-moz-color-swatch { border: 0; border-radius: 2px; }
.action-row { display: block; padding: 3px 0 3px 12px; }
.action { width: 100%; height: 22px; border-radius: 4px; background: var(--field); color: var(--fg); }
.action:hover { background: var(--hover); box-shadow: inset 0 0 0 1px var(--line); }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;
