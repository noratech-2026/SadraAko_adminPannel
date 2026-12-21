// Back office behaviour on top of server-rendered pages (hx-boost swaps <body>; listeners are delegated
// to document so they survive swaps). Ported from the prototype's app-shell.js and feedback.js.

import { enhanceDates } from './jdate-picker.js';
import { journalEditor } from './journal-editor.js';

const shell = () => document.getElementById('app-shell');
const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]):not([type=hidden]), select:not([disabled]), textarea:not([disabled])';

// ── sidebar (mobile off-canvas) ─────────────────────────────────────────────────────────────────────
document.addEventListener('click', (e) => {
  if (e.target.closest('[data-menu-open]')) shell()?.classList.add('is-menu-open');
  if (e.target.closest('[data-menu-close]') || e.target.id === 'app-scrim') shell()?.classList.remove('is-menu-open');
});

// ── overlays: modal / drawer (server markup) ────────────────────────────────────────────────────────
let opener = null;
function openOverlay(overlay) {
  opener = document.activeElement;
  overlay.hidden = false;
  document.body.style.overflow = 'hidden';
  requestAnimationFrame(() => overlay.classList.add('is-open'));
  setTimeout(() => overlay.querySelector('[autofocus]')?.focus() || overlay.querySelector(FOCUSABLE)?.focus(), 60);
}
function closeOverlay(overlay) {
  overlay.classList.remove('is-open');
  setTimeout(() => {
    if (overlay.dataset.ephemeral) overlay.remove(); else overlay.hidden = true;
    if (!document.querySelector('.overlay.is-open')) document.body.style.overflow = '';
    opener?.focus?.();
  }, 220);
}
document.addEventListener('click', (e) => {
  const overlay = e.target.closest('.overlay');
  if (overlay && (e.target === overlay || e.target.closest('[data-close]'))) closeOverlay(overlay);
  const opens = e.target.closest('[data-open-drawer]');
  if (opens) {
    const tpl = document.getElementById(opens.dataset.openDrawer);
    if (tpl) {
      const el = tpl.content.firstElementChild.cloneNode(true);
      el.dataset.ephemeral = '1';
      prefill(el, opens.dataset.prefill);
      document.body.appendChild(el);
      el.querySelectorAll('[data-stock-form]').forEach(stockPreview);
      openOverlay(el);
    }
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const open = [...document.querySelectorAll('.overlay.is-open')].pop();
    if (open) closeOverlay(open); else shell()?.classList.remove('is-menu-open');
  }
  if (e.key === 'Enter' && e.target.matches('[data-open-drawer]')) e.target.click();
});
// Server-sent overlays (e.g. the grant-change preview) open as soon as HTMX inserts them.
document.addEventListener('htmx:load', (e) => { if (e.target.matches?.('.overlay[data-autoopen]')) { e.target.dataset.ephemeral = '1'; openOverlay(e.target); } });

// ── confirmAccess(): forms with data-confirm ask first ─────────────────────────────────────────────
document.addEventListener('submit', (e) => {
  const form = e.target;
  if (!form.matches('form[data-confirm]') || form.dataset.confirmed) return;
  e.preventDefault();
  e.stopImmediatePropagation(); // before HTMX's boosted submit handler
  const overlay = document.getElementById('confirm-overlay');
  const d = form.dataset;
  overlay.querySelector('#confirm-title').textContent = d.confirmTitle || 'تأیید';
  const intro = overlay.querySelector('[data-confirm-intro]');
  intro.textContent = d.confirmIntro || '';
  intro.hidden = !d.confirmIntro;
  const facts = overlay.querySelector('[data-confirm-facts]');
  facts.replaceChildren(...(form.querySelector('template[data-confirm-rows]')?.content.cloneNode(true).childNodes || []));
  overlay.querySelector('[data-confirm-high]').hidden = d.confirmRisk !== 'high';
  const ok = overlay.querySelector('[data-ok]');
  ok.textContent = d.confirmOk || 'تأیید و اعمال';
  ok.className = `btn ${'confirmDanger' in d ? 'btn-danger' : 'btn-primary'}`;
  ok.onclick = () => { form.dataset.confirmed = '1'; closeOverlay(overlay); form.requestSubmit(); delete form.dataset.confirmed; };
  openOverlay(overlay);
}, true);

// ── toasts (Django messages) ────────────────────────────────────────────────────────────────────────
function bindToasts(root = document) {
  root.querySelectorAll('[data-toast]:not([data-bound])').forEach((t) => {
    t.dataset.bound = '1';
    const close = () => { t.classList.add('is-leaving'); setTimeout(() => t.remove(), 220); };
    t.querySelector('.toast__close')?.addEventListener('click', close);
    setTimeout(close, t.classList.contains('toast--error') ? 9000 : 5200);
  });
}
document.addEventListener('DOMContentLoaded', () => bindToasts());
document.addEventListener('htmx:afterSettle', () => bindToasts());

// ── filter bars: submit on change ───────────────────────────────────────────────────────────────────
document.addEventListener('change', (e) => {
  const form = e.target.closest('form[data-autosubmit]');
  if (form && !e.target.matches('[data-no-autosubmit]')) form.requestSubmit();
});

