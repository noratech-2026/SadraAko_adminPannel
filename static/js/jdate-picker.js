// Jalali (Persian) date picker for every <input type="date"> and <input type="datetime-local">.
// Progressive enhancement: the original input becomes hidden and keeps its name and ISO Gregorian value, so
// servers and forms are unchanged. A visible text field (taking over the original id, so <label for> works)
// shows the Jalali date, accepts typing (۱۴۰۵/۰۷/۲۶, 1405/7/26 or ISO 2026-10-18) and opens a month calendar.
// datetime-local gets the calendar plus a native time field. The same file lives in the core and admin repos.

const MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند'];
const WEEK = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج']; // Saturday first
const fa = (v) => String(v).replace(/\d/g, (d) => '۰۱۲۳۴۵۶۷۸۹'[d]);
const latin = (v) => String(v).replace(/[۰-۹]/g, (d) => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d)).replace(/[٠-٩]/g, (d) => '٠١٢٣٤٥٦٧٨٩'.indexOf(d));
const pad = (n) => String(n).padStart(2, '0');

// Same arithmetic as apps/common/dates.py gregorian_to_jalali (core) and its inverse.
export function g2j(gy, gm, gd) {
  const gdm = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334];
  const gy2 = gm > 2 ? gy + 1 : gy;
  let days = 355666 + 365 * gy + Math.floor((gy2 + 3) / 4) - Math.floor((gy2 + 99) / 100) + Math.floor((gy2 + 399) / 400) + gd + gdm[gm - 1];
  let jy = -1595 + 33 * Math.floor(days / 12053);
  days %= 12053;
  jy += 4 * Math.floor(days / 1461);
  days %= 1461;
  if (days > 365) { jy += Math.floor((days - 1) / 365); days = (days - 1) % 365; }
  return days < 186 ? [jy, 1 + Math.floor(days / 31), 1 + (days % 31)] : [jy, 7 + Math.floor((days - 186) / 30), 1 + ((days - 186) % 30)];
}

