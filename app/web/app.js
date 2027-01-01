(() => {
'use strict';
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

// ------------------------------------------------------------------ helpers
const params = new URLSearchParams(location.search);
let TOKEN = params.get('t') || '';
try {
  if (TOKEN) { sessionStorage.setItem('vh_token', TOKEN); history.replaceState(null, '', location.pathname); }
  else TOKEN = sessionStorage.getItem('vh_token') || '';
} catch (_) { /* storage may be unavailable */ }

async function api(path, opt = {}) {
  const r = await fetch('/api' + path, {
    method: opt.method || 'GET',
    headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' },
    body: opt.body ? JSON.stringify(opt.body) : undefined,
    keepalive: !!opt.keepalive,
  });
  let data = null;
  try { data = await r.json(); } catch (_) { /* non-JSON */ }
  if (!r.ok) throw new Error((data && data.error) || ('Lỗi ' + r.status));
  return data;
}
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fold = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'd').toLowerCase();
const IC = {
  download: '<path d="M12 3v12m0 0l-4-4m4 4l4-4M4 17v3h16v-3"/>',
  undo: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5"/>',
  play: '<path d="M7 4l13 8-13 8z"/>',
  folder: '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
  check: '<path d="M5 12l5 5 9-10"/>',
  circle: '<circle cx="12" cy="12" r="7"/>',
  alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h8"/>',
  checkCircle: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
  open: '<path d="M3 18V6a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v2M3 18l2.6-7a1.5 1.5 0 0 1 1.4-1h13.5a1 1 0 0 1 1 1.3L19.4 17a1.5 1.5 0 0 1-1.4 1z"/>',
  pad: '<path d="M7 7h10a5 5 0 0 1 4.8 6.4l-.7 2.6a2.6 2.6 0 0 1-4.5 1L15 15H9l-1.6 2a2.6 2.6 0 0 1-4.5-1l-.7-2.600A5 5 0 0 1 7 7zM7.500 10v3M6 11.500h3M16 11h.01"/>',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.300 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.300 8-3"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6zM8.500 12l2.500 2.500 4.500-5"/>',
  power: '<path d="M12 3v9M7 6.500a8 8 0 1 0 10 0"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5zM3 12.500l9 5 9-5M3 16.500l9 5 9-5"/>',
  languages: '<path d="M4 5h9M8.500 3v2M11 5c-.8 4-3.500 7-7 8.500M6 9c1.200 2.200 3.200 3.800 5.500 4.500M13 21l4.500-10L22 21M14.500 18h6"/>',
};
const ic = n => `<svg viewBox="0 0 24 24" aria-hidden="true">${IC[n]}</svg>`;
const store = {
  get(k) { try { return localStorage.getItem(k); } catch (_) { return null; } },
  set(k, v) { try { localStorage.setItem(k, v); } catch (_) { /* ignore */ } },
};

function toast(msg, err = false) {
  const t = document.createElement('div');
  t.className = 'toast' + (err ? ' err' : '');
  t.textContent = msg;
  $('#toasts').appendChild(t);
  setTimeout(() => t.remove(), err ? 7000 : 4000);
}

function confirmDlg(title, body, okLabel, danger = false) {
  return choiceDlg(title, body, okLabel, '', danger).then(r => r === 'ok');
}

// 'ok', 'alt' (the middle button, shown when altLabel is given) or '' when cancelled
function choiceDlg(title, body, okLabel, altLabel = '', danger = false) {
  return new Promise(res => {
    const d = $('#confirmDlg');
    $('#cfTitle').textContent = title;
    $('#cfBody').textContent = body;
    const ok = $('#cfOk');
    ok.textContent = okLabel;
    ok.className = 'btn' + (danger ? ' btn-danger' : '');
    $('#cfAlt').textContent = altLabel;
    $('#cfAlt').hidden = !altLabel;
    d.returnValue = '';
    d.addEventListener('close', () => res(['ok', 'alt'].includes(d.returnValue) ? d.returnValue : ''), { once: true });
    d.showModal();
  });
}

// -------------------------------------------------------------------- state
const S = {
  games: [], status: {}, id: null, summary: {}, art: {},
  view: 'library',                       // 'library' (grid of every translated game) or 'game' (detail of S.id)
  task: null, busy: {},
  update: null, updating: '', restarting: false,
};
const STATUS_TEXT = { patched: 'Đã Việt hóa', clean: 'Chưa Việt hóa', foreign: 'Cần xác minh tệp', nogame: 'Không thấy game', running: 'Game đang chạy', loading: 'Đang kiểm tra…' };
const STATUS_CLASS = { patched: 'patched', clean: '', foreign: 'warn', nogame: 'bad', running: 'warn', loading: '' };
const cur = () => S.games.find(g => g.id === S.id);
const st = id => S.status[id] || { state: 'loading' };

// Steam artwork cached on this PC (fetched with the token, shown as blob URLs)
async function loadArt(g, kind) {
  const key = g.id + ':' + kind;
  if (key in S.art) return S.art[key];
  S.art[key] = null;
  if (!g.has_art) return null;
  try {
    const r = await fetch(`/api/games/${g.id}/art?kind=${kind}`, { headers: { 'X-Token': TOKEN } });
    if (r.ok) S.art[key] = URL.createObjectURL(await r.blob());
  } catch (_) { /* no art */ }
  return S.art[key];
}

// ------------------------------------------------------ sidebar and library
const isInstalled = id => { const s = st(id); return s.state === 'patched' || !!s.patched; };
const percent = g => g.stats.total ? Math.round(g.stats.done / g.stats.total * 100) : 0;
const dotClass = s => s.state === 'patched' ? 'patched' : s.state === 'nogame' ? 'bad' : (s.state === 'foreign' || s.state === 'running') ? 'warn' : s.state === 'loading' ? 'loading' : '';
const stateText = s => s.state === 'clean' ? 'Chưa cài' : (STATUS_TEXT[s.state] || '');
const initial = g => esc(g.name.trim().charAt(0).toUpperCase());
// Rebuild a list only when its markup changed, so hover and keyboard focus survive the status polling
function paint(el, html) {
  if (el._html === html) return;
  const focused = el.contains(document.activeElement) ? document.activeElement.dataset.id : null;
  el._html = html;
  el.innerHTML = html;
  if (focused) { const b = $$('[data-id]', el).find(x => x.dataset.id === focused); if (b) b.focus({ preventScroll: true }); }
}

// Sidebar: only the games that currently have the Vietnamese patch installed
function renderSidebar() {
  const items = S.games.filter(g => isInstalled(g.id));
  const checking = S.games.some(g => st(g.id).state === 'loading');
  $('#libCount').textContent = S.games.length ? String(S.games.length) : '';
  $('#instCount').textContent = items.length ? String(items.length) : '';
  const nav = $('#navLibrary');
  if (S.view === 'library') nav.setAttribute('aria-current', 'page'); else nav.removeAttribute('aria-current');
  paint($('#gameList'), items.map(g => {
    const s = st(g.id);
    const cap = S.art[g.id + ':capsule'];
    return `<button type="button" class="game-item" data-id="${esc(g.id)}" aria-current="${S.view === 'game' && g.id === S.id}" style="--game:${esc(g.accent)}">
      <span class="thumb" aria-hidden="true">${initial(g)}${cap ? `<img alt="" src="${cap}">` : ''}</span>
      <span><span class="gi-name" title="${esc(g.name)}">${esc(g.name)}</span>
      <span class="gi-sub"><i class="dot ${dotClass(s)}"></i>${s.state === 'running' ? 'Game đang chạy' : `Bản dịch ${percent(g)}%`}</span></span></button>`;
  }).join('') || `<p class="side-empty">${checking ? 'Đang kiểm tra…' : 'Chưa cài game nào. Chọn một game trong thư viện để cài.'}</p>`);
}

// Library: every game that has a Vietnamese translation, installed or not
function renderLibrary() {
  const q = fold($('#gameSearch').value.trim());
  const items = S.games.filter(g => !q || fold(g.name).includes(q));
  const installed = S.games.filter(g => isInstalled(g.id)).length;
  $('#libSub').textContent = S.games.length ? `${S.games.length} game có bản dịch · ${installed} đã cài` : '';
  paint($('#grid'), items.map(g => {
    const s = st(g.id);
    const cap = S.art[g.id + ':capsule'];
    // an installed game is marked by the tick on its cover, so the line under it is only for other news
    const note = [s.state === 'patched' ? '' : stateText(s), percent(g) < 100 ? `bản dịch ${percent(g)}%` : ''].filter(Boolean).join(' · ');
    return `<button type="button" class="game-card" data-id="${esc(g.id)}" style="--game:${esc(g.accent)}">
      <span class="cover" aria-hidden="true">${cap ? `<img alt="" src="${cap}">` : `<span class="cover-initial">${initial(g)}</span>`}${isInstalled(g.id) ? `<span class="badge">${ic('check')}Đã cài</span>` : ''}</span>
      <span class="card-name">${esc(g.name)}${isInstalled(g.id) ? '<span class="sr-only"> (đã cài)</span>' : ''}</span>
      ${note ? `<span class="gi-sub"><i class="dot ${dotClass(s)}"></i>${esc(note)}</span>` : ''}</button>`;
  }).join('') || '<p class="muted">Không có game phù hợp.</p>');
}
const renderLists = () => { renderSidebar(); renderLibrary(); };

// -------------------------------------------------------------------- hero
function renderHero() {
  const g = cur(); if (!g) return;
  const s = st(g.id);
  $('#view').style.setProperty('--game', g.accent);
  const hero = S.art[g.id + ':hero'];
  $('#heroArt').style.backgroundImage = hero ? `url("${hero}")` : '';
  $('#hName').textContent = g.name;                       // always the original name
  const chip = $('#hStatus');
  chip.textContent = STATUS_TEXT[s.state] || '';
  chip.className = 'chip ' + (STATUS_CLASS[s.state] || '');
  const busy = !!S.busy[g.id];
  const canAct = !busy && ['clean', 'patched'].includes(s.state);
  $('#hActions').innerHTML = `
    ${s.state === 'patched' ? `<button type="button" class="btn btn-remove" data-act="restore" ${canAct ? '' : 'disabled'}>${ic('undo')}Gỡ Việt hóa</button>` : ''}
    <button type="button" class="btn btn-lg" data-act="install" ${canAct ? '' : 'disabled'}>${ic('download')}${s.state === 'patched' ? 'Cập nhật bản dịch' : 'Cài Việt hóa'}</button>`;
}

// ---------------------------------------------------------------- overview
// one step of the instructions: {icon, title, text, more}; a game the player added has plain strings
function stepCard(step, i) {
  const s = typeof step === 'string' ? { text: step } : step;
  return `<li class="step"><div class="step-top"><span class="step-n">${String(i + 1).padStart(2, '0')}</span>${s.icon && IC[s.icon] ? ic(s.icon) : ''}</div>
    ${s.title ? `<h3>${esc(s.title)}</h3>` : ''}<p>${esc(s.text)}</p>
    ${s.more ? `<button type="button" class="step-more" data-act="guide" data-step="${i}" data-id="guide${i}">${esc(s.more.label)} <span aria-hidden="true">→</span></button>` : ''}</li>`;
}

// The two cards on top: where the game is, and how far its translation is
function renderFolder(g, s) {
  const dir = s.game_dir || g.game_dir;
  const card = $('#folderCard'), found = s.state !== 'nogame' && !!dir, loading = s.state === 'loading';
  card.classList.toggle('needs', !found && !loading);
  paint($('#folderState'), loading ? 'Đang kiểm tra…' : found ? `${ic('checkCircle')}Đã tìm thấy game hợp lệ` : `${ic('alert')}Chưa tìm thấy game`);
  $('#folderPath').textContent = found ? dir : 'Trỏ tới thư mục chứa game để cài Việt hóa';
  $('#folderPath').title = found ? dir : '';
  $('#copyPath').hidden = !found;
  paint($('#copyPath'), `${ic('copy')}Copy`);
  const fb = $('#folderBtn');
  fb.textContent = found ? 'Đổi thư mục' : 'Chọn thư mục game';
  fb.className = 'btn' + (found ? ' btn-text' : '');
  paint($('#folderOpen'), `${ic('open')}Mở thư mục`);
  $('#folderOpen').hidden = !found;
  const facts = [];
  if (found && s.build) facts.push(['pad', 'Steam Build #' + esc(s.build)]);
  if (found && s.free_gb != null) facts.push(['disk', `Dung lượng trống: <b>${s.free_gb} GB</b>`]);
  if (g.safety) facts.push(['shield good', esc(g.safety)]);
  paint($('#facts'), facts.map(([icon, text]) => {
    const [name, tone] = icon.split(' ');
    return `<li${tone ? ` class="${tone}"` : ''}>${ic(name)}<span>${text}</span></li>`;
  }).join(''));
}

function renderProgress(g, sum) {
  const { done, total } = sum.stats;
  const pct = total ? done / total : 0, whole = total > 0 && done === total;
  const percent = whole ? 100 : Math.floor(pct * 100);                   // never round an unfinished one up to 100
  const parts = g.parts || [];
  const d = $('#donut');
  paint(d, donut(pct, percent, whole));
  d.setAttribute('aria-label', `Đã dịch ${percent} phần trăm`);
  $('#sumTitle').textContent = `Tiến độ dịch: ${percent}%`;
  $('#sumSub').textContent = !total ? 'Chưa có bản dịch.' : !whole ? 'Bản dịch đang được hoàn thiện.'
    : parts.length ? `Sẵn sàng cài đặt cho cả ${parts.length} chương.` : 'Sẵn sàng cài đặt.';
  $('#parts').hidden = !parts.length;
  paint($('#parts'), parts.map(p => `<li class="${whole ? 'done' : ''}">${esc(p)}${whole ? ic('check') : ''}</li>`).join(''));
}

function donut(pct, percent, whole) {
  const C = 2 * Math.PI * 52;
  return `<svg viewBox="0 0 120 120" aria-hidden="true"><defs><linearGradient id="dg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#6ee7b7"/><stop offset="1" stop-color="#10b981"/></linearGradient></defs>
    <circle class="trk" cx="60" cy="60" r="52"/><circle class="val" cx="60" cy="60" r="52" stroke-dasharray="${(pct * C).toFixed(1)} ${C.toFixed(1)}"/></svg>
    <div class="donut-label"><b>${percent}%</b><span>${whole ? 'Hoàn tất' : 'Đã dịch'}</span></div>`;
}
function renderOverview() {
  const g = cur(); if (!g) return;
  const s = st(g.id);
  const sum = S.summary[g.id] || { stats: g.stats, groups: [] };
  const t = S.task && S.task.game === g.id ? S.task : null;

  const alerts = [];
  if (s.state === 'foreign') alerts.push(['bad', 'Tệp game đang chứa chỉnh sửa lạ và không có bản sao lưu hợp lệ. Hãy dùng “Xác minh tính toàn vẹn tệp” của nền tảng game rồi quay lại.']);
  if (s.state === 'running') alerts.push(['', 'Game đang chạy. Hãy thoát game trước khi cài hoặc gỡ Việt hóa.']);
  if (s.note) alerts.push(['', s.note + ' Hãy bấm cài lại.']);
  if (s.warn) alerts.push(['bad', s.warn, s.warn_action]);
  $('#alerts').innerHTML = alerts.map(a => `<div class="alert ${a[0]}" role="alert">${ic('alert')}<span>${esc(a[1])}</span>${a[2] ?
    `<button type="button" class="btn alert-btn" data-act="warn-action" ${S.busy[g.id] ? 'disabled' : ''}>${esc(a[2].label)}</button>` : ''}</div>`).join('');

  // Only touch the DOM when the content really changes: re-creating the spinner restarts its CSS animation (looks jerky)
  const taskKey = t && t.state === 'running' ? `${t.kind}:${t.game}` : '';
  const taskBox = $('#taskBox');
  if (taskBox.dataset.key !== taskKey) {
    taskBox.dataset.key = taskKey;
    taskBox.innerHTML = taskKey
      ? `<div class="task" role="status"><span class="spin" aria-hidden="true"></span><div><strong>${t.kind === 'install' ? 'Đang cài Việt hóa…' : 'Đang gỡ Việt hóa…'}</strong><p class="muted task-step" id="taskStep">${esc(t.step || '')}</p></div></div>` : '';
  }

  renderFolder(g, s);
  renderProgress(g, sum);

  const steps = g.how_to || [];
  $('#stepsList').closest('.steps').hidden = !steps.length;                 // a game may have no steps
  paint($('#stepsList'), steps.map(stepCard).join(''));
  $('#manage').innerHTML = g.builtin ? '' : '<button type="button" class="link" data-act="delete">Xóa khỏi danh sách</button>';
}
async function loadSummary(id) {
  try { S.summary[id] = await api(`/games/${id}/summary`); } catch (_) { /* keep old */ }
  if (id === S.id) renderOverview();
}

// ------------------------------------------------------------- game select
async function loadStatus(id) {
  let next;
  try { next = await api(`/games/${id}/status`); }
  catch (e) { next = { state: 'clean', detail: e.message }; }
  const changed = JSON.stringify(next) !== JSON.stringify(S.status[id]);
  S.status[id] = next;
  if (!changed) return;                      // avoid needless DOM churn
  renderLists();
  if (id === S.id) { renderHero(); renderOverview(); }
}
const refreshAll = () => S.games.forEach(g => { if (!S.busy[g.id]) loadStatus(g.id); });
function showLibrary() {
  const from = S.view === 'game' ? S.id : null;
  S.view = 'library';
  $('#view').hidden = true;
  $('#empty').hidden = S.games.length > 0;
  $('#library').hidden = !S.games.length;
  renderLists();
  if (from) {                                // back from a game: keep the keyboard where the user was
    const card = $$('.game-card').find(c => c.dataset.id === from);
    if (card) { card.focus({ preventScroll: true }); card.scrollIntoView({ block: 'nearest' }); }
    refreshAll();
  }
}
async function selectGame(id) {
  if (S.view === 'game' && S.id === id) return;
  const fromLibrary = S.view === 'library';
  S.view = 'game';
  S.id = id;
  $('#empty').hidden = true; $('#library').hidden = true; $('#view').hidden = false;
  $('#main').scrollTop = 0;
  renderSidebar(); renderHero(); renderOverview();
  if (fromLibrary) $('#backBtn').focus({ preventScroll: true });
  loadStatus(id); loadSummary(id);
  const g = cur();
  Promise.all([loadArt(g, 'hero'), loadArt(g, 'capsule')]).then(() => { if (S.id === id) { renderHero(); renderLists(); } });
}
async function loadGames() {
  S.games = await api('/games');
  S.id = null;
  showLibrary();
  S.games.forEach(g => { loadStatus(g.id); loadArt(g, 'capsule').then(renderLists); });
}

// ------------------------------------------------------------------- tasks
async function runTask(kind, body = {}) {
  const g = cur(); if (!g) return;
  if (kind === 'restore' && !(await confirmDlg('Gỡ Việt hóa?', `Khôi phục các tệp gốc của ${g.name} từ bản sao lưu.`, 'Gỡ Việt hóa', true))) return;
  const ask = st(g.id).ask;                                // e.g. a tool the game needs, installed only if the player agrees
  if (kind === 'install' && ask && !(ask.option in body)) {
    const c = await choiceDlg(ask.title, ask.body, ask.ok, ask.alt);
    if (!c) return;
    body = { ...body, [ask.option]: c === 'ok' };
  }
  let r;
  try { r = await api(`/games/${g.id}/${kind}`, { method: 'POST', body }); }
  catch (e) { toast(e.message, true); return; }
  S.busy[g.id] = true;
  S.task = { id: r.task, game: g.id, kind, state: 'running' };
  renderHero(); renderOverview();
  let since = 0;
  const poll = async () => {
    let t;
    try { t = await api(`/tasks/${r.task}?since=${since}`); } catch (e) { setTimeout(poll, 800); return; }
    since = t.next;
    S.task.state = t.state;
    if (t.logs.length) {                                                    // e.g. download progress
      S.task.step = t.logs[t.logs.length - 1];
      if (S.task.game === S.id && $('#taskStep')) $('#taskStep').textContent = S.task.step;
    }
    if (t.state === 'running') { setTimeout(poll, 500); return; }          // nothing else to redraw while it runs
    S.busy[g.id] = false;
    if (t.state === 'done') toast(kind === 'install' ? 'Đã Việt hóa xong. Mở game để chọn Tiếng Việt.' : 'Đã gỡ Việt hóa.');
    else { toast(t.error || 'Tác vụ thất bại.', true); }
    await loadStatus(g.id);
    S.task = null; renderHero(); renderOverview();
  };
  poll();
}

// ------------------------------------------------------------------ update
function renderUpdate() {
  const u = S.update; if (!u) return;
  const banner = $('#updateBtn');
  banner.hidden = !u.available && !S.updating;
  banner.disabled = !!S.updating;
  $('#updateText').textContent = S.updating || `Có bản mới ${u.latest}`;
  $('#updateHint').textContent = S.updating ? '' : 'Bấm để cập nhật';
  $('#verText').textContent = u.current ? `Đang dùng bản ${u.current}` : '';
  $('#verNote').textContent = u.checking ? 'Đang kiểm tra…' : !u.enabled ? 'Bản này không tự cập nhật.'
    : u.available ? `Có bản mới ${u.latest}.` : u.error || 'Bạn đang dùng bản mới nhất.';
  const check = $('#checkBtn');
  check.hidden = !u.enabled;
  check.disabled = !!(u.checking || S.updating);
  check.textContent = u.available ? 'Cập nhật ngay' : 'Kiểm tra cập nhật';
}
async function checkUpdate(force = false) {
  if (force && S.update) { S.update.checking = true; renderUpdate(); }
  try { S.update = await api('/update' + (force ? '?force=1' : '')); }
  catch (e) { if (S.update) { S.update.checking = false; S.update.error = e.message; } }
  renderUpdate();
}
async function installUpdate() {
  const u = S.update; if (!u || !u.available || S.updating) return;
  if (!(await confirmDlg(`Cập nhật lên bản ${u.latest}?`, 'App tải bản mới, tự đóng rồi mở lại. Cài đặt và các game đã Việt hóa không bị thay đổi.', 'Cập nhật'))) return;
  let r;
  try { r = await api('/update', { method: 'POST', body: {} }); }
  catch (e) { toast(e.message, true); return; }
  S.updating = 'Đang tải bản mới…'; renderUpdate();
  let since = 0;
  const poll = async () => {
    let t;
    try { t = await api(`/tasks/${r.task}?since=${since}`); } catch (_) { setTimeout(poll, 800); return; }
    since = t.next;
    if (t.logs.length) S.updating = t.logs[t.logs.length - 1];
    if (t.state === 'error') { S.updating = ''; toast(t.error || 'Cập nhật thất bại.', true); renderUpdate(); return; }
    if (t.state === 'done') { S.restarting = true; S.updating = 'Đang khởi động lại…'; renderUpdate(); return; }
    renderUpdate(); setTimeout(poll, 400);
  };
  poll();
}
$('#updateBtn').addEventListener('click', installUpdate);
$('#checkBtn').addEventListener('click', () => {
  if (S.update && S.update.available) { $('#settingsDlg').close(); installUpdate(); }
  else checkUpdate(true);
});

// ------------------------------------------------------------------ events
document.addEventListener('click', async e => {
  const gi = e.target.closest('.game-item, .game-card');
  if (gi) return selectGame(gi.dataset.id);
  const b = e.target.closest('[data-act]'); if (!b) return;
  const g = cur();
  switch (b.dataset.act) {
    case 'library': return showLibrary();
    case 'install': return runTask('install');
    case 'restore': return runTask('restore');
    case 'warn-action': {                                    // e.g. install a tool the game needs, after asking
      const a = st(g.id).warn_action; if (!a) return;
      if (await confirmDlg(a.title, a.body, a.ok)) runTask('install', { [a.option]: true });
      return;
    }
    case 'folder': try { await api(`/games/${g.id}/open`, { method: 'POST', body: { what: 'folder' } }); } catch (x) { toast(x.message, true); } return;
    case 'copy':
      try { await navigator.clipboard.writeText(st(g.id).game_dir || g.game_dir); toast('Đã chép đường dẫn thư mục game.'); }
      catch (_) { toast('Không chép được. Hãy bấm “Mở thư mục”.', true); }
      return;
    case 'guide': {
      const { more } = g.how_to[+b.dataset.step];
      $('#guideTitle').textContent = more.label.replace(/^Xem /, '').replace(/^./, c => c.toUpperCase());
      $('#guideList').innerHTML = more.items.map(x => `<li>${esc(x)}</li>`).join('');
      $('#guideDlg').showModal();
      return;
    }
    case 'dir': {
      try {
        const r = await api('/pick', { method: 'POST', body: { kind: 'folder', start: g.game_dir } });
        if (!r.path) return;
        await api(`/games/${g.id}/dir`, { method: 'POST', body: { path: r.path } });
        g.game_dir = r.path; await loadStatus(g.id); toast('Đã đổi thư mục game.');
      } catch (x) { toast(x.message, true); }
      return;
    }
    case 'delete':
      if (await confirmDlg('Xóa khỏi danh sách?', `Xóa ${g.name} và bản dịch của nó khỏi công cụ. Game và các tệp đã cài không bị thay đổi — hãy gỡ Việt hóa trước nếu cần.`, 'Xóa', true)) {
        try { await api(`/games/${g.id}`, { method: 'DELETE' }); S.id = null; await loadGames(); toast('Đã xóa khỏi danh sách.'); }
        catch (x) { toast(x.message, true); }
      }
      return;
  }
});
$('#gameSearch').addEventListener('input', renderLibrary);
window.addEventListener('focus', () => { if (S.view === 'library') refreshAll(); });      // e.g. back from Steam

// ------------------------------------------------------------- sidebar width
const SIDE = { def: 300, min: 260, max: 480 };
const sideHandle = $('#sideResize');
const sideWidth = () => Math.round($('.sidebar').getBoundingClientRect().width);
function setSideWidth(w) {
  const max = Math.max(SIDE.min, Math.min(SIDE.max, window.innerWidth - 600));
  w = Math.round(Math.max(SIDE.min, Math.min(max, w)));
  document.documentElement.style.setProperty('--side-w', w + 'px');
  sideHandle.setAttribute('aria-valuenow', w);
  return w;
}
function saveSideWidth(w) {
  store.set('vh_side_w', w);
  api('/settings', { method: 'POST', body: { side_width: w } }).catch(() => {});
}
sideHandle.addEventListener('pointerdown', e => {
  if (e.button !== 0) return;
  e.preventDefault();
  const left = $('#app').getBoundingClientRect().left;
  let dragged = null;
  const move = ev => { dragged = setSideWidth(ev.clientX - left); };
  sideHandle.setPointerCapture(e.pointerId);
  $('#app').classList.add('resizing');
  sideHandle.addEventListener('pointermove', move);
  sideHandle.addEventListener('lostpointercapture', () => {
    sideHandle.removeEventListener('pointermove', move);
    $('#app').classList.remove('resizing');
    if (dragged) saveSideWidth(dragged);
  }, { once: true });
});
sideHandle.addEventListener('dblclick', () => saveSideWidth(setSideWidth(SIDE.def)));
sideHandle.addEventListener('keydown', e => {
  const to = { ArrowLeft: sideWidth() - 16, ArrowRight: sideWidth() + 16, Home: SIDE.min, End: SIDE.max }[e.key];
  if (to === undefined) return;
  e.preventDefault();
  saveSideWidth(setSideWidth(to));
});
sideHandle.setAttribute('aria-valuenow', sideWidth());

// ------------------------------------------------------------------ settings
function currentTheme() { const t = store.get('vh_theme'); return t === 'dark' || t === 'light' ? t : 'system'; }
// ---- native shell window: the title bar is part of the page, so it simply follows the theme
const shellApi = () => (window.pywebview && window.pywebview.api) || null;
function syncWindowFrame() {
  const a = shellApi(); if (!a || !a.set_chrome) return;
  const c = getComputedStyle(document.documentElement).getPropertyValue('--panel').trim();
  if (!/^#[0-9a-f]{3,6}$/i.test(c)) return;
  const v = c.length === 4 ? [...c.slice(1)].map(x => parseInt(x + x, 16)) : [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16));
  a.set_chrome(c, (0.299 * v[0] + 0.587 * v[1] + 0.114 * v[2]) < 128).catch(() => {});
}
function initShell() {
  if (!shellApi() || document.documentElement.classList.contains('shell')) return;
  document.documentElement.classList.add('shell');
  $('#titlebar').hidden = false;
  syncWindowFrame();
}
const MAX_ICON = { max: '<rect x="2.2" y="2.2" width="7.6" height="7.6" rx="1"/>', restore: '<path d="M4 2.2h5a1 1 0 0 1 1 1v5M2.2 4h5a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1h-5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z"/>' };
function showMaxState(m) {
  $('#tbMaxIcon').innerHTML = m ? MAX_ICON.restore : MAX_ICON.max;
  const b = document.querySelector('[data-win="max"]'); b.title = m ? 'Khôi phục' : 'Phóng to'; b.setAttribute('aria-label', b.title);
}
async function toggleMaximize() {
  const a = shellApi(); if (!a) return;
  showMaxState(await a.toggle_maximize());
}
let maxSync = 0;
window.addEventListener('resize', () => {                 // also catches Win+Up, snapping, drag-to-top
  const a = shellApi(); if (!a || !a.is_maximized) return;
  clearTimeout(maxSync);
  maxSync = setTimeout(() => a.is_maximized().then(showMaxState).catch(() => {}), 120);
});
$('#titlebar').addEventListener('click', e => {
  const b = e.target.closest('[data-win]'); const a = shellApi(); if (!b || !a) return;
  if (b.dataset.win === 'min') a.minimize(); else if (b.dataset.win === 'max') toggleMaximize(); else a.close();
});
$('#tbDrag').addEventListener('dblclick', toggleMaximize);
window.addEventListener('pywebviewready', initShell);
matchMedia('(prefers-color-scheme: light)').addEventListener('change', () => requestAnimationFrame(syncWindowFrame));
initShell();

// The server remembers the theme (used for the next launch)
const rememberTheme = t => api('/settings', { method: 'POST', body: { theme: t } }).catch(() => {});
function applyTheme(t) {
  const root = document.documentElement;
  if (t === 'dark' || t === 'light') root.dataset.theme = t; else delete root.dataset.theme;
  store.set('vh_theme', t);
  $$('[data-theme-opt]').forEach(b => b.setAttribute('aria-checked', String(b.dataset.themeOpt === t)));
  rememberTheme(t);
  requestAnimationFrame(syncWindowFrame);
}
$('#settingsBtn').addEventListener('click', () => { applyTheme(currentTheme()); $('#settingsDlg').showModal(); });
$$('[data-theme-opt]').forEach(b => b.addEventListener('click', () => applyTheme(b.dataset.themeOpt)));

// ---------------------------------------------------------------- lifecycle
let pingFails = 0;
setInterval(async () => {
  try { await api('/ping'); pingFails = 0; }
  catch (_) { if (++pingFails === 3 && !S.restarting) toast('Mất kết nối với công cụ. Hãy mở lại app VietHoaGame.', true); }
}, 5000);
setInterval(() => { if (!S.updating) checkUpdate(); }, 3600e3);
setInterval(() => { if (S.view === 'game' && S.id && !S.busy[S.id] && !document.hidden) loadStatus(S.id); }, 7000);

rememberTheme(currentTheme());
loadGames().catch(e => { toast('Không tải được danh sách game: ' + e.message, true); });
checkUpdate();
})();