// ── grant editor (role page): checkbox ⇄ scope select, domain all/none, unsaved-changes bar ───────────
function grantState(form) {
  const state = {};
  form.querySelectorAll('[data-perm]').forEach((cb) => { if (cb.checked) state[cb.value] = form.querySelector(`[data-scope="${cb.value}"]`)?.value || 'all'; });
  return JSON.stringify(state);
}
function refreshGrantForm(form) {
  form.querySelectorAll('[data-perm]').forEach((cb) => {
    const chip = cb.closest('.perm-chip');
    chip?.classList.toggle('is-on', cb.checked);
    const scope = form.querySelector(`[data-scope="${cb.value}"]`);
    if (scope) scope.hidden = !cb.checked;
  });
  form.querySelectorAll('.perm-group').forEach((g) => {
    const boxes = g.querySelectorAll('[data-perm]');
    const on = [...boxes].filter((b) => b.checked).length;
    const count = g.querySelector('.perm-group__count');
    if (count) { count.textContent = `${on.toLocaleString('fa-IR')} / ${boxes.length.toLocaleString('fa-IR')}`; count.classList.toggle('is-on', on > 0); }
  });
  const dirty = grantState(form) !== form.dataset.initial;
  const bar = form.querySelector('.save-bar');
  if (bar) bar.hidden = !dirty;
}
function initGrantForms(root = document) {
  root.querySelectorAll('form[data-grant-editor]:not([data-initial])').forEach((form) => { form.dataset.initial = grantState(form); refreshGrantForm(form); });
}
document.addEventListener('DOMContentLoaded', () => initGrantForms());
document.addEventListener('htmx:afterSettle', () => initGrantForms());
document.addEventListener('change', (e) => { const f = e.target.closest('form[data-grant-editor]'); if (f) refreshGrantForm(f); });
document.addEventListener('click', (e) => {
  const bulk = e.target.closest('[data-domain-all], [data-domain-none]');
  if (bulk) {
    e.preventDefault();
    const group = bulk.closest('.perm-group');
    group.querySelectorAll('[data-perm]:not(:disabled)').forEach((cb) => { cb.checked = 'domainAll' in bulk.dataset; });
    refreshGrantForm(bulk.closest('form'));
  }
  if (e.target.closest('[data-discard]')) {
    e.preventDefault();
    const form = e.target.closest('form');
    form.reset();
    refreshGrantForm(form);
  }
});

// ── dev login helper: test-account cards fill the login form and submit ─────────────────────────────
document.addEventListener('click', (e) => {
  const card = e.target.closest('[data-fill-phone]');
  if (!card) return;
  const form = document.querySelector('form[action^="/login"]');
  form.querySelector('#phone').value = card.dataset.fillPhone;
  const pw = form.querySelector('#password');
  if (pw) pw.value = card.dataset.fillPassword || '';
  form.requestSubmit();
});

// ── money inputs: group thousands with Persian digits as you type (prototype core/dom.js formatMoneyInput) ─
const toLatin = (s) => String(s).replace(/[۰-۹]/g, (d) => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d));
const groupFa = (n) => new Intl.NumberFormat('fa-IR').format(n).replace(/٬/g, ',');
function formatMoney(el) {
  const digits = toLatin(el.value).replace(/\D/g, '');
  el.value = digits ? groupFa(Number(digits)) : '';
}
function initMoney(root = document) { root.querySelectorAll('input[data-money]').forEach(formatMoney); }
document.addEventListener('input', (e) => { if (e.target.matches?.('input[data-money]')) formatMoney(e.target); });
document.addEventListener('DOMContentLoaded', () => initMoney());
document.addEventListener('htmx:afterSettle', () => initMoney());

// ── slug suggestion: "Soprano Titanium" → "soprano-titanium" until the slug field is edited by hand ─────
document.addEventListener('input', (e) => {
  const slug = document.querySelector(`[data-slug-from="#${e.target.id}"]`);
  if (!slug || slug.dataset.touched) return;
  slug.value = e.target.value.toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
});
document.addEventListener('input', (e) => { if (e.target.matches('[data-slug-from]')) e.target.dataset.touched = '1'; });

// ── land on #section after a full page load (e.g. after saving one section of a long editor page) ───────
window.addEventListener('load', () => {
  const target = location.hash && document.getElementById(decodeURIComponent(location.hash.slice(1)));
  if (target) target.scrollIntoView({ block: 'start' });
});

