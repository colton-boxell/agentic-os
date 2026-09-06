(function () {
  var btn = document.getElementById('theme-toggle');
  if (!btn) return;

  function current() {
    var explicit = document.documentElement.getAttribute('data-theme');
    if (explicit) return explicit;
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }

  function label(theme) {
    // Button announces the theme a click would switch *to*.
    return theme === 'dark' ? 'Light mode' : 'Dark mode';
  }

  function render() {
    btn.textContent = label(current());
  }

  btn.addEventListener('click', function () {
    var next = current() === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try {
      localStorage.setItem('chinookTheme', next);
    } catch (e) {
      // No persistence available — theme still applies for this load.
    }
    render();
  });

  render();
  // Rendered hidden in markup so a JS-off visitor never sees a dead
  // control — un-hide only once this script actually runs.
  btn.hidden = false;
})();
