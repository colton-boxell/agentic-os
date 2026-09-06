(function () {
  var input = document.getElementById('archive-search');
  var countEl = document.getElementById('archive-count');
  if (!input) return; // not on the archive page

  var items = document.querySelectorAll('.entry-list li');
  var groups = document.querySelectorAll('.month-group');

  function apply(query) {
    var q = query.trim().toLowerCase();
    var visible = 0;
    items.forEach(function (li) {
      var haystack = (li.dataset.search || '') + ' ' + (li.dataset.layer || '');
      var match = !q || haystack.indexOf(q) !== -1;
      // Filter with the `hidden` attribute only — never touch .reveal /
      // .is-visible, which belong to reveal.js's scroll-in animation and
      // must not be re-triggered by the filter's own class churn.
      li.hidden = !match;
      if (match) visible++;
    });
    groups.forEach(function (group) {
      group.hidden = group.querySelectorAll('li:not([hidden])').length === 0;
    });
    countEl.textContent = q ? visible + (visible === 1 ? ' brief' : ' briefs') : '';
  }

  var debounceTimer;
  input.addEventListener('input', function () {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(function () {
      apply(input.value);
    }, 120);
  });

  // Layer chips double as filter shortcuts on this page (elsewhere they're
  // plain navigation to /layer/<name>/).
  document.querySelectorAll('.layer-chips .layer-badge').forEach(function (chip) {
    chip.addEventListener('click', function (e) {
      e.preventDefault();
      input.value = chip.textContent.trim();
      apply(input.value);
      input.focus();
    });
  });

  input.hidden = false;
  countEl.hidden = false;
})();