// ── variant editor: show condition/availability-specific fields + live preview of the device-page block ──
const VP_COND = { new: ['badge-ink', 'نو'], refurbished: ['badge-primary', 'بازسازی‌شده'], used: ['badge-outline', 'کارکرده'] };
const VP_AVAIL = { in_showroom: ['badge-success', 'موجود در شوروم'], importing: ['badge-warning', 'در حال واردات'], custom_order: ['badge-primary', 'سفارشی'] };
const vpEsc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
const vpNum = (s) => new Intl.NumberFormat('fa-IR', { useGrouping: false }).format(Number(toLatin(s)));
const vpBadge = ([cls, label]) => `<span class="badge ${cls}">${label}</span>`;
function vpToman(n) {
  for (const [size, unit] of [[1e12, 'هزار میلیارد'], [1e9, 'میلیارد'], [1e6, 'میلیون']]) {
    if (n >= size) return `${new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 2 }).format(n / size)} ${unit}`;
  }
  return groupFa(n);
}
function refreshVariantEditor(box) {
  const form = box.closest('form');
  const val = (name) => form.elements[name]?.value?.trim() ?? '';
  box.querySelectorAll('[data-when]').forEach((el) => {
    const show = el.dataset.values.split(' ').includes(val(el.dataset.when));
    el.hidden = !show;
    el.querySelectorAll('input, select').forEach((input) => { input.disabled = !show; }); // hidden values are not sent
  });
  const p = (key) => box.querySelector(`[data-p="${key}"]`);
  p('condition').innerHTML = vpBadge(VP_COND[val('condition')] || ['', '']);
  p('title').textContent = val('title') || 'عنوان واریانت';
  if (form.elements.sku) p('sku').textContent = val('sku') || 'SKU';
  const avail = VP_AVAIL[val('availability')] || ['', ''];
  const eta = val('availability') === 'importing' && val('import_eta') ? ` · ${new Date(val('import_eta')).toLocaleDateString('fa-IR')}` : '';
  p('availability').innerHTML = `<span class="badge badge-dot ${avail[0]}">${avail[1]}${eta}</span>`;
  const price = p('price');
  const lo = form.elements.price_min ? Number(toLatin(val('price_min')).replace(/\D/g, '')) : Number(price.dataset.priceMin);
  const hi = form.elements.price_max ? Number(toLatin(val('price_max')).replace(/\D/g, '')) : Number(price.dataset.priceMax);
  price.textContent = lo && hi ? (lo === hi ? `${vpToman(lo)} تومان` : `${vpToman(lo)} تا ${vpToman(hi)} تومان`) : 'استعلام قیمت';
  const badges = [];
  if (form.elements.installment_eligible?.checked) badges.push(vpBadge(['badge-primary', 'امکان خرید اقساطی']));
  if (form.elements.is_rentable?.checked) badges.push(vpBadge(['', 'قابل اجاره']));
  p('badges').innerHTML = badges.join('');
  const used = val('condition') !== 'new';
  const facts = [
    ['سال ساخت', val('manufacture_year') ? vpNum(val('manufacture_year')) : '—'],
    ['هندپیس', val('handpieces') ? vpNum(val('handpieces')) : '—'],
    ['گارانتی', `${vpNum(val('warranty_months') || 0)} ماه`],
  ];
  if (used && val('shot_count')) facts.push(['شمارنده‌ی شات', groupFa(Number(toLatin(val('shot_count'))))]);
  if (used && val('health_score') !== '') facts.push(['سلامت دستگاه', `${vpNum(val('health_score'))}٪`]);
  p('facts').innerHTML = facts.map(([k, v]) => `<div><span>${k}</span><b>${v}</b></div>`).join('');
  const specs = [...box.querySelectorAll('[data-spec-label]')].filter((i) => i.value.trim());
  p('specs').innerHTML = specs.length
    ? specs.map((i) => `<dt>${vpEsc(i.dataset.specLabel)}</dt><dd><bdi>${vpEsc(i.value.trim())}</bdi></dd>`).join('')
    : '<dt>مشخصات فنی</dt><dd>هنوز واردنشده</dd>';
  p('warranty').textContent = `گارانتی: ${val('warranty_text') || `${vpNum(val('warranty_months') || 0)} ماه گارانتی صدرا آکو`}`;
  p('inactive').hidden = !!form.elements.is_active?.checked;
}
function initVariantEditors(root = document) { root.querySelectorAll('[data-variant-editor]').forEach(refreshVariantEditor); }
['input', 'change'].forEach((type) => document.addEventListener(type, (e) => {
  const box = e.target.closest?.('form')?.querySelector('[data-variant-editor]');
  if (box) refreshVariantEditor(box);
}));
document.addEventListener('DOMContentLoaded', () => initVariantEditors());
document.addEventListener('htmx:afterSettle', () => initVariantEditors());

// ── SKU generator: BRAND-MODEL-CONDITION-YY-nH (catalog convention, e.g. ALM-STI-N-24-3H), unique per model ─
function skuCode(text, size) {
  const words = text.replace(/([a-z])([A-Z])/g, '$1 $2').toUpperCase().normalize('NFKD').replace(/[^A-Z0-9 ]+/g, ' ').trim().split(/\s+/).filter(Boolean);
  if (!words.length) return 'X'.repeat(size);
  if (words.length === 1) return words[0].replace(/[AEIOU]/g, (c, i) => (i ? '' : c)).padEnd(size, 'X').slice(0, size);
  let code = words.map((w) => w[0]).join('');
  const last = words[words.length - 1];
  for (let i = 1; code.length < size && i < last.length; i += 1) code += last[i];
  return code.padEnd(size, 'X').slice(0, size);
}
document.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-sku-generate]');
  if (!btn || 'part' in btn.dataset) return;
  const form = btn.closest('form');
  const val = (name) => toLatin(form.elements[name]?.value ?? '').trim();
  const parts = [skuCode(btn.dataset.brand.split(/\s+/)[0], 3), skuCode(btn.dataset.model, 3),
    { new: 'N', refurbished: 'R', used: 'U' }[val('condition')] || 'N'];
  if (val('manufacture_year')) parts.push(val('manufacture_year').slice(-2));
  if (val('handpieces')) parts.push(`${val('handpieces')}H`);
  const base = parts.join('-');
  const taken = new Set(btn.dataset.taken.split(/\s+/).filter(Boolean));
  let sku = base;
  for (let n = 2; taken.has(sku); n += 1) sku = `${base}-${n}`;
  form.elements.sku.value = sku;
  form.elements.sku.dispatchEvent(new Event('input', { bubbles: true }));
});

