(() => {
  const root = document.querySelector('#sales-directory');
  if (!root || root.dataset.bound) return;
  root.dataset.bound = '1';
  root.addEventListener('click', event => {
    const link = event.target.closest('a[data-check-phone]');
    if (!link) return;
    const number = link.querySelector('bdi').textContent;
    if (!window.confirm(`${link.dataset.checkPhone}\nشماره‌گیر با شماره ${number} باز شود؟`)) {
      event.preventDefault();
    }
  });
  const query = root.querySelector('#contact-query');
  const normalize = s => s.replace(/[۰-۹٠-٩]/g, d => d.charCodeAt(0) & 15)
    .replace(/ي/g, 'ی').replace(/ك/g, 'ک').replace(/[\s\u200c-]/g, '');
  const rows = Array.from(root.querySelectorAll('tbody tr'));
  function searchText(row) {
    const owner = row.querySelector('select')?.value || row.querySelector('.assignment-name')?.textContent || 'بدون مسئول';
    return normalize([...row.cells].slice(0, 3).map(td => td.textContent).join(' ') + owner);
  }
  root.addEventListener('change', async event => {
    const select = event.target.closest('.assignment-form select');
    if (!select) return;
    const form = select.form;
    const previous = form.elements.previous;
    const output = form.querySelector('output');
    const body = new FormData(form);
    select.disabled = true;
    output.textContent = 'ذخیره…';
    try {
      const response = await fetch(form.action, {method:'POST', body, mode:'same-origin', redirect:'error'});
      const result = await response.json();
      if (!response.ok || typeof result.assignee !== 'string') {
        select.value = previous.value;
        output.textContent = result.error || 'ذخیره نشد';
        return;
      }
      previous.value = select.value = result.assignee;
      output.textContent = 'ذخیره شد';
      filter();
    } catch {
      select.value = previous.value;
      output.textContent = 'ذخیره تأیید نشد. صفحه را تازه کنید.';
    } finally {
      select.disabled = false;
    }
  });
  function filter() {
    const term = normalize(query.value);
    let count = 0;
    for (const row of rows) {
      row.hidden = !searchText(row).includes(term);
      if (!row.hidden) count++;
    }
    root.querySelector('#contact-count').textContent = count.toLocaleString('fa-IR');
    root.querySelector('#contact-empty').hidden = count > 0;
  }
  query.addEventListener('input', filter);
  filter();
})();
