(function () {
  var header = document.querySelector('.masthead');
  if (!header) return;

  function setHeaderHeight() {
    document.documentElement.style.setProperty('--header-h', header.offsetHeight + 'px');
  }

  setHeaderHeight();
  window.addEventListener('resize', setHeaderHeight);
  if (window.ResizeObserver) {
    new ResizeObserver(setHeaderHeight).observe(header);
  }
})();