// ── conditional fields in any form: <div data-when="field" data-values="a b"> shows only for those values ──
function refreshWhen(form) {
  form.querySelectorAll('[data-when]').forEach((el) => {
    const show = el.dataset.values.split(' ').includes(form.elements[el.dataset.when]?.value ?? '');
    el.hidden = !show;
    el.querySelectorAll('select, input, textarea').forEach((i) => { i.disabled = !show; }); // hidden = not sent
  });
}
// device register form: only the chosen model's variants in «واریانت فروخته‌شده»
function refreshVariantChoices(form) {
  const variant = form.elements.sold_variant_id;
  if (!variant) return;
  const model = form.elements.model_id?.value;
  [...variant.options].forEach((o) => { if (o.value) o.hidden = o.dataset.model !== model; });
  if (variant.selectedOptions[0]?.hidden) variant.value = '';
}
['change', 'input'].forEach((type) => document.addEventListener(type, (e) => {
  const form = e.target.closest?.('form');
  if (!form?.querySelector('[data-when]')) return;
  refreshWhen(form);
  refreshVariantChoices(form);
}));
const initWhen = () => document.querySelectorAll('form').forEach((form) => {
  if (form.querySelector('[data-when]')) { refreshWhen(form); refreshVariantChoices(form); }
});
document.addEventListener('DOMContentLoaded', initWhen);
document.addEventListener('htmx:afterSettle', initWhen);

// ── Jalali dates: every date / datetime-local input, on load and after HTMX swaps ──────────────────────
enhanceDates();
document.addEventListener('htmx:load', (e) => enhanceDates(e.target));

// ── inventory drawers: prefill from the opener, «موجودی بعد از ثبت» preview ──────────────────────────────
function prefill(root, json) {
  if (!json) return;
  Object.entries(JSON.parse(json)).forEach(([name, value]) => {
    const field = root.querySelector(`[name="${name}"]`);
    if (field) field.value = String(value);
    if (name === 'action') root.querySelectorAll(`input[name="action"][value="${value}"]`).forEach((r) => { r.checked = true; });
  });
}
const faNum = (n) => new Intl.NumberFormat('fa-IR').format(n);
const digitsOnly = (v) => toLatin(v || '').replace(/[^0-9]/g, '');
function stockPreview(form) {
  const data = JSON.parse(document.getElementById('stock-data')?.textContent || '{}');
  const box = form.querySelector('[data-preview]');
  if (!box) return;
  const part = form.querySelector('[data-part]')?.value;
  const wh = form.querySelector('[data-wh]')?.value;
  const qtyRaw = digitsOnly(form.querySelector('[data-qty]')?.value);
  const now = data[part]?.[wh] ?? 0;
  let sign = Number(form.dataset.sign || 1);
  const checked = form.querySelector('input[name="action"]:checked');
  if (checked?.dataset.signValue) sign = Number(checked.dataset.signValue);
  const qty = Number(qtyRaw || 0);
  const after = 'count' in form.dataset ? (qtyRaw === '' ? now : qty) : now + sign * qty;
  box.hidden = !(part && wh);
  box.querySelector('[data-now]').textContent = faNum(now);
  const out = box.querySelector('[data-after]');
  out.textContent = faNum(after);
  box.classList.toggle('is-negative', after < 0);
  const toWh = form.querySelector('[data-wh-to]')?.value;
  const toWrap = box.querySelector('[data-to-wrap]');
  if (toWrap) {
    toWrap.hidden = !toWh;
    if (toWh) box.querySelector('[data-after-to]').textContent = faNum((data[part]?.[toWh] ?? 0) + qty);
  }
}
document.addEventListener('input', (e) => { const f = e.target.closest('[data-stock-form]'); if (f) stockPreview(f); });
document.addEventListener('change', (e) => { const f = e.target.closest('[data-stock-form]'); if (f) stockPreview(f); });

