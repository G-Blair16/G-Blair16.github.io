function applyTheme(theme) {
  const dark = theme === 'dark';
  document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
  const icon = document.getElementById('t-icon');
  const label = document.getElementById('t-label');
  const btn = document.getElementById('toggle-btn');
  if (icon) icon.textContent = dark ? '☀️' : '🌙';
  if (label) label.textContent = dark ? 'Light' : 'Dark';
  if (btn) {
    btn.setAttribute('aria-pressed', String(dark));
    btn.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
  }
}

function toggleTheme() {
  const dark = document.documentElement.getAttribute('data-theme') === 'dark';
  const next = dark ? 'light' : 'dark';
  applyTheme(next);
  try { localStorage.setItem('gbm-theme', next); } catch (e) {}
}

(function () {
  // light mode is the default; a saved user preference overrides it
  let saved = null;
  try { saved = localStorage.getItem('gbm-theme'); } catch (e) {}
  applyTheme(saved === 'dark' ? 'dark' : 'light');
})();
