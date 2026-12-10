// «مجله» block editor (core proposal 013 D2): the article body is a list of blocks edited here and saved as
// JSON through /marketing/journal/<id>/save (the core validates every block). Autosave every 20 s for drafts;
// a live post changes only on «ذخیره». The side panel holds the live preview (the site's own page in an
// iframe), the checklist, SEO, settings (cover, category, tags, linked products) and the revisions.

const AUTOSAVE_MS = 20000;
const TYPE_LABEL = {
  p: 'پاراگراف', h2: 'تیتر', h3: 'زیرتیتر', img: 'تصویر', gallery: 'گالری', quote: 'نقل‌قول', callout: 'کادر نکته',
  list: 'فهرست', table: 'جدول', video: 'ویدیو', faq: 'پرسش و پاسخ', product: 'کارت محصول', cta: 'دکمه‌ی اقدام',
};
const KIND_LABEL = { device: 'دستگاه', part: 'قطعه', course: 'دوره' };
const LINK_FIELD = { device: 'devices', part: 'parts', course: 'courses' };
const TEXT_TYPES = new Set(['p', 'quote', 'callout']);
const fa = (n) => new Intl.NumberFormat('fa-IR', { useGrouping: false }).format(n);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const when = (iso) => {
  try { return new Intl.DateTimeFormat('fa-IR-u-ca-persian', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(iso)); } catch (err) { return ''; }
};
const clock = (d = new Date()) => new Intl.DateTimeFormat('fa-IR', { hour: '2-digit', minute: '2-digit', hour12: false }).format(d);

function fresh(t) {
  return {
    p: { t, v: '' }, h2: { t, v: '' }, h3: { t, v: '' }, img: { t, asset: null, caption: '', wide: false },
    gallery: { t, assets: [], caption: '' }, quote: { t, v: '', by: '' }, callout: { t, tone: 'tip', v: '' },
    list: { t, ordered: false, items: [''] }, table: { t, head: ['', ''], rows: [['', '']] },
    video: { t, aparat: '', caption: '' }, faq: { t, items: [{ q: '', a: '' }] }, product: { t, kind: '', id: null },
    cta: { t, kind: 'booking', v: '' },
  }[t];
}

let active = null; // the editor on the current page (hx-boost swaps <body>)

