// منوی موبایل و تعویض تصویر گالری کالا (بدون وابستگی خارجی)
(function () {
  // Progressive reveal and sticky-header polish; gracefully degrades without observer support.
  var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (!reduceMotion && 'IntersectionObserver' in window) {
    var revealTargets = document.querySelectorAll('main > section, main > article, main > .panel, main > .comments, main .grid > .card');
    revealTargets.forEach(function (el) { el.classList.add('js-reveal'); });
    var revealObserver = new IntersectionObserver(function (entries, observer) {
      entries.forEach(function (entry) { if (entry.isIntersecting) { entry.target.classList.add('is-visible'); observer.unobserve(entry.target); } });
    }, { threshold: 0.08, rootMargin: '0px 0px -35px 0px' });
    revealTargets.forEach(function (el) { revealObserver.observe(el); });
  }
  var header = document.querySelector('.topbar');
  function updateHeader() { if (header) header.classList.toggle('is-scrolled', window.scrollY > 8); }
  updateHeader(); window.addEventListener('scroll', updateHeader, { passive: true });

  // Back-to-top control: only becomes visible after a meaningful scroll.
  var backToTop = document.querySelector('.back-to-top');
  function updateBackToTop() {
    if (backToTop) backToTop.classList.toggle('is-visible', window.scrollY > 420);
  }
  updateBackToTop();
  window.addEventListener('scroll', updateBackToTop, { passive: true });
  if (backToTop) {
    backToTop.addEventListener('click', function () {
      window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
    });
  }

  var toggle = document.querySelector('.menu-toggle');
  var links = document.getElementById('nav-links');
  if (toggle && links) {
    toggle.addEventListener('click', function () {
      var open = links.classList.toggle('open');
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }
  // بستن منو با کلیک بیرون از آن یا کلید Escape
  function closeMenu() {
    if (links) { links.classList.remove('open'); }
    if (toggle) { toggle.setAttribute('aria-expanded', 'false'); }
  }
  document.addEventListener('click', function (e) {
    if (links && !links.contains(e.target) && (!toggle || !toggle.contains(e.target))) { closeMenu(); }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { closeMenu(); } });
  document.querySelectorAll('[data-thumb]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var main = document.getElementById('main-photo-img');
      if (main) { main.src = btn.getAttribute('data-thumb'); }
      document.querySelectorAll('.thumbs button').forEach(function (b) { b.classList.remove('active'); b.setAttribute('aria-pressed', 'false'); });
      btn.classList.add('active');
      btn.setAttribute('aria-pressed', 'true');
    });
  });

  // پیشنهاد زنده جستجو
  var input = document.querySelector('[data-suggest]');
  if (input) {
    var box = input.parentNode.querySelector('.suggest-box');
    var timer = null;
    input.addEventListener('input', function () {
      clearTimeout(timer);
      var q = input.value.trim();
      if (q.length < 2) { box.hidden = true; return; }
      timer = setTimeout(function () {
        fetch(input.getAttribute('data-suggest-url') + '?q=' + encodeURIComponent(q), { headers: { Accept: 'application/json' } })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            box.textContent = '';
            data.items.forEach(function (item) {
              var a = document.createElement('a');
              a.href = item.url;
              a.className = 'suggest-item';
              var name = document.createElement('span');
              name.textContent = item.name;
              var price = document.createElement('small');
              price.textContent = item.price.toLocaleString('fa-IR') + ' تومان';
              a.appendChild(name);
              a.appendChild(price);
              box.appendChild(a);
            });
            box.hidden = data.items.length === 0;
          })
          .catch(function () { box.hidden = true; });
      }, 220);
    });
    document.addEventListener('click', function (e) {
      if (!input.parentNode.contains(e.target)) { box.hidden = true; }
    });
  }

  // تأیید قبل از اقدام حساس (مثل حذف حساب) و دکمه چاپ؛ بدون کد inline برای سازگاری با CSP
  document.querySelectorAll('form[data-confirm]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!window.confirm(form.getAttribute('data-confirm'))) { e.preventDefault(); }
    });
  });
  document.querySelectorAll('[data-print]').forEach(function (btn) {
    btn.addEventListener('click', function () { window.print(); });
  });
})();