// Part SKU: PT-<category>-<English name>, unique (e.g. PT-SAF-EYE-PICO). From the category slug and name_en.
document.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-sku-generate][data-part]');
  if (!btn) return;
  const form = btn.closest('form');
  const category = form.elements.category_id?.selectedOptions[0]?.dataset.slug || 'GEN';
  const name = form.elements.name_en?.value || '';
  const words = name.toUpperCase().normalize('NFKD').replace(/[^A-Z0-9 ]+/g, ' ').trim().split(/\s+/).filter(Boolean);
  const parts = ['PT', skuCode(category.replace(/-/g, ' '), 3), ...words.slice(0, 2).map((w) => w.slice(0, 4))];
  if (parts.length === 2) parts.push(String(Date.now()).slice(-4));
  const base = parts.join('-');
  const taken = new Set((btn.dataset.taken || '').split(/\s+/).filter(Boolean));
  let sku = base;
  for (let n = 2; taken.has(sku); n += 1) sku = `${base}-${n}`;
  form.elements.sku.value = sku;
});

// ── <input data-filter="#list .row">: hide rows whose text does not contain the typed words ────────────
document.addEventListener('input', (e) => {
  const sel = e.target.dataset?.filter;
  if (!sel) return;
  const words = e.target.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
  document.querySelectorAll(sel).forEach((row) => {
    const text = (row.closest('[class$="__brand"]')?.querySelector('b')?.textContent + ' ' + row.textContent).toLowerCase();
    row.hidden = !words.every((w) => text.includes(w));
  });
});

// ── repeatable rows (part specs): data-add-row="<template id>" appends, data-remove-row removes ──────────
document.addEventListener('click', (e) => {
  const add = e.target.closest('[data-add-row]');
  if (add) {
    const tpl = document.getElementById(add.dataset.addRow);
    const list = add.closest('form').querySelector('[data-spec-rows]');
    const row = tpl.content.firstElementChild.cloneNode(true);
    list.append(row);
    row.querySelector('input')?.focus();
  }
  const remove = e.target.closest('[data-remove-row]');
  if (remove) remove.closest('.spec-row')?.remove();
});

// ── repairs (core proposal 008) ─────────────────────────────────────────────────────────────────────
// Staff intake: questions follow the problem, the address follows «بازدید در محل», repair-only fields
// follow the service type. Quote builder: part rows hide the title, the list price fills the placeholder,
// and a running total previews what the server will compute (the server's numbers are what count).
function syncRepairForm(root = document) {
  root.querySelectorAll('[data-problem-select]').forEach((sel) => {
    sel.form.querySelectorAll('[data-questions]').forEach((g) => { g.hidden = g.dataset.questions !== sel.value; });
  });
  root.querySelectorAll('[data-service-select]').forEach((sel) => {
    sel.form.querySelectorAll('[data-repair-only]').forEach((el) => { el.hidden = sel.value !== 'repair'; });
  });
  root.querySelectorAll('[data-channel-select]').forEach((sel) => {
    sel.form.querySelectorAll('[data-onsite-only]').forEach((el) => { el.hidden = sel.value !== 'onsite'; });
  });
  root.querySelectorAll('[data-work-form]').forEach((form) => {
    const test = form.querySelector('input[name=kind]:checked')?.value === 'test';
    form.querySelectorAll('[data-test-only]').forEach((el) => { el.hidden = !test; });
  });
  root.querySelectorAll('[data-quote-form]').forEach(quoteTotal);
}
function partPrices() {
  try { return JSON.parse(document.getElementById('repair-parts')?.textContent || '{}'); } catch { return {}; }
}
function quoteTotal(form) {
  const prices = partPrices();
  let total = Number(form.dataset.express || 0);
  form.querySelectorAll('[data-quote-row]').forEach((row) => {
    const kind = row.querySelector('[data-line-kind]').value;
    const part = row.querySelector('[data-line-part]');
    const title = row.querySelector('input[name=line_title]');
    const price = row.querySelector('[data-line-price]');
    part.hidden = kind !== 'part';
    title.hidden = kind === 'part';
    const listed = kind === 'part' ? prices[part.value]?.price : null;
    price.placeholder = kind === 'part' ? (listed ? groupFa(listed) : 'استعلام: مبلغ') : 'مبلغ (تومان)';
    price.readOnly = Boolean(listed);
    if (listed) price.value = '';
    const qty = Number(digitsOnly(row.querySelector('[data-line-qty]').value) || 1);
    const unit = listed || Number(digitsOnly(price.value) || 0);
    const covered = row.querySelector('select[name=line_covered]')?.value === '1';
    if (!covered) total += (kind === 'discount' ? -1 : 1) * qty * unit;
  });
  const out = form.querySelector('[data-quote-total]');
  if (out) out.textContent = `${groupFa(Math.max(0, total))} تومان`;
}
document.addEventListener('change', (e) => { if (e.target.closest('form')) syncRepairForm(e.target.closest('form').parentElement); });
document.addEventListener('input', (e) => { const f = e.target.closest('[data-quote-form]'); if (f) quoteTotal(f); });
document.addEventListener('click', (e) => { if (e.target.closest('[data-add-row], [data-remove-row]')) setTimeout(() => syncRepairForm(), 0); });
document.addEventListener('DOMContentLoaded', () => syncRepairForm());
document.addEventListener('htmx:afterSettle', () => syncRepairForm());

