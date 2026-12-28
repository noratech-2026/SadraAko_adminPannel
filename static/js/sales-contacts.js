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
  const city = root.querySelector('#filter-city');
  const province = root.querySelector('#filter-province');
  const owner = root.querySelector('#filter-owner');
  const unique = values => [...new Set(values)].sort((a, b) => a.localeCompare(b, 'fa'));
  function locations(select, options) {
    const before = select.value;
    select.length = 1;
    for (const name of unique(options)) select.add(new Option(name || 'نامشخص', name || '?'));
    select.value = before;
    if (select.selectedIndex < 0) select.selectedIndex = 0;
  }
  function cities() {
    const available = rows.filter(row => !province.value || (row.dataset.province || '?') === province.value);
    locations(city, available.map(row => row.dataset.city));
  }
  locations(province, rows.map(row => row.dataset.province));
  cities();
  for (const name of unique(rows.map(row => row.dataset.owner).filter(Boolean))) {
    if (![...owner.options].some(opt => opt.value === 'member:' + name)) owner.add(new Option(name, 'member:' + name));
  }
  function searchText(row) {
    return normalize([...row.cells].slice(0, 4).map(td => td.textContent).join(' ') + row.dataset.owner);
  }
  province.addEventListener('change', () => { cities(); filter(); });
  for (const select of [city, owner]) select.addEventListener('change', filter);
  root.querySelector('#clear-filters').addEventListener('click', () => {
    query.value = city.value = province.value = owner.value = '';
    cities();
    filter();
  });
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
      form.closest('tr').dataset.owner = result.assignee;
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
      const data = row.dataset;
      const assigned = data.owner ? 'member:' + data.owner : 'none';
      row.hidden = Boolean((term && !searchText(row).includes(term)) ||
        (owner.value && assigned !== owner.value) ||
        (province.value && (data.province || '?') !== province.value) ||
        (city.value && (data.city || '?') !== city.value));
      if (!row.hidden) count++;
    }
    root.querySelector('#contact-count').textContent = count.toLocaleString('fa-IR');
    root.querySelector('#contact-empty').hidden = count > 0;
  }
  query.addEventListener('input', filter);
  filter();
})();
