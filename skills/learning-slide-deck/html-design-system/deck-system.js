/* =====================================================================
   LEARNING DECK MOTION SYSTEM runtime (v1.0, 2026-12-05)
   Works with any deck that has: .slide sections inside #deck-viewport,
   global goToSlide(i) / nextSlide() / prevSlide(), and the .active /
   .prev-out class convention. Adds no content; only motion & control.
   ===================================================================== */
(function () {
  var viewport = document.getElementById('deck-viewport');
  if (!viewport || window.__dsLoaded) return;
  window.__dsLoaded = true;
  var slides = Array.prototype.slice.call(viewport.querySelectorAll('.slide'));
  var MAX_STEP = 6;                       // cap: last block starts at 0.54 s

  /* ---- 1. Auto-choreography for slides without hand-placed .stagger ----
     Order = reading order: header -> each top-level block; a grid is split
     into its columns; a plain column stack is split into its cards.       */
  function isStack(el) {
    var c = el.className || '';
    if (typeof c !== 'string') return false;
    return /\bflex-col\b/.test(c) && !/\bbg-/.test(c) && el.children.length > 1;
  }
  function isGrid(el) {
    var c = el.className || '';
    return typeof c === 'string' && /\bgrid\b/.test(c) && !/\bmq\b/.test(c) && el.children.length > 1 && el.children.length <= 4;
  }
  function choreograph(slide) {
    if (slide.querySelector('.stagger') || slide.classList.contains('slide-hero')) return;
    var units = [];
    Array.prototype.forEach.call(slide.children, function (top) {
      if (isGrid(top)) {
        Array.prototype.forEach.call(top.children, function (col) {
          if (isStack(col)) Array.prototype.forEach.call(col.children, function (k) { units.push(k); });
          else units.push(col);
        });
      } else if (isStack(top)) {
        Array.prototype.forEach.call(top.children, function (k) { units.push(isGrid(k) ? k : k); });
      } else units.push(top);
    });
    units.forEach(function (el, i) {
      el.classList.add('ds-reveal');
      el.style.setProperty('--ds-i', Math.min(i, MAX_STEP));
    });
  }
  slides.forEach(choreograph);

  /* ---- 2. Hero slides: same pattern (header, title, cards, footer) ---- */
  slides.filter(function (s) { return s.classList.contains('slide-hero') && !s.querySelector('.stagger'); })
    .forEach(function (s) {
      Array.prototype.forEach.call(s.children, function (el, i) {
        el.classList.add('ds-reveal'); el.style.setProperty('--ds-i', Math.min(i, MAX_STEP));
      });
    });

  /* ---- 3. Lifecycle: inert off-screen slides, jump = no choreography ---- */
  function syncInert() {
    slides.forEach(function (s) {
      var on = s.classList.contains('active');
      if (on) { s.removeAttribute('inert'); s.removeAttribute('aria-hidden'); }
      else { s.setAttribute('inert', ''); s.setAttribute('aria-hidden', 'true'); }
    });
  }
  function activeIndex() { for (var i = 0; i < slides.length; i++) if (slides[i].classList.contains('active')) return i; return 0; }
  if (typeof window.goToSlide === 'function') {
    var orig = window.goToSlide;
    window.goToSlide = function (idx) {
      var from = activeIndex();
      var jump = Math.abs(idx - from) > 1;
      if (jump) viewport.classList.add('ds-jump');
      var r = orig.apply(this, arguments);
      syncInert(); checkMore();
      if (jump) { void viewport.offsetWidth; requestAnimationFrame(function () { requestAnimationFrame(function () { viewport.classList.remove('ds-jump'); }); }); }
      return r;
    };
    // nextSlide/prevSlide call goToSlide by name, so they pick up the wrapper.
  }
  syncInert();

  /* ---- 4. Scroll panels: fade the bottom edge while more content is below ---- */
  function checkMore(root) {
    var s = slides[activeIndex()];
    if (!s) return;
    Array.prototype.forEach.call(s.querySelectorAll('.overflow-y-auto'), function (p) {
      var more = p.scrollHeight - p.clientHeight - p.scrollTop > 6;
      p.classList.toggle('ds-more', more);
    });
  }
  viewport.addEventListener('scroll', function () { checkMore(); }, true);
  viewport.addEventListener('click', function () { setTimeout(checkMore, 30); }, true);
  window.addEventListener('load', function () { setTimeout(checkMore, 300); });

  /* ---- 5. Answer reveal: animate any element that stops being .hidden ---- */
  var mo = new MutationObserver(function (list) {
    list.forEach(function (m) {
      var el = m.target;
      if (m.attributeName === 'class' && m.oldValue && /\bhidden\b/.test(m.oldValue) && !el.classList.contains('hidden') && el.closest('.slide')) {
        el.classList.remove('ds-answer-in'); void el.offsetWidth; el.classList.add('ds-answer-in');
      }
    });
  });
  mo.observe(viewport, { subtree: true, attributes: true, attributeFilter: ['class'], attributeOldValue: true });

  /* ---- 6. Keyboard: presenter clickers, form-safe keys, blackout ---- */
  var black = document.createElement('div'); black.id = 'ds-blackout'; document.body.appendChild(black);
  black.addEventListener('click', function () { black.classList.remove('on'); });
  window.addEventListener('keydown', function (e) {
    var t = e.target, tag = (t && t.tagName) || '';
    var formish = /^(INPUT|SELECT|TEXTAREA)$/.test(tag) || (t && t.isContentEditable);
    // Arrow keys / Space inside a form control or on a focused button belong to that control.
    if (formish && /^(ArrowLeft|ArrowRight|ArrowUp|ArrowDown| |Home|End|g|G|o|O|f|F|b|B|\.)$/.test(e.key)) { e.stopPropagation(); return; }
    if (tag === 'BUTTON' && (e.key === ' ' || e.key === 'Enter')) { e.stopPropagation(); return; }
    if (black.classList.contains('on') && !/^(b|B|\.)$/.test(e.key)) { e.preventDefault(); e.stopPropagation(); black.classList.remove('on'); return; }
    if (e.key === 'PageDown') { e.preventDefault(); e.stopPropagation(); window.nextSlide && window.nextSlide(); }
    else if (e.key === 'PageUp') { e.preventDefault(); e.stopPropagation(); window.prevSlide && window.prevSlide(); }
    else if (e.key === 'b' || e.key === 'B' || e.key === '.') { e.stopPropagation(); black.classList.toggle('on'); }
  }, true);
})();