// ── finance (core proposal 009) ─────────────────────────────────────────────────────────────────────
// Invoice editor: customer / part / model lookup, the buyer's national code / ID checked as you type (the
// same check digits as the core), a live VAT preview per line (prices include VAT; the server's numbers
// are what count), «ذخیره و صدور» through the shared confirm dialog. Receipt drawer: cheque / reference
// fields follow the method.
const FIN_DEFAULT_TAX = { part: 'parts', device: 'devices', repair_labor: 'repair', repair_part: 'parts', fee: 'technical', shipping: 'shipping', service: 'technical' };
const FIN_LOOKUP = { device: 'model', part: 'part', repair_part: 'part' };
function isNationalCode(v) {
  const c = digitsOnly(v);
  if (c.length !== 10 || new Set(c).size === 1) return false;
  const s = [...c.slice(0, 9)].reduce((t, d, i) => t + Number(d) * (10 - i), 0) % 11;
  return Number(c[9]) === (s < 2 ? s : 11 - s);
}
function isNationalId(v) {
  const c = digitsOnly(v);
  if (c.length !== 11 || new Set(c).size === 1) return false;
  const w = [29, 27, 23, 19, 17, 29, 27, 23, 19, 17];
  const step = Number(c[9]) + 2;
  const s = [...c.slice(0, 10)].reduce((t, d, i) => t + (Number(d) + step) * w[i], 0) % 11;
  return Number(c[10]) === (s === 10 ? 0 : s);
}
function finSplit(gross, rate) {
  if (!rate) return [gross, 0];
  const net = Math.round((gross * 100) / (100 + rate));
  return [net, gross - net];
}
function finEditor(form) {
  const rates = JSON.parse(form.dataset.rates || '{}');
  const sums = { gross: 0, discount: 0, net: 0, vat: 0, total: 0 };
  form.querySelectorAll('[data-fin-line]').forEach((row) => {
    const kind = row.querySelector('[data-line-kind]').value;
    const lookup = row.querySelector('[data-lookup]');
    lookup.dataset.lookup = FIN_LOOKUP[kind] || 'none';
    const qty = Number(toLatin(row.querySelector('[data-line-qty]').value).replace(/[^0-9.]/g, '') || 0);
    const unit = Number(digitsOnly(row.querySelector('[data-line-price]').value) || 0);
    const discount = Number(digitsOnly(row.querySelector('[data-line-discount]').value) || 0);
    const tax = row.querySelector('[data-line-tax]').value || FIN_DEFAULT_TAX[kind];
    const gross = Math.round(qty * unit);
    const total = Math.max(0, gross - discount);
    const [net, vat] = finSplit(total, Number(rates[tax] || 0));
    Object.entries({ gross, discount, net, vat, total }).forEach(([k, v]) => { sums[k] += v; });
    row.querySelector('[data-line-total]').textContent = total ? groupFa(total) : '—';
  });
  Object.entries(sums).forEach(([k, v]) => { const el = form.querySelector(`[data-sum="${k}"]`); if (el) el.textContent = `${groupFa(v)} تومان`; });
  const official = form.querySelector('[data-official]')?.checked;
  form.querySelector('[data-official-fields]').hidden = !official;
  form.querySelector('[data-consumer-note]').hidden = official;
  const legal = form.querySelector('input[name=buyer_kind]:checked')?.value === 'legal';
  const idInput = form.querySelector('[data-national-id]');
  form.querySelector('[data-id-label]').textContent = legal ? 'شناسه‌ی ملی (۱۱ رقم)' : 'کد ملی (۱۰ رقم)';
  const check = form.querySelector('[data-id-check]');
  const value = idInput.value.trim();
  check.textContent = !value ? '' : (legal ? isNationalId(value) : isNationalCode(value)) ? '✓ معتبر' : 'رقم کنترل درست نیست';
  check.className = `t-caption ${value && !(legal ? isNationalId(value) : isNationalCode(value)) ? 't-danger' : 't-success'}`;
}
let finTimer;
async function finLookup(input) {
  const box = input.closest('.lookup');
  const list = box.querySelector('.lookup__list');
  const kind = input.dataset.lookup;
  if (kind === 'none' || input.value.trim().length < 2) { list.hidden = true; return; }
  const res = await fetch(`/finance/lookup?kind=${kind}&q=${encodeURIComponent(input.value.trim())}`, { headers: { Accept: 'application/json' } });
  if (!res.ok) return;
  const { items } = await res.json();
  list.replaceChildren(...items.map((it) => {
    const li = document.createElement('li');
    li.setAttribute('role', 'option');
    li.tabIndex = 0;
    li.textContent = it.label;
    li.dataset.item = JSON.stringify(it);
    return li;
  }));
  list.hidden = !items.length;
}
async function finDevices(form) {
  const select = form.querySelector('[data-devices]');
  const customer = form.querySelector('[data-customer-id]')?.value;
  if (!select || !customer) return;
  const res = await fetch(`/finance/lookup?kind=devices&customer=${customer}`, { headers: { Accept: 'application/json' } });
  if (!res.ok) return;
  const { items } = await res.json();
  const keep = select.dataset.selected;
  select.replaceChildren(new Option('— بدون دستگاه —', ''), ...items.map((d) => new Option(d.label, d.id, false, String(d.id) === keep)));
}
function finPick(li) {
  const it = JSON.parse(li.dataset.item);
  const box = li.closest('.lookup');
  const input = box.querySelector('[data-lookup]');
  const kind = input.dataset.lookup;
  input.value = kind === 'customer' ? it.label : it.label.replace(/ \([^)]*\)$/, '');
  box.querySelectorAll('[data-lookup-id]').forEach((h) => { h.value = h.dataset.lookupId === kind ? it.id : ''; });
  box.querySelector('.lookup__list').hidden = true;
  const row = li.closest('[data-fin-line]');
  if (row && it.price) { const price = row.querySelector('[data-line-price]'); price.value = groupFa(it.price); }
  const form = li.closest('form');
  if (kind === 'customer') finDevices(form);
  finEditor(form);
}
document.addEventListener('input', (e) => {
  const form = e.target.closest('[data-fin-editor]');
  if (!form) return;
  if (e.target.matches('[data-lookup]')) {
    e.target.closest('.lookup').querySelectorAll('[data-lookup-id]').forEach((h) => { h.value = ''; });
    clearTimeout(finTimer);
    finTimer = setTimeout(() => finLookup(e.target), 250);
  }
  finEditor(form);
});
document.addEventListener('change', (e) => { const form = e.target.closest('[data-fin-editor]'); if (form) finEditor(form); });
document.addEventListener('click', (e) => {
  const li = e.target.closest('.lookup__list [role=option]');
  if (li) finPick(li);
  const then = e.target.closest('[data-then-value]');
  if (then) {
    const form = then.closest('form');
    form.querySelector('[data-then]').value = then.dataset.thenValue;
    if (then.dataset.thenValue === 'issue') form.setAttribute('data-confirm', ''); else form.removeAttribute('data-confirm');
  }
  if (e.target.closest('[data-add-row], [data-remove-row]')) setTimeout(() => document.querySelectorAll('[data-fin-editor]').forEach(finEditor), 0);
  if (!e.target.closest('.lookup')) document.querySelectorAll('.lookup__list').forEach((l) => { l.hidden = true; });
});
document.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.matches('.lookup__list [role=option]')) { e.preventDefault(); finPick(e.target); } });
function finReceipt(form) {
  const method = form.querySelector('input[name=method]:checked')?.value;
  form.querySelectorAll('[data-method-only]').forEach((el) => {
    const show = el.dataset.methodOnly.split(' ').includes(method);
    el.hidden = !show;
    el.querySelectorAll('input').forEach((i) => { i.disabled = !show; });
  });
}
document.addEventListener('change', (e) => { const f = e.target.closest('[data-receipt-form]'); if (f) finReceipt(f); });
document.addEventListener('click', (e) => { if (e.target.closest('[data-open-drawer="drawer-receipt"]')) setTimeout(() => document.querySelectorAll('[data-receipt-form]').forEach(finReceipt), 0); });
document.addEventListener('DOMContentLoaded', () => document.querySelectorAll('[data-fin-editor]').forEach((f) => { finEditor(f); finDevices(f); }));
document.addEventListener('htmx:afterSettle', () => document.querySelectorAll('[data-fin-editor]').forEach(finEditor));
document.addEventListener('click', (e) => { if (e.target.closest('[data-print]')) window.print(); });

