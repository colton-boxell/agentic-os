(function () {
  var diveRoot = document.getElementById('dive');
  if (!diveRoot) return;
  diveRoot.hidden = false;

  var track = document.getElementById('dive-track');
  var stations = Array.from(document.querySelectorAll('.station'));
  var tmIndex = document.getElementById('tm-index');
  var tmFill = document.getElementById('tm-fill');
  var tmLayer = document.getElementById('tm-layer');
  var n = stations.length;

  function resize() {
    track.style.height = (n * 1.35 * window.innerHeight) + 'px';
  }
  window.addEventListener('resize', resize);
  resize();

  function diveProgress() {
    var total = track.offsetHeight - window.innerHeight;
    if (total <= 0) return 0;
    var rect = track.getBoundingClientRect();
    var scrolled = -rect.top;
    return Math.min(1, Math.max(0, scrolled / total));
  }

  var lastStationIdx = -1;
  function updateStations(progress) {
    var raw = progress * (n - 1);
    var idx = Math.round(raw);
    stations.forEach(function (el, i) {
      var d = Math.abs(raw - i);
      var opacity = Math.max(0, 1 - d / 0.62);
      el.style.opacity = opacity.toFixed(3);
      el.style.setProperty('--reveal', opacity.toFixed(3));
      el.style.transform = 'translateY(' + ((raw - i) * 36) + 'px)';
      var active = opacity > 0.05;
      el.style.pointerEvents = active ? 'auto' : 'none';
      el.setAttribute('aria-hidden', active ? 'false' : 'true');
      var card = el.querySelector('.station-card');
      if (card) card.tabIndex = active ? 0 : -1;
    });
    tmIndex.textContent = String(idx + 1).padStart(2, '0');
    tmFill.style.height = (progress * 100).toFixed(1) + '%';
    var layerEl = stations[idx] ? stations[idx].querySelector('.layer-chip') : null;
    var layer = layerEl && layerEl.textContent ? layerEl.textContent.trim() : '';
    tmLayer.textContent = layer;
    if (idx !== lastStationIdx) lastStationIdx = idx;
  }

  var reducedMotionMQ = window.matchMedia('(prefers-reduced-motion: reduce)');
  var pfCanvas = document.getElementById('pf-canvas');
  var pfFallback = document.getElementById('pf-fallback');
  function setFieldHidden(hidden) {
    if (pfCanvas) pfCanvas.style.opacity = hidden ? '0' : '';
    if (pfFallback) pfFallback.style.opacity = hidden ? '0' : '';
  }

  var loopResetPending = false;
  function loopBackToStart() {
    loopResetPending = true;
    var doReset = function () {
      var top = track.getBoundingClientRect().top + window.scrollY;
      window.scrollTo(0, top);
      lastStationIdx = -1;
      updateStations(0);
    };
    if (reducedMotionMQ.matches) { doReset(); loopResetPending = false; return; }
    setFieldHidden(true);
    setTimeout(function () {
      doReset();
      setTimeout(function () { setFieldHidden(false); loopResetPending = false; }, 140);
    }, 520);
  }
  function loopToEnd() {
    loopResetPending = true;
    var doReset = function () {
      var total = track.offsetHeight - window.innerHeight;
      var top = track.getBoundingClientRect().top + window.scrollY;
      window.scrollTo(0, top + total);
      lastStationIdx = -1;
      updateStations(1);
    };
    if (reducedMotionMQ.matches) { doReset(); loopResetPending = false; return; }
    setFieldHidden(true);
    setTimeout(function () {
      doReset();
      setTimeout(function () { setFieldHidden(false); loopResetPending = false; }, 140);
    }, 520);
  }

  var lastScrollY = window.scrollY;
  var hasLeftStart = false;
  window.addEventListener('scroll', function () {
    var rawDelta = window.scrollY - lastScrollY;
    lastScrollY = window.scrollY;
    if (loopResetPending) return;
    var progress = diveProgress();
    updateStations(progress);
    if (progress > 0.01) hasLeftStart = true;
    if (progress >= 0.995) {
      loopBackToStart();
    } else if (progress <= 0.005 && rawDelta < 0 && hasLeftStart) {
      loopToEnd();
    }
  }, { passive: true });

  updateStations(diveProgress());
})();