export function j2g(jy, jm, jd) {
  jy += 1595;
  let days = -355668 + 365 * jy + Math.floor(jy / 33) * 8 + Math.floor(((jy % 33) + 3) / 4) + jd + (jm < 7 ? (jm - 1) * 31 : (jm - 7) * 30 + 186);
  let gy = 400 * Math.floor(days / 146097);
  days %= 146097;
  if (days > 36524) { days -= 1; gy += 100 * Math.floor(days / 36524); days %= 36524; if (days >= 365) days += 1; }
  gy += 4 * Math.floor(days / 1461);
  days %= 1461;
  if (days > 365) { gy += Math.floor((days - 1) / 365); days = (days - 1) % 365; }
  let gd = days + 1;
  const leap = (gy % 4 === 0 && gy % 100 !== 0) || gy % 400 === 0;
  const ml = [31, leap ? 29 : 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
  let gm = 0;
  while (gm < 12 && gd > ml[gm]) { gd -= ml[gm]; gm += 1; }
  return [gy, gm + 1, gd];
}

export function monthLength(jy, jm) {
  if (jm <= 6) return 31;
  if (jm <= 11) return 30;
  const [gy, gm, gd] = j2g(jy, 12, 30);
  return g2j(gy, gm, gd)[1] === 12 ? 30 : 29;
}

const isoOf = (jy, jm, jd) => { const [y, m, d] = j2g(jy, jm, jd); return `${y}-${pad(m)}-${pad(d)}`; };
const jOf = (iso) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || ''); return m ? g2j(+m[1], +m[2], +m[3]) : null; };
const label = (j) => (j ? fa(`${j[0]}/${pad(j[1])}/${pad(j[2])}`) : '');
const todayIso = () => { const t = new Date(); return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`; };

// Typed text → ISO date, or null. Years above 1700 are read as Gregorian.
export function parseTyped(text) {
  const m = /^\s*(\d{4})\s*[/\-.]\s*(\d{1,2})\s*[/\-.]\s*(\d{1,2})\s*$/.exec(latin(text));
  if (!m) return null;
  const [y, mo, d] = [+m[1], +m[2], +m[3]];
  if (y > 1700) {
    const dt = new Date(Date.UTC(y, mo - 1, d));
    return dt.getUTCMonth() === mo - 1 && dt.getUTCDate() === d ? `${y}-${pad(mo)}-${pad(d)}` : null;
  }
  if (mo < 1 || mo > 12 || d < 1 || d > monthLength(y, mo)) return null;
  return isoOf(y, mo, d);
}

let openPicker = null;

function enhance(input) {
  if (input.dataset.jdate || input.hasAttribute('data-native-date')) return;
  const withTime = input.type === 'datetime-local';
  const [isoDate, time] = (input.value || '').split('T');
  const wrap = document.createElement('div');
  wrap.className = 'jdp';
  const field = document.createElement('input');
  field.type = 'text';
  field.className = `${input.className.replace('input-ltr', '')} jdp__field`.trim();
  field.inputMode = 'numeric';
  field.autocomplete = 'off';
  field.placeholder = input.dataset.placeholder || '۱۴۰۵/۰۱/۰۱';
  field.dir = 'ltr';
  field.setAttribute('data-no-autosubmit', '');
  field.required = input.required;
  if (input.id) { field.id = input.id; input.id = `${input.id}-iso`; }
  const ariaDesc = input.getAttribute('aria-describedby');
  if (ariaDesc) field.setAttribute('aria-describedby', ariaDesc);
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'jdp__btn';
  btn.setAttribute('aria-label', 'باز کردن تقویم');
  btn.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><rect x="3.5" y="5" width="17" height="15" rx="2.5"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>';
  let timeField = null;
  input.dataset.jdate = '1';
  input.required = false;
  input.type = 'hidden';
  input.parentNode.insertBefore(wrap, input);
  const row = document.createElement('div');
  row.className = 'jdp__row';
  const box = document.createElement('div');
  box.className = 'jdp__box';
  box.append(field, btn);
  row.append(box);
  if (withTime) {
    timeField = document.createElement('input');
    timeField.type = 'time';
    timeField.className = 'input input-ltr jdp__time';
    timeField.value = time ? time.slice(0, 5) : '';
    timeField.setAttribute('aria-label', 'ساعت');
    timeField.setAttribute('data-no-autosubmit', '');
    row.append(timeField);
  }
  wrap.append(row, input);
  let iso = isoDate || '';
  field.value = label(jOf(iso));

  const min = (input.getAttribute('min') || '').slice(0, 10);
  const max = (input.getAttribute('max') || '').slice(0, 10);
  const commit = (next, { silent = false } = {}) => {
    iso = next;
    const value = iso ? (withTime ? `${iso}T${timeField.value || '09:00'}` : iso) : '';
    if (withTime && iso && !timeField.value) timeField.value = '09:00';
    if (input.value === value) return;
    input.value = value;
    if (!silent) input.dispatchEvent(new Event('change', { bubbles: true }));
  };
  const check = () => {
    const raw = field.value.trim();
    const parsed = raw ? parseTyped(raw) : '';
    const bad = parsed === null || (parsed && ((min && parsed < min) || (max && parsed > max)));
    field.setCustomValidity(bad ? (parsed === null ? 'تاریخ را به شکل ۱۴۰۵/۰۷/۲۶ بنویسید.' : 'این تاریخ خارج از بازه‌ی مجاز است.') : '');
    return bad ? undefined : parsed;
  };
  field.addEventListener('input', () => { const p = check(); if (p !== undefined) commit(p, { silent: true }); });
  field.addEventListener('change', () => {
    const p = check();
    if (p === undefined) { field.reportValidity(); return; }
    commit(p, { silent: true }); // typing already stored it silently: announce the change once, here
    if (p) field.value = label(jOf(p));
    input.dispatchEvent(new Event('change', { bubbles: true }));
  });
  timeField?.addEventListener('change', () => commit(iso));

  // ── calendar popover ──
  let pop = null;
  let view = null; // [jy, jm]
  const close = (focus) => { pop?.remove(); pop = null; openPicker = null; btn.setAttribute('aria-expanded', 'false'); if (focus) field.focus(); };
  const render = () => {
    const [jy, jm] = view;
    const first = j2g(jy, jm, 1);
    const offset = (new Date(first[0], first[1] - 1, first[2]).getDay() + 1) % 7; // Saturday = 0
    const days = monthLength(jy, jm);
    const today = todayIso();
    let cells = '';
    for (let i = 0; i < offset; i += 1) cells += '<span></span>';
    for (let d = 1; d <= days; d += 1) {
      const dIso = isoOf(jy, jm, d);
      const off = (min && dIso < min) || (max && dIso > max);
      const cls = ['jdp__day', dIso === iso && 'is-selected', dIso === today && 'is-today', (offset + d) % 7 === 0 && 'is-friday'].filter(Boolean).join(' ');
      cells += `<button type="button" class="${cls}" data-iso="${dIso}"${off ? ' disabled' : ''} aria-label="${fa(d)} ${MONTHS[jm - 1]} ${fa(jy)}"${dIso === iso ? ' aria-pressed="true"' : ''}>${fa(d)}</button>`;
    }
    const years = [];
    for (let y = jy - 6; y <= jy + 6; y += 1) years.push(`<option value="${y}"${y === jy ? ' selected' : ''}>${fa(y)}</option>`);
    pop.innerHTML = `
      <div class="jdp__head">
        <button type="button" class="jdp__nav" data-step="-1" aria-label="ماه قبل">›</button>
        <div class="jdp__title"><select class="jdp__select" data-part="month" aria-label="ماه">${MONTHS.map((n, i) => `<option value="${i + 1}"${i + 1 === jm ? ' selected' : ''}>${n}</option>`).join('')}</select><select class="jdp__select" data-part="year" aria-label="سال">${years.join('')}</select></div>
        <button type="button" class="jdp__nav" data-step="1" aria-label="ماه بعد">‹</button>
      </div>
      <div class="jdp__week">${WEEK.map((w) => `<span>${w}</span>`).join('')}</div>
      <div class="jdp__grid">${cells}</div>
      <div class="jdp__foot"><button type="button" class="jdp__link" data-pick="${today}"${(min && today < min) || (max && today > max) ? ' disabled' : ''}>امروز</button>${field.required ? '' : '<button type="button" class="jdp__link" data-pick="">پاک کردن</button>'}</div>`;
  };
  const open = () => {
    if (pop) return;
    openPicker?.close();
    const j = jOf(iso) || jOf(todayIso());
    view = [j[0], j[1]];
    pop = document.createElement('div');
    pop.className = 'jdp__pop';
    pop.setAttribute('role', 'dialog');
    pop.setAttribute('aria-label', 'انتخاب تاریخ');
    wrap.append(pop);
    render();
    const r = pop.getBoundingClientRect(); // keep the calendar on screen (a field near either edge)
    const vw = document.documentElement.clientWidth;
    const shift = r.left < 8 ? 8 - r.left : r.right > vw - 8 ? vw - 8 - r.right : 0;
    if (shift) pop.style.transform = `translateX(${shift}px)`;
    btn.setAttribute('aria-expanded', 'true');
    openPicker = { close, wrap };
    (pop.querySelector('.is-selected') || pop.querySelector('.is-today') || pop.querySelector('.jdp__day:not([disabled])'))?.focus();
  };
  btn.addEventListener('click', () => (pop ? close(true) : open()));
  field.addEventListener('keydown', (e) => { if (e.key === 'ArrowDown' && e.altKey) { e.preventDefault(); open(); } });
  wrap.addEventListener('click', (e) => {
    if (!pop || !pop.contains(e.target)) return;
    const step = e.target.closest('[data-step]');
    if (step) {
      let [y, m] = view;
      m += Number(step.dataset.step);
      if (m < 1) { m = 12; y -= 1; } else if (m > 12) { m = 1; y += 1; }
      view = [y, m];
      render();
      pop.querySelector(`[data-step="${step.dataset.step}"]`).focus();
      return;
    }
    const pick = e.target.closest('[data-iso], [data-pick]');
    if (pick && !pick.disabled) {
      const value = pick.dataset.iso ?? pick.dataset.pick;
      field.value = label(jOf(value));
      field.setCustomValidity('');
      commit(value);
      close(true);
    }
  });
  wrap.addEventListener('change', (e) => {
    if (!pop || !e.target.matches('.jdp__select')) return;
    e.stopPropagation(); // never autosubmit the surrounding form
    const y = Number(pop.querySelector('[data-part=year]').value);
    const m = Number(pop.querySelector('[data-part=month]').value);
    view = [y, m];
    render();
    pop.querySelector(`[data-part=${e.target.dataset.part}]`).focus();
  }, true);
  wrap.addEventListener('keydown', (e) => {
    if (!pop) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(true); return; }
    const day = e.target.closest('.jdp__day');
    const moves = { ArrowLeft: 1, ArrowRight: -1, ArrowDown: 7, ArrowUp: -7 }; // RTL: left = next day
    if (!day || !(e.key in moves)) return;
    e.preventDefault();
    const [y, m, d] = jOf(day.dataset.iso);
    let nd = d + moves[e.key];
    let [vy, vm] = [y, m];
    if (nd < 1) { vm -= 1; if (vm < 1) { vm = 12; vy -= 1; } nd += monthLength(vy, vm); } else if (nd > monthLength(y, m)) { nd -= monthLength(y, m); vm += 1; if (vm > 12) { vm = 1; vy += 1; } }
    view = [vy, vm];
    render();
    pop.querySelector(`[data-iso="${isoOf(vy, vm, nd)}"]`)?.focus();
  });
}

document.addEventListener('pointerdown', (e) => { if (openPicker && !openPicker.wrap.contains(e.target)) openPicker.close(false); });

export function enhanceDates(root = document) {
  root.querySelectorAll('input[type=date], input[type=datetime-local]').forEach(enhance);
}