// 015: «همه حاضر» on the attendance sheet marks every student present (the staff member still saves).
document.addEventListener('click', (e) => {
  const all = e.target.closest('[data-all-present]');
  if (!all) return;
  all.closest('form')?.querySelectorAll('input[type=radio][value=present]').forEach((r) => { r.checked = true; });
});

// ── «تنظیمات» (core 014): filter the cards of the open group; a toman field reads «۱٫۵ میلیون تومان» ───────
document.addEventListener('input', (e) => {
  const box = e.target.closest?.('[data-setting-filter]');
  if (!box) return;
  const q = box.value.trim().toLowerCase();
  let shown = 0;
  document.querySelectorAll('[data-setting-label]').forEach((card) => {
    const hit = !q || card.dataset.settingLabel.toLowerCase().includes(q);
    card.hidden = !hit;
    shown += hit ? 1 : 0;
  });
  const empty = document.querySelector('[data-setting-empty]');
  if (empty) empty.hidden = shown > 0;
});
function tomanReading(el) {
  const out = document.getElementById(el.getAttribute('aria-describedby'));
  if (!out?.matches('[data-reading-out]')) return;
  const n = Number(toLatin(el.value).replace(/\D/g, ''));
  const fa = (x) => new Intl.NumberFormat('fa-IR', { maximumFractionDigits: 1 }).format(x);
  out.textContent = !n ? '' : n >= 1e9 ? `${fa(n / 1e9)} میلیارد تومان` : n >= 1e6 ? `${fa(n / 1e6)} میلیون تومان`
    : n >= 1e3 ? `${fa(n / 1e3)} هزار تومان` : `${fa(n)} تومان`;
}
document.addEventListener('input', (e) => { if (e.target.matches?.('input[data-reading]')) tomanReading(e.target); });
const initReadings = () => document.querySelectorAll('input[data-reading]').forEach(tomanReading);
document.addEventListener('DOMContentLoaded', initReadings);
document.addEventListener('htmx:afterSettle', initReadings);

