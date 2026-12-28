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
  const rows = Array.from(root.querySelectorAll('tbody tr'), row => [row, normalize(row.textContent)]);
  function filter() {
    const term = normalize(query.value);
    let count = 0;
    for (const [row, text] of rows) {
      row.hidden = !text.includes(term);
      if (!row.hidden) count++;
    }
    root.querySelector('#contact-count').textContent = count.toLocaleString('fa-IR');
    root.querySelector('#contact-empty').hidden = count > 0;
  }
  query.addEventListener('input', filter);
  filter();
})();