export function journalEditor(root, { openOverlay, closeOverlay }) {
  if (active?.timer) clearInterval(active.timer);
  active?.abort.abort(); // document listeners of the previous editor page
  const boot = JSON.parse(document.getElementById('jed-boot').textContent);
  const post = boot.post;
  const can = boot.can;
  const live = ['published', 'scheduled', 'archived'].includes(post.status);
  const editable = live ? can.publish : can.update;
  const csrf = () => root.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
  const icon = (name) => root.querySelector(`template[data-icon="${name}"]`)?.innerHTML || '';
  const list = root.querySelector('[data-blocks]');
  const stateEl = root.querySelector('[data-save-state]');
  const assets = new Map(boot.assets.map((a) => [a.id, a]));
  const names = { ...boot.products };
  const linked = { devices: [...post.devices], parts: [...post.parts], courses: [...post.courses] };
  let body = structuredClone(post.body || []);
  let version = 0; // bumps on every change; a save clears «dirty» only if nothing changed meanwhile
  let savedVersion = 0;
  let saving = null;
  let previewUrl = boot.preview_url;
  const loaded = { title: post.title, body: JSON.stringify(body) };
  const state = { root, timer: null, abort: new AbortController(), dirty: () => version !== savedVersion, save };
  active = state;

  const setState = (text, tone = '') => { stateEl.textContent = text; stateEl.dataset.tone = tone; };
  const touch = () => {
    version += 1;
    setState(live ? 'تغییرهای ذخیره‌نشده — با «ذخیره» روی سایت می‌رود' : 'تغییرهای ذخیره‌نشده', 'warn');
    updateSeo();
  };

  // ── blocks ──────────────────────────────────────────────────────────────────────────────────────
  const field = (b, i, key, label, { area = false, rows = 2, max = 4000, ph = '' } = {}) => {
    const id = `b${i}-${key}`;
    const input = area
      ? `<textarea id="${id}" class="textarea jed-grow" data-k="${key}" rows="${rows}" maxlength="${max}" placeholder="${esc(ph)}">${esc(b[key])}</textarea>`
      : `<input id="${id}" class="input" data-k="${key}" maxlength="${max}" value="${esc(b[key])}" placeholder="${esc(ph)}">`;
    return `<div class="field"><label class="field__label" for="${id}">${label}</label>${input}</div>`;
  };
  const thumb = (id) => {
    const a = assets.get(Number(id));
    if (!a) return `<span class="jed-thumb is-missing">${icon('image')}</span>`;
    return a.kind === 'video'
      ? `<span class="jed-thumb">${icon('video')}<span>${esc(a.alt || 'ویدیو')}</span></span>`
      : `<img class="jed-thumb" src="${esc(boot.site + a.url)}" alt="${esc(a.alt)}">`;
  };

  function editorFor(b, i) {
    switch (b.t) {
      case 'p':
        return `<textarea class="textarea jed-grow jed-p" data-k="v" rows="3" maxlength="4000" aria-label="متن پاراگراف" placeholder="بنویسید…">${esc(b.v)}</textarea>`;
      case 'h2': case 'h3':
        return `<input class="input jed-h jed-${b.t}" data-k="v" maxlength="120" value="${esc(b.v)}" aria-label="${TYPE_LABEL[b.t]}" placeholder="${TYPE_LABEL[b.t]}">`;
      case 'img':
        return `<div class="jed-media-pick">${b.asset ? thumb(b.asset) : ''}<button type="button" class="btn btn-secondary btn-sm" data-pick-media="image">${icon('image')}${b.asset ? 'تغییر تصویر' : 'انتخاب یا بارگذاری تصویر'}</button></div>
          ${field(b, i, 'caption', 'زیرنویس (اختیاری)', { max: 200 })}
          <label class="check"><input type="checkbox" data-k="wide"${b.wide ? ' checked' : ''}><span>تمام‌عرض</span></label>`;
      case 'gallery':
        return `<div class="jed-gallery">${(b.assets || []).map((id, n) => `<span class="jed-gallery__item">${thumb(id)}<button type="button" class="icon-btn" data-gallery-remove="${n}" aria-label="برداشتن">${icon('close')}</button></span>`).join('')}
          <button type="button" class="btn btn-secondary btn-sm" data-pick-media="gallery">${icon('plus')}افزودن تصویر</button></div>
          <span class="t-caption">${fa((b.assets || []).length)} از ۲ تا ۶ تصویر</span>${field(b, i, 'caption', 'زیرنویس (اختیاری)', { max: 200 })}`;
      case 'quote':
        return `${field(b, i, 'v', 'متن نقل‌قول', { area: true, max: 600 })}${field(b, i, 'by', 'گوینده (اختیاری)', { max: 80, ph: 'مثلاً: دکتر …، متخصص پوست' })}`;
      case 'callout':
        return `<div class="segmented jed-tones" role="group" aria-label="نوع کادر">${boot.tones.map((x) => `<button type="button" data-tone="${x.key}" aria-pressed="${b.tone === x.key}">${x.label}</button>`).join('')}</div>
          <textarea class="textarea jed-grow" data-k="v" rows="2" maxlength="800" aria-label="متن کادر">${esc(b.v)}</textarea>`;
      case 'list':
        return `<div class="segmented" role="group" aria-label="نوع فهرست"><button type="button" data-ordered="0" aria-pressed="${!b.ordered}">• نقطه‌ای</button><button type="button" data-ordered="1" aria-pressed="${!!b.ordered}">۱. شماره‌دار</button></div>
          <textarea class="textarea jed-grow" data-k="items" rows="3" aria-label="موردهای فهرست، هر خط یک مورد">${esc((b.items || []).join('\n'))}</textarea><span class="t-caption">هر خط یک مورد.</span>`;
      case 'table':
        return `<div class="jed-table-wrap"><table class="jed-table"><thead><tr>${b.head.map((h, c) => `<th><input class="input" data-k="head" data-c="${c}" value="${esc(h)}" maxlength="80" aria-label="سرستون ${fa(c + 1)}" placeholder="سرستون"></th>`).join('')}<th class="jed-table__x"><button type="button" class="icon-btn" data-col-remove aria-label="حذف ستون آخر" ${b.head.length < 2 ? 'disabled' : ''}>${icon('close')}</button></th></tr></thead>
          <tbody>${b.rows.map((r, n) => `<tr>${b.head.map((_h, c) => `<td><input class="input" data-k="cell" data-r="${n}" data-c="${c}" value="${esc(r[c] ?? '')}" maxlength="200" aria-label="ردیف ${fa(n + 1)}، ستون ${fa(c + 1)}"></td>`).join('')}<td class="jed-table__x"><button type="button" class="icon-btn" data-row-remove="${n}" aria-label="حذف ردیف ${fa(n + 1)}" ${b.rows.length < 2 ? 'disabled' : ''}>${icon('trash')}</button></td></tr>`).join('')}</tbody></table></div>
          <div class="row"><button type="button" class="btn btn-ghost btn-sm" data-row-add>${icon('plus')}ردیف</button><button type="button" class="btn btn-ghost btn-sm" data-col-add ${b.head.length >= 8 ? 'disabled' : ''}>${icon('plus')}ستون</button></div>`;
      case 'video':
        return `<div class="form-grid"><div class="field"><label class="field__label" for="b${i}-ap">شناسه‌ی ویدیوی آپارات</label><input id="b${i}-ap" class="input input-ltr" dir="ltr" data-k="aparat" value="${esc(b.aparat || '')}" placeholder="aparat.com/v/<b>AbC12</b>"></div>
          <div class="field"><span class="field__label">یا فایل ویدیو (تا ۱۰۰ مگابایت)</span><div class="jed-media-pick">${b.asset ? thumb(b.asset) : ''}<button type="button" class="btn btn-secondary btn-sm" data-pick-media="video">${icon('video')}${b.asset ? 'تغییر' : 'انتخاب'}</button></div></div></div>
          ${field(b, i, 'caption', 'زیرنویس (اختیاری)', { max: 200 })}`;
      case 'faq':
        return `<ol class="jed-faq">${b.items.map((x, n) => `<li><input class="input" data-k="q" data-n="${n}" value="${esc(x.q)}" maxlength="200" placeholder="پرسش" aria-label="پرسش ${fa(n + 1)}"><textarea class="textarea jed-grow" data-k="a" data-n="${n}" rows="2" maxlength="1200" placeholder="پاسخ" aria-label="پاسخ ${fa(n + 1)}">${esc(x.a)}</textarea><button type="button" class="icon-btn" data-faq-remove="${n}" aria-label="حذف پرسش ${fa(n + 1)}" ${b.items.length < 2 ? 'disabled' : ''}>${icon('trash')}</button></li>`).join('')}</ol>
          <button type="button" class="btn btn-ghost btn-sm" data-faq-add>${icon('plus')}پرسش تازه</button><span class="t-caption">در گوگل به‌صورت «پرسش‌های متداول» دیده می‌شود.</span>`;
      case 'product': {
        const label = b.id ? names[`${b.kind}:${b.id}`] : '';
        return `${b.id ? `<div class="jed-product">${icon('box')}<span><span class="t-caption">${KIND_LABEL[b.kind] || ''}</span> <b>${esc(label || `#${b.id}`)}</b></span><span class="t-caption">قیمت، موجودی و کلاس بعدی روی سایت زنده نمایش داده می‌شود.</span></div>` : ''}
          <div class="jed-picker" data-picker="block"><input class="input" type="search" placeholder="${b.id ? 'محصول دیگر…' : 'جستجوی دستگاه، قطعه یا دوره'}" data-picker-input autocomplete="off" aria-label="جستجوی محصول"><ul class="jed-picker__list" data-picker-list hidden></ul></div>`;
      }
      case 'cta':
        return `<div class="form-grid"><div class="field"><label class="field__label" for="b${i}-ck">اقدام</label><select id="b${i}-ck" class="select" data-k="kind">${boot.ctas.map((x) => `<option value="${x.key}"${b.kind === x.key ? ' selected' : ''}>${x.label}</option>`).join('')}</select></div>
          ${field(b, i, 'v', 'جمله‌ی بالای دکمه (اختیاری)', { max: 200, ph: 'مثلاً: هنوز مطمئن نیستید؟ دستگاه را از نزدیک ببینید.' })}</div>`;
      default:
        return '';
    }
  }

  function render() {
    list.innerHTML = body.map((b, i) => `<li class="jed-block jed-block--${b.t}" data-i="${i}">
      <div class="jed-block__head"><button type="button" class="jed-handle" data-drag aria-label="جابه‌جایی (کشیدن)" title="بکشید">${icon('menu')}</button>
        <span class="jed-block__type">${TYPE_LABEL[b.t] || b.t}</span>
        ${TEXT_TYPES.has(b.t) ? `<span class="jed-fmt" role="group" aria-label="قالب متن"><button type="button" data-fmt="bold" title="پررنگ"><b>B</b></button><button type="button" data-fmt="italic" title="کج"><i>I</i></button><button type="button" data-fmt="link" title="لینک">لینک</button></span>` : ''}
        <span class="jed-block__tools"><button type="button" class="icon-btn" data-move="-1" aria-label="بالا" ${i === 0 ? 'disabled' : ''}><span class="jed-up">${icon('chevronDown')}</span></button><button type="button" class="icon-btn" data-move="1" aria-label="پایین" ${i === body.length - 1 ? 'disabled' : ''}>${icon('chevronDown')}</button><button type="button" class="icon-btn jed-danger" data-remove aria-label="حذف بلوک">${icon('trash')}</button></span></div>
      <div class="jed-block__body">${editorFor(b, i)}</div>
      <span class="field__error" data-block-error hidden></span>
      <button type="button" class="jed-insert" data-add-menu data-after="${i}" aria-label="افزودن بلوک بعد از این">${icon('plus')}</button></li>`).join('');
    if (!body.length) list.innerHTML = '<li class="jed-blocks__empty t-muted">متن خالی است. با «افزودن بلوک» شروع کنید؛ یک مقاله‌ی خوب دست‌کم یک تیتر، چند پاراگراف و یک تصویر دارد.</li>';
    list.querySelectorAll('.jed-grow').forEach(grow);
    if (!editable) root.querySelectorAll('.jed-main input, .jed-main textarea, .jed-main select, .jed-main button, .jed-side [data-f], [data-cover-file]').forEach((el) => { el.disabled = true; });
  }
  function grow(el) { el.style.height = 'auto'; el.style.height = `${el.scrollHeight + 2}px`; }

  const indexOf = (el) => Number(el.closest('[data-i]')?.dataset.i);
  function focusBlock(i) {
    const el = list.querySelector(`[data-i="${i}"] .jed-block__body :is(textarea, input, button)`);
    el?.focus();
    el?.closest('.jed-block')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }
  function insert(t, at) {
    body.splice(at, 0, fresh(t));
    touch();
    render();
    focusBlock(at);
    if (t === 'img' || t === 'gallery') pickMedia(at, t === 'gallery' ? 'gallery' : 'image');
  }

  list.addEventListener('input', (e) => {
    const el = e.target;
    const i = indexOf(el);
    const b = body[i];
    const k = el.dataset.k;
    if (!b || !k) return;
    if (el.matches('.jed-grow')) grow(el);
    if (k === 'items') b.items = el.value.split('\n');
    else if (k === 'head') b.head[Number(el.dataset.c)] = el.value;
    else if (k === 'cell') b.rows[Number(el.dataset.r)][Number(el.dataset.c)] = el.value;
    else if (k === 'q' || k === 'a') b.items[Number(el.dataset.n)][k] = el.value;
    else if (el.type === 'checkbox') b[k] = el.checked;
    else b[k] = el.value;
    el.closest('.jed-block')?.classList.remove('is-error');
    touch();
  });

  root.addEventListener('click', (e) => {
    const t = e.target;
    const btn = t.closest('button');
    if (!btn || btn.disabled) return;
    const i = indexOf(btn);
    const b = body[i];
    if (btn.matches('[data-add-menu]')) { openMenu(btn); return; }
    if (btn.matches('[data-add]')) {
      const after = btn.closest('.jed-menu').dataset.after;
      closeMenu();
      insert(btn.dataset.add, after === undefined || after === '' ? body.length : Number(after) + 1);
      return;
    }
    if (btn.matches('[data-panel-tab]')) { showPanel(btn.dataset.panelTab); return; }
    if (btn.matches('[data-panel-go]')) { showPanel(btn.dataset.panelGo); root.querySelector('.jed-side').scrollIntoView({ behavior: 'smooth' }); return; }
    if (btn.matches('[data-save]')) { save(); return; }
    if (btn.matches('[data-preview-size]')) {
      root.querySelectorAll('[data-preview-size]').forEach((x) => x.setAttribute('aria-pressed', String(x === btn)));
      root.querySelector('[data-preview-frame-wrap]').classList.toggle('is-phone', btn.dataset.previewSize === 'phone');
      return;
    }
    if (btn.matches('[data-preview-reload]')) { reloadPreview(); return; }
    if (btn.matches('[data-linked-remove]')) {
      const [kind, id] = btn.dataset.linkedRemove.split(':');
      linked[LINK_FIELD[kind]] = linked[LINK_FIELD[kind]].filter((x) => x !== Number(id));
      renderLinked();
      touch();
      return;
    }
    if (!b) return;
    if (btn.matches('[data-move]')) {
      const to = i + Number(btn.dataset.move);
      if (to < 0 || to >= body.length) return;
      [body[i], body[to]] = [body[to], body[i]];
      touch(); render();
      list.querySelector(`[data-i="${to}"] [data-move="${btn.dataset.move}"]`)?.focus();
    } else if (btn.matches('[data-remove]')) {
      const empty = JSON.stringify(b) === JSON.stringify(fresh(b.t));
      if (!empty && !window.confirm(`این «${TYPE_LABEL[b.t]}» حذف شود؟ (با «نسخه‌ها» برمی‌گردد)`)) return;
      body.splice(i, 1); touch(); render(); focusBlock(Math.max(0, i - 1));
    } else if (btn.matches('[data-fmt]')) {
      format(btn.closest('.jed-block').querySelector('textarea[data-k="v"]'), btn.dataset.fmt, i);
    } else if (btn.matches('[data-tone]')) { b.tone = btn.dataset.tone; touch(); render(); }
    else if (btn.matches('[data-ordered]')) { b.ordered = btn.dataset.ordered === '1'; touch(); render(); }
    else if (btn.matches('[data-row-add]')) { b.rows.push(b.head.map(() => '')); touch(); render(); }
    else if (btn.matches('[data-row-remove]')) { b.rows.splice(Number(btn.dataset.rowRemove), 1); touch(); render(); }
    else if (btn.matches('[data-col-add]')) { b.head.push(''); b.rows.forEach((r) => r.push('')); touch(); render(); }
    else if (btn.matches('[data-col-remove]')) { b.head.pop(); b.rows.forEach((r) => r.splice(b.head.length)); touch(); render(); }
    else if (btn.matches('[data-faq-add]')) { b.items.push({ q: '', a: '' }); touch(); render(); list.querySelector(`[data-i="${i}"] [data-k="q"][data-n="${b.items.length - 1}"]`)?.focus(); }
    else if (btn.matches('[data-faq-remove]')) { b.items.splice(Number(btn.dataset.faqRemove), 1); touch(); render(); }
    else if (btn.matches('[data-gallery-remove]')) { b.assets.splice(Number(btn.dataset.galleryRemove), 1); touch(); render(); }
    else if (btn.matches('[data-pick-media]')) pickMedia(i, btn.dataset.pickMedia);
  });

  function format(area, kind, i) {
    if (!area) return;
    const { selectionStart: s, selectionEnd: e, value } = area;
    const picked = value.slice(s, e) || (kind === 'link' ? 'متن لینک' : 'متن');
    let out = picked;
    if (kind === 'bold') out = `**${picked}**`;
    if (kind === 'italic') out = `*${picked}*`;
    if (kind === 'link') {
      const url = window.prompt('نشانی لینک (داخلی مثل /devices/… یا با https://)', '/');
      if (!url) return;
      out = `[${picked}](${url.trim()})`;
    }
    area.value = value.slice(0, s) + out + value.slice(e);
    area.focus();
    area.setSelectionRange(s, s + out.length);
    body[i].v = area.value;
    grow(area);
    touch();
  }

  // «+» menu
  let menu = null;
  function openMenu(btn) {
    closeMenu();
    menu = root.querySelector('#jed-menu').content.firstElementChild.cloneNode(true);
    menu.dataset.after = btn.dataset.after ?? '';
    btn.after(menu);
    menu.querySelector('button')?.focus();
  }
  function closeMenu() { menu?.remove(); menu = null; }
  root.addEventListener('keydown', (e) => {
    if (menu && e.key === 'Escape') { e.stopPropagation(); closeMenu(); return; }
    if (menu && ['ArrowDown', 'ArrowUp'].includes(e.key) && e.target.closest('.jed-menu')) {
      e.preventDefault();
      const items = [...menu.querySelectorAll('button')];
      const n = items.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1);
      items[(n + items.length) % items.length].focus();
    }
    if (e.altKey && ['ArrowUp', 'ArrowDown'].includes(e.key) && e.target.closest('[data-i]')) {
      e.preventDefault();
      e.target.closest('[data-i]').querySelector(`[data-move="${e.key === 'ArrowUp' ? -1 : 1}"]`)?.click();
    }
  });
  document.addEventListener('click', (e) => { if (menu && !e.target.closest('.jed-menu, [data-add-menu]')) closeMenu(); }, { signal: state.abort.signal });

  // drag to reorder (the handle starts it; buttons and Alt+↑/↓ do the same from the keyboard)
  let dragFrom = null;
  list.addEventListener('pointerdown', (e) => { if (e.target.closest('[data-drag]')) e.target.closest('.jed-block').draggable = true; });
  list.addEventListener('dragstart', (e) => { dragFrom = indexOf(e.target); e.dataTransfer.effectAllowed = 'move'; e.target.classList.add('is-dragging'); });
  list.addEventListener('dragover', (e) => {
    const li = e.target.closest('.jed-block');
    if (dragFrom === null || !li) return;
    e.preventDefault();
    list.querySelectorAll('.is-drop').forEach((x) => x.classList.remove('is-drop'));
    li.classList.add('is-drop');
  });
  list.addEventListener('drop', (e) => {
    const li = e.target.closest('.jed-block');
    if (dragFrom === null || !li) return;
    e.preventDefault();
    const to = indexOf(li);
    if (to !== dragFrom) { const [moved] = body.splice(dragFrom, 1); body.splice(to, 0, moved); touch(); }
    dragFrom = null;
    render();
  });
  list.addEventListener('dragend', () => { dragFrom = null; render(); });

  // ── product pickers (a product block, and «محصولات مرتبط») ──────────────────────────────────────
  let searchTimer = null;
  root.addEventListener('input', (e) => {
    const input = e.target.closest('[data-picker-input]');
    if (!input) return;
    const box = input.closest('[data-picker]');
    const out = box.querySelector('[data-picker-list]');
    clearTimeout(searchTimer);
    if (input.value.trim().length < 2) { out.hidden = true; return; }
    searchTimer = setTimeout(async () => {
      const r = await fetch(`/marketing/journal/products?q=${encodeURIComponent(input.value.trim())}`, { headers: { Accept: 'application/json' } });
      const data = r.ok ? await r.json() : { items: [] };
      out.innerHTML = data.items.length
        ? data.items.map((x) => `<li><button type="button" data-pick-product="${x.kind}:${x.id}" data-label="${esc(x.label)}"><span class="badge badge-outline">${x.kind_label}</span>${esc(x.label)}</button></li>`).join('')
        : '<li class="t-caption jed-picker__none">چیزی پیدا نشد.</li>';
      out.hidden = false;
    }, 250);
  });
  root.addEventListener('click', (e) => {
    const pick = e.target.closest('[data-pick-product]');
    if (!pick) return;
    const [kind, id] = pick.dataset.pickProduct.split(':');
    names[`${kind}:${id}`] = pick.dataset.label;
    const box = pick.closest('[data-picker]');
    if (box.dataset.picker === 'linked') {
      const key = LINK_FIELD[kind];
      if (!linked[key].includes(Number(id))) linked[key].push(Number(id));
      box.querySelector('[data-picker-input]').value = '';
      box.querySelector('[data-picker-list]').hidden = true;
      renderLinked();
    } else {
      const i = indexOf(box);
      body[i].kind = kind;
      body[i].id = Number(id);
      render();
    }
    touch();
  });
  function renderLinked() {
    const chips = Object.entries(LINK_FIELD).flatMap(([kind, key]) => linked[key].map((id) => `<li class="chip"><span class="t-caption">${KIND_LABEL[kind]}</span> ${esc(names[`${kind}:${id}`] || `#${id}`)}<button type="button" class="icon-btn" data-linked-remove="${kind}:${id}" aria-label="برداشتن ${esc(names[`${kind}:${id}`] || '')}"${editable ? '' : ' disabled'}>${icon('close')}</button></li>`));
    root.querySelector('[data-linked]').innerHTML = chips.join('') || '<li class="t-caption t-muted">هنوز محصولی لینک نشده.</li>';
  }

  // ── media library (image / gallery / video blocks) ──────────────────────────────────────────────
  const media = root.querySelector('[data-media]');
  let mediaFor = null;
  async function loadLibrary() {
    const { kind } = mediaFor;
    const q = media.querySelector('[data-media-q]').value.trim();
    const r = await fetch(`/marketing/journal/assets?kind=${kind}&q=${encodeURIComponent(q)}`, { headers: { Accept: 'application/json' } });
    const data = r.ok ? await r.json() : { items: [] };
    data.items.forEach((a) => assets.set(a.id, a));
    media.querySelector('[data-media-count]').textContent = data.items.length ? `${fa(data.items.length)} فایل` : '';
    media.querySelector('[data-media-list]').innerHTML = data.items.length
      ? data.items.map((a) => `<li><button type="button" class="jed-tile${mediaFor.picked.includes(a.id) ? ' is-picked' : ''}" data-asset="${a.id}" aria-pressed="${mediaFor.picked.includes(a.id)}">${a.kind === 'video' ? `<span class="jed-tile__video">${icon('video')}</span>` : `<img src="${esc(boot.site + a.url)}" alt="" loading="lazy">`}<span class="jed-tile__alt">${esc(a.alt || 'بدون متن جایگزین')}</span></button></li>`).join('')
      : '<li class="t-muted t-small">کتابخانه خالی است؛ اولین فایل را بالا بارگذاری کنید.</li>';
  }
  function pickMedia(i, mode) {
    const kind = mode === 'video' ? 'video' : 'image';
    const current = body[i];
    mediaFor = { i, mode, kind, picked: mode === 'gallery' ? [...(current.assets || [])] : [] };
    media.querySelector('[data-media-title]').textContent = { image: 'انتخاب تصویر', gallery: 'تصویرهای گالری (۲ تا ۶)', video: 'انتخاب ویدیو' }[mode];
    media.querySelector('[data-media-file]').accept = kind === 'video' ? 'video/mp4,video/webm' : 'image/jpeg,image/png,image/webp';
    media.querySelector('[data-media-alt-field] .req').hidden = kind === 'video';
    media.querySelector('[data-media-hint]').textContent = kind === 'video' ? 'MP4 یا WebM، تا ۱۰۰ مگابایت' : 'JPG، PNG یا WebP، تا ۱۰ مگابایت';
    media.querySelector('[data-media-error]').hidden = true;
    media.querySelector('[data-media-upload]').reset();
    updatePicked();
    openOverlay(media);
    loadLibrary();
  }
  function updatePicked() {
    const done = media.querySelector('[data-media-done]');
    done.hidden = mediaFor.mode !== 'gallery';
    media.querySelector('[data-media-picked]').textContent = `(${fa(mediaFor.picked.length)})`;
    done.disabled = mediaFor.picked.length < 2;
  }
  function choose(ids) {
    const b = body[mediaFor.i];
    if (mediaFor.mode === 'gallery') b.assets = ids.slice(0, 6);
    else { b.asset = ids[0]; if (mediaFor.mode === 'video') b.aparat = ''; }
    touch(); render();
    closeOverlay(media);
  }
  media.addEventListener('click', (e) => {
    const tile = e.target.closest('[data-asset]');
    if (tile) {
      const id = Number(tile.dataset.asset);
      if (mediaFor.mode !== 'gallery') { choose([id]); return; }
      const at = mediaFor.picked.indexOf(id);
      if (at >= 0) mediaFor.picked.splice(at, 1); else if (mediaFor.picked.length < 6) mediaFor.picked.push(id);
      tile.classList.toggle('is-picked', mediaFor.picked.includes(id));
      tile.setAttribute('aria-pressed', String(mediaFor.picked.includes(id)));
      updatePicked();
    }
    if (e.target.closest('[data-media-done]')) choose(mediaFor.picked);
  });
  let qTimer = null;
  media.querySelector('[data-media-q]').addEventListener('input', () => { clearTimeout(qTimer); qTimer = setTimeout(loadLibrary, 250); });
  media.querySelector('[data-media-upload]').addEventListener('submit', async (e) => {
    e.preventDefault();
    const form = e.target;
    const err = media.querySelector('[data-media-error]');
    const file = form.elements.file.files[0];
    const fail = (text) => { err.textContent = text; err.hidden = false; };
    if (!file) { fail('فایل را انتخاب کنید.'); return; }
    if (mediaFor.kind === 'image' && !form.elements.alt.value.trim()) { fail('متن جایگزین لازم است: برای نابینایان و گوگل بنویسید در تصویر چه دیده می‌شود.'); form.elements.alt.focus(); return; }
    const sending = form.querySelector('button');
    sending.disabled = true;
    const data = new FormData(form);
    try {
      const r = await fetch('/marketing/journal/assets', { method: 'POST', body: data, headers: { 'X-CSRFToken': csrf(), Accept: 'application/json' } });
      const out = await r.json();
      if (!r.ok) { fail(out.error || 'بارگذاری نشد.'); return; }
      if (out.kind !== mediaFor.kind) { fail(mediaFor.kind === 'video' ? 'این فایل ویدیو نیست.' : 'این فایل تصویر نیست.'); return; }
      assets.set(out.id, out);
      form.reset();
      err.hidden = true;
      if (mediaFor.mode === 'gallery') { if (mediaFor.picked.length < 6) mediaFor.picked.push(out.id); updatePicked(); loadLibrary(); } else choose([out.id]);
    } catch (error) { fail('ارتباط برقرار نشد؛ دوباره امتحان کنید.'); } finally { sending.disabled = false; }
  });

  // ── cover ───────────────────────────────────────────────────────────────────────────────────────
  root.querySelector('[data-cover-file]')?.addEventListener('change', async (e) => {
    const file = e.target.files[0];
    const err = root.querySelector('[data-err="cover"]');
    const alt = root.querySelector('[data-f="cover_alt"]');
    const fail = (text) => { err.textContent = text; err.hidden = false; };
    e.target.value = '';
    if (!file) return;
    if (!alt.value.trim()) { fail('اول متن جایگزین تصویر را بنویسید، بعد تصویر را انتخاب کنید.'); alt.focus(); return; }
    const data = new FormData();
    data.append('file', file);
    data.append('alt', alt.value.trim());
    setState('در حال بارگذاری تصویر…');
    const r = await fetch(`/marketing/journal/${post.id}/cover`, { method: 'POST', body: data, headers: { 'X-CSRFToken': csrf(), Accept: 'application/json' } });
    const out = await r.json().catch(() => ({}));
    if (!r.ok) { fail(out.error || 'بارگذاری نشد.'); setState(''); return; }
    err.hidden = true;
    const holder = root.querySelector('[data-cover]');
    holder.innerHTML = `<img src="${esc(boot.site + out.cover)}" alt="${esc(out.cover_alt)}" data-cover-img>`;
    setState(`تصویر شاخص ذخیره شد ${clock()}`, 'ok');
    reloadPreview();
  });

  // ── side panel: tabs, SEO meters + snippet, checklist, revisions ────────────────────────────────
  function showPanel(name) {
    root.querySelectorAll('[data-panel-tab]').forEach((x) => x.setAttribute('aria-selected', String(x.dataset.panelTab === name)));
    root.querySelectorAll('[data-panel]').forEach((x) => { x.hidden = x.dataset.panel !== name; });
    try { localStorage.setItem('jed-panel', name); } catch (err) { /* private mode */ }
  }
  const f = (name) => root.querySelector(`[data-f="${name}"]`);
  function updateSeo() {
    root.querySelectorAll('[data-count]').forEach((el) => {
      const [low, high] = el.dataset.count.split('-').map(Number);
      const fallback = el.dataset.countFallback && !el.value.trim() ? root.querySelector(`#${el.dataset.countFallback}`) : null;
      const n = (fallback || el).value.trim().length;
      const tone = n === 0 ? '' : n < low ? 'short' : n > high ? 'long' : 'ok';
      const hint = root.querySelector(`[data-count-for="${el.id}"]`);
      if (hint) {
        const word = { short: 'کوتاه است', long: 'بلند است', ok: 'خوب', '': 'خالی' }[tone];
        hint.textContent = `${fallback ? 'از متن اصلی: ' : ''}${fa(n)} نویسه — ${word} (${fa(low)} تا ${fa(high)})`;
        hint.dataset.tone = tone;
      }
      const meter = root.querySelector(`[data-meter-for="${el.id}"]`);
      if (meter) { meter.dataset.tone = tone; meter.firstElementChild.style.width = `${Math.min(100, (n / high) * 100)}%`; }
    });
    const title = f('seo_title').value.trim() || f('title').value.trim();
    root.querySelector('[data-snippet-title]').textContent = `${title} | مجله‌ی صدرا آکو`;
    root.querySelector('[data-snippet-desc]').textContent = f('seo_description').value.trim() || f('excerpt').value.trim() || 'توضیحی نوشته نشده؛ گوگل تکه‌ای از متن را نشان می‌دهد.';
    root.querySelector('[data-snippet-url]').textContent = `${boot.site.replace(/^https?:\/\//, '')} › blog › ${f('slug').value.trim()}`;
  }
  function renderChecklist(items) {
    const missing = items.filter((x) => x.required && !x.ok).length;
    root.querySelector('[data-checklist]').innerHTML = items.map((x) => `<li class="${x.ok ? 'is-ok' : x.required ? 'is-missing' : 'is-soft'}">${x.ok ? icon('check') : icon('alert')}<span>${esc(x.label)}${x.required ? '' : ' <span class="t-caption">(پیشنهادی)</span>'}</span></li>`).join('');
    const tab = root.querySelector('[data-panel-tab="publish"]');
    tab.dataset.count = missing ? fa(missing) : '';
  }
  function renderRevisions(items) {
    const tpl = root.querySelector('#jed-restore');
    const out = root.querySelector('[data-revisions]');
    out.innerHTML = '';
    items.forEach((r, n) => {
      const li = document.createElement('li');
      li.className = r.autosave ? 'is-auto' : '';
      li.innerHTML = `<div><b>${esc(r.note)}</b><span class="t-caption">${esc(r.by)} · ${when(r.at)}</span></div>`;
      if (n > 0 && editable) {
        const form = tpl.content.firstElementChild.cloneNode(true);
        form.action = `/marketing/journal/${post.id}/do/restore`;
        form.elements.revision.value = r.id;
        li.appendChild(form);
      } else if (n === 0) li.insertAdjacentHTML('beforeend', '<span class="badge badge-outline">فعلی</span>');
      out.appendChild(li);
    });
  }
  function reloadPreview() {
    const frame = root.querySelector('[data-preview-frame]');
    frame.src = previewUrl;
    root.querySelector('[data-preview-open]').href = previewUrl;
  }

  root.querySelector('.jed-side').addEventListener('input', (e) => { if (e.target.matches('[data-f]')) { touch(); e.target.closest('.field')?.querySelector('[data-err]')?.setAttribute('hidden', ''); } });
  root.querySelector('.jed-side').addEventListener('change', (e) => { if (e.target.matches('select[data-f], input[type=checkbox][data-f]')) touch(); });
  ['title', 'excerpt'].forEach((name) => f(name).addEventListener('input', (e) => { grow(e.target); touch(); }));

  // ── save ────────────────────────────────────────────────────────────────────────────────────────
  function payload(auto) {
    const title = f('title').value;
    return {
      autosave: auto,
      meaningful: live && (title !== loaded.title || JSON.stringify(body) !== loaded.body),
      title,
      excerpt: f('excerpt').value,
      slug: f('slug').value.trim(),
      category: f('category').value,
      author: f('author').value,
      cover_alt: f('cover_alt').value,
      seo_title: f('seo_title').value,
      seo_description: f('seo_description').value,
      canonical_url: f('canonical_url').value.trim(),
      noindex: f('noindex').checked,
      tags: f('tags').value.split(/[,،]/).map((x) => x.trim()).filter(Boolean),
      body: body.map((b) => (b.t === 'list' ? { ...b, items: b.items.filter((x) => x.trim()) } : b)),
      ...linked,
    };
  }
  function showErrors(out) {
    const details = out.details || {};
    root.querySelectorAll('[data-err]').forEach((x) => { x.hidden = true; });
    root.querySelectorAll('.jed-block.is-error').forEach((x) => x.classList.remove('is-error'));
    const bodyErr = root.querySelector('[data-body-error]');
    bodyErr.hidden = true;
    let shown = false;
    Object.entries(details).forEach(([key, text]) => {
      const el = root.querySelector(`[data-err="${key}"]`);
      if (el) {
        el.textContent = text; el.hidden = false; shown = true;
        const panel = el.closest('[data-panel]');
        if (panel) showPanel(panel.dataset.panel);
      }
    });
    if (typeof details.body === 'string' && /^\d+/.test(details.body)) {
      const li = list.querySelector(`[data-i="${parseInt(details.body, 10)}"]`);
      if (li) {
        li.classList.add('is-error');
        const msg = li.querySelector('[data-block-error]');
        msg.textContent = out.error; msg.hidden = false;
        li.scrollIntoView({ block: 'center', behavior: 'smooth' });
        shown = true;
      }
    }
    if (!shown) { bodyErr.querySelector('span').textContent = out.error || 'ذخیره نشد.'; bodyErr.hidden = false; }
  }
  async function save(auto = false) {
    if (!editable) return false;
    if (saving) { await saving; if (version === savedVersion) return true; }
    const at = version;
    setState(auto ? 'ذخیره‌ی خودکار…' : 'در حال ذخیره…');
    saving = (async () => {
      try {
        const r = await fetch(`/marketing/journal/${post.id}/save`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf(), Accept: 'application/json' },
          body: JSON.stringify(payload(auto)),
        });
        const out = await r.json().catch(() => ({ error: 'پاسخ نامعتبر از سرور.' }));
        if (!r.ok) {
          setState(r.status === 401 ? out.error : 'ذخیره نشد — پیام خطا را ببینید', 'error');
          showErrors(out);
          return false;
        }
        savedVersion = at;
        showErrors({});
        root.querySelector('[data-body-error]').hidden = true;
        if (version === at) setState(`ذخیره شد ${clock()}${live ? ' — روی سایت' : ''}`, 'ok');
        renderChecklist(out.checklist);
        renderRevisions(out.revisions);
        root.querySelector('[data-reading]').textContent = fa(out.reading_minutes);
        previewUrl = out.preview_url;
        reloadPreview();
        return true;
      } catch (error) {
        setState('ارتباط برقرار نشد؛ دوباره ذخیره می‌شود', 'error');
        return false;
      }
    })();
    const ok = await saving;
    saving = null;
    return ok;
  }

  // workflow buttons save pending changes first (the confirm dialog, if any, has already been answered)
  root.addEventListener('submit', async (e) => {
    const form = e.target.closest('form[data-jed-action]');
    if (!form || !state.dirty() || !editable) return;
    e.preventDefault();
    if (await save()) form.submit();
  });

  if (editable && !live) state.timer = setInterval(() => { if (document.contains(root) && state.dirty() && !saving) save(true); }, AUTOSAVE_MS);

  render();
  renderLinked();
  renderChecklist(boot.checklist);
  renderRevisions(boot.revisions);
  updateSeo();
  [f('title'), f('excerpt')].forEach(grow);
  let panel = 'preview';
  try { panel = localStorage.getItem('jed-panel') || 'preview'; } catch (err) { /* private mode */ }
  showPanel(location.hash === '#panel-settings' ? 'settings' : panel);
}

// Leaving with unsaved changes: Ctrl+S saves; a boosted link or a reload asks first.
document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's' && active && document.contains(active.root)) {
    e.preventDefault();
    active.save();
  }
});
document.addEventListener('htmx:beforeRequest', (e) => {
  if (!active || !document.contains(active.root) || !active.dirty()) return;
  if (!window.confirm('تغییرهای ذخیره‌نشده دارید. بدون ذخیره خارج می‌شوید؟')) e.preventDefault();
});
window.addEventListener('beforeunload', (e) => {
  if (active && document.contains(active.root) && active.dirty()) e.preventDefault();
});