// ── «پیام‌ها» (core 014-A): rule editor — live preview with sample data, characters / SMS parts, the timing
// sentence, variable chips that insert at the cursor; «کپی متن»; a drawer the server sent with the page opens ──
const msgNum = (n) => new Intl.NumberFormat('fa-IR', { useGrouping: false }).format(n);
const UNIT_FA = { days: 'روز', hours: 'ساعت', minutes: 'دقیقه' };
function msgEditor(box) {
  const form = box.querySelector('form');
  const text = box.querySelector('[data-msg-text]');
  if (!form || !text) return;
  let samples = {};
  try { samples = JSON.parse(box.dataset.samples || '{}'); } catch (err) { samples = {}; }
  const render = (t) => t.replace(/\{([A-Z_]+)\}/g, (m, k) => samples[k] ?? '').replace(/\s+/g, ' ').trim();
  const update = () => {
    const shown = render(text.value);
    box.querySelector('[data-msg-preview]').textContent = shown || '…';
    const n = shown.length;
    const parts = n <= 70 ? 1 : Math.ceil(n / 67);
    const count = box.querySelector('[data-msg-count]');
    count.textContent = `${msgNum(n)} نویسه، ${msgNum(parts)} پیامک${parts > 2 ? ' — کوتاه‌تر بنویسید' : ''}`;
    count.classList.toggle('is-long', parts > 2);
    const timing = form.elements.timing?.value || 'now';
    const amount = Number(toLatin(form.elements.amount?.value || '0').replace(/\D/g, '') || 0);
    const unit = form.elements.unit?.value || 'days';
    const at = form.elements.send_at?.value;
    const anchor = box.dataset.anchor || 'رویداد';
    const hour = at ? `، ساعت ${at.slice(0, 5).replace(/\d/g, (d) => '۰۱۲۳۴۵۶۷۸۹'[d])}` : '';
    let sentence = 'فوراً بعد از رویداد';
    if (timing !== 'now') {
      if (!amount) sentence = box.dataset.dateAnchor ? `روز ${anchor}${hour}` : `هم‌زمان با ${anchor}${hour}`;
      else sentence = `${msgNum(amount)} ${UNIT_FA[unit]} ${timing === 'before' ? 'قبل از' : 'بعد از'} ${anchor}${hour}`;
    }
    box.querySelector('[data-msg-summary]').textContent = sentence;
  };
  box.addEventListener('input', update);
  box.addEventListener('change', update);
  box.addEventListener('click', (e) => {
    const chip = e.target.closest('[data-insert]');
    if (!chip || text.disabled) return;
    const token = `{${chip.dataset.insert}}`;
    const start = text.selectionStart ?? text.value.length;
    text.value = text.value.slice(0, start) + token + text.value.slice(text.selectionEnd ?? start);
    text.focus();
    text.setSelectionRange(start + token.length, start + token.length);
    update();
  });
  update();
}
document.addEventListener('htmx:load', (e) => {
  const root = e.target;
  [root, ...(root.querySelectorAll?.('[data-msg-editor]') || [])].forEach((el) => el.matches?.('[data-msg-editor]') && msgEditor(el));
  root.querySelectorAll?.('.overlay[data-autoopen][hidden]').forEach((el) => { el.dataset.ephemeral = '1'; openOverlay(el); });
});
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('[data-copy]');
  if (!btn) return;
  try { await navigator.clipboard.writeText(btn.dataset.copy); btn.classList.add('is-copied'); } catch (err) { /* no clipboard (http) */ }
  setTimeout(() => btn.classList.remove('is-copied'), 1500);
});

// ── «مجله» (core 013): the block editor page ─────────────────────────────────────────────────────────
document.addEventListener('htmx:load', (e) => {
  const root = e.target.matches?.('[data-journal-editor]') ? e.target : e.target.querySelector?.('[data-journal-editor]');
  if (root && !root.dataset.bound) { root.dataset.bound = '1'; journalEditor(root, { openOverlay, closeOverlay }); }
});

// ── resend countdown (login code page): [data-countdown] counts down then re-enables ──────────────
// Bound on htmx:load: hx-boost swaps <body>, so a one-off query at module load never sees the code page.
function startCountdown(btn) {
  if (btn.dataset.countdownBound) return;
  btn.dataset.countdownBound = '1';
  let left = Number(btn.dataset.countdown) || 0;
  if (left <= 0) return;
  const label = btn.dataset.countdownLabel || 'ارسال مجدد کد';
  const tick = () => {
    left -= 1;
    if (left <= 0) {
      btn.disabled = false;
      btn.textContent = label;
      return;
    }
    btn.textContent = `${label} (${new Intl.NumberFormat('fa-IR').format(left)} ثانیه)`;
    setTimeout(tick, 1000);
  };
  tick();
}
const startCountdowns = (root) => {
  if (root.matches?.('[data-countdown]')) startCountdown(root);
  root.querySelectorAll?.('[data-countdown]').forEach(startCountdown);
};
startCountdowns(document);
document.addEventListener('htmx:load', (e) => startCountdowns(e.target));
