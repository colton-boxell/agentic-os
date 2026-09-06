document.documentElement.classList.add('js');

// Applied here (blocking, in <head>, before first paint) rather than in
// theme.js at end of body, so a stored preference never flashes the wrong
// theme on load. theme.js (loaded later) only wires up the toggle button.
try {
  var stored = localStorage.getItem('chinookTheme');
  if (stored === 'light' || stored === 'dark') {
    document.documentElement.setAttribute('data-theme', stored);
  }
} catch (e) {
  // Storage unavailable (private mode, disabled) — fall back to the
  // prefers-color-scheme CSS, no toggle persistence.
}
