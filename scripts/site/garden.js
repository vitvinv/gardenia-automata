/* Gardenia Automata — shared page script (cards page + plant pages).
   Plain script: reads window.GARDEN_I18N (set by the page template), applies
   data-i18n / data-i18n-href / data-i18n-aria / data-i18n-alt, unlocks plant
   cards with the sticker code (PBKDF2, see scripts/site_codes.py) and drives
   the plant page (description + 3D growth view). */
(function () {
  'use strict';

  var LANG_KEY = 'garden_lang';
  var lang = 'en';
  try { lang = localStorage.getItem(LANG_KEY) || ''; } catch (e) {}
  if (lang !== 'en' && lang !== 'ru') lang = /^ru\b/i.test(navigator.language || '') ? 'ru' : 'en';

  var listeners = [];
  var reduceMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);

  function dict(l) { return (window.GARDEN_I18N || {})[l || lang] || {}; }

  function t(key, vars) {
    var s = dict()[key];
    if (s === undefined) s = dict('en')[key];
    if (s === undefined) return '';
    if (vars) {
      for (var k in vars) {
        if (Object.prototype.hasOwnProperty.call(vars, k)) s = s.split('{' + k + '}').join(vars[k]);
      }
    }
    return s;
  }

  function apply() {
    document.documentElement.lang = lang;
    var nodes = document.querySelectorAll('[data-i18n]');
    for (var i = 0; i < nodes.length; i++) {
      var v = dict()[nodes[i].getAttribute('data-i18n')];
      if (v !== undefined) nodes[i].innerHTML = v;
    }
    var hrefs = document.querySelectorAll('[data-i18n-href]');
    for (var j = 0; j < hrefs.length; j++) {
      var hv = dict()[hrefs[j].getAttribute('data-i18n-href')];
      if (hv) hrefs[j].setAttribute('href', hv);
    }
    var arias = document.querySelectorAll('[data-i18n-aria]');
    for (var k = 0; k < arias.length; k++) {
      var av = dict()[arias[k].getAttribute('data-i18n-aria')];
      if (av) arias[k].setAttribute('aria-label', av);
    }
    var alts = document.querySelectorAll('[data-i18n-alt]');
    for (var a = 0; a < alts.length; a++) {
      var al = dict()[alts[a].getAttribute('data-i18n-alt')];
      if (al) alts[a].setAttribute('alt', al);
    }
    var globe = document.querySelector('.lang-globe');
    if (globe) {
      var gl = t('langSwitch');
      if (gl) { globe.setAttribute('aria-label', gl); globe.setAttribute('title', gl); }
    }
    for (var l = 0; l < listeners.length; l++) listeners[l](lang);
  }

  function setLang(next) {
    if (next !== 'en' && next !== 'ru') return;
    lang = next;
    try { localStorage.setItem(LANG_KEY, lang); } catch (e) {}
    apply();
  }

  var globeBtn = document.querySelector('.lang-globe');
  if (globeBtn) {
    globeBtn.addEventListener('click', function () {
      setLang(lang === 'en' ? 'ru' : 'en');
    });
  }

  window.GardenSite = {
    lang: function () { return lang; },
    t: t,
    onChange: function (fn) { listeners.push(fn); try { fn(lang); } catch (e) {} },
    setLang: setLang
  };

  /* ── helpers ─────────────────────────────────────────────────────────── */

  // the flower's week: 0 = Monday (sprout) ... 6 = Sunday (full bloom).
  // ?age=N overrides the clock, for checking any day.
  function calendarDay() {
    var m = /[?&]age=([^&]*)/.exec(window.location.search);
    if (m && m[1] !== '' && isFinite(Number(m[1]))) {
      return Math.min(6, Math.max(0, Math.round(Number(m[1]))));
    }
    return (new Date().getDay() + 6) % 7;
  }

  function readJson(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent); } catch (e) { return null; }
  }

  function hexToBytes(hex) {
    var out = new Uint8Array(hex.length / 2);
    for (var i = 0; i < out.length; i++) out[i] = parseInt(hex.substr(i * 2, 2), 16);
    return out;
  }

  function bytesToHex(buf) {
    var b = new Uint8Array(buf), s = '';
    for (var i = 0; i < b.length; i++) s += ('0' + b[i].toString(16)).slice(-2);
    return s;
  }

  function pbkdf2(code, saltHex, iter) {
    return window.crypto.subtle
      .importKey('raw', new TextEncoder().encode(code), 'PBKDF2', false, ['deriveBits'])
      .then(function (key) {
        return window.crypto.subtle.deriveBits(
          { name: 'PBKDF2', salt: hexToBytes(saltHex), iterations: iter || 200000, hash: 'SHA-256' },
          key, 64);
      })
      .then(bytesToHex);
  }

  /* ── cards page: sticker-code unlock ─────────────────────────────────── */

  var cardsData = readJson('cards-data');
  if (cardsData && window.crypto && window.crypto.subtle) initCards(cardsData);

  function initCards(items) {
    var OPEN_KEY = 'gardenia_opened';
    var form = document.getElementById('code-form');
    var input = document.getElementById('code');
    var status = document.getElementById('code-status');
    var submit = form ? form.querySelector('button[type="submit"]') : null;

    var opened = [];
    try { opened = JSON.parse(localStorage.getItem(OPEN_KEY) || '[]') || []; } catch (e) { opened = []; }
    if (!Array.isArray(opened)) opened = [];

    // ?reset=1 — testing helper: forget the opened cards (and drop the param
    // from the address bar) so the opening animation can be played again
    if (/[?&]reset(=1)?(&|$)/.test(window.location.search)) {
      opened = [];
      try { localStorage.removeItem(OPEN_KEY); } catch (e) {}
      if (window.history && window.history.replaceState) {
        try {
          window.history.replaceState(null, '', window.location.pathname + window.location.search
            .replace(/^\?reset(=1)?&?/, '?').replace(/&reset(=1)?/, '').replace(/\?$/, ''));
        } catch (e) {}
      }
    }

    var busy = false;

    function cardEl(slug) { return document.querySelector('.card[data-slug="' + slug + '"]'); }

    function note(msg, kind) {
      if (!status) return;
      status.textContent = msg || '';
      status.className = 'form-status' + (kind ? ' is-' + kind : '');
    }

    function paintNames() {
      var names = document.querySelectorAll('.card[data-slug] [data-card-name]');
      for (var i = 0; i < names.length; i++) {
        var v = names[i].getAttribute('data-' + lang);
        if (v) names[i].textContent = v;
      }
    }

    function reveal(card, opts) {
      var a = card.querySelector('.card__link');
      if (a) {
        a.removeAttribute('inert');
        a.removeAttribute('tabindex');
        a.removeAttribute('aria-hidden');
      }
      var animate = !!(opts && opts.animate);
      if (opts && opts.scroll && card.scrollIntoView) {
        // the card flies to the middle of the screen: jump there at once (a
        // smooth scroll would still be moving while we measure its rect)
        card.scrollIntoView({ behavior: (animate || reduceMotion) ? 'auto' : 'smooth', block: 'center' });
      }
      if (!animate) {
        card.classList.add('is-open');
        if (opts && opts.focus && a) {
          setTimeout(function () { try { a.focus({ preventScroll: true }); } catch (e) {} }, reduceMotion ? 0 : 420);
        }
        return;
      }
      // the same idea as v-e-v.org's card reveal: pick the card up → turn it
      // over → let it lie back. It lifts to the centre of the screen in its
      // cover (the sticker photo), turns over to the plant in full bloom
      // (plant-7), stays there long enough to look at it, then lands back in
      // the grid where today's growth stage takes over.
      var slug = card.getAttribute('data-slug');
      var img = card.querySelector('.card__plant');
      if (img) img.src = '/cards/' + slug + '-plant-7.webp';
      setTimeout(function () {
        var r = card.getBoundingClientRect();
        var vw = window.innerWidth, vh = window.innerHeight;
        var s = Math.min(vw * 0.86 / r.width, vh * 0.64 / r.height, 2.4);
        card.style.setProperty('--lift-x', Math.round(vw / 2 - (r.left + r.width / 2)) + 'px');
        card.style.setProperty('--lift-y', Math.round(vh / 2 - (r.top + r.height / 2)) + 'px');
        card.style.setProperty('--lift-s', s.toFixed(3));
        card.classList.add('is-lifting');
        setTimeout(function () {
          card.classList.add('is-open');
          setTimeout(function () {
            if (img) img.src = '/cards/' + slug + '-plant-' + todayStage + '.webp';
            card.classList.remove('is-lifting');
            setTimeout(function () {
              card.style.removeProperty('--lift-x');
              card.style.removeProperty('--lift-y');
              card.style.removeProperty('--lift-s');
            }, 480);
            if (opts && opts.focus && a) { try { a.focus({ preventScroll: true }); } catch (e) {} }
          }, 600 + 1900);
        }, 420 + 300);
      }, 60);
    }

    for (var s = 0; s < items.length; s++) {
      var c = cardEl(items[s].slug);
      if (c && opened.indexOf(items[s].slug) !== -1) reveal(c, null);
    }
    window.GardenSite.onChange(paintNames);

    // the opened card shows the plant as it is today (Monday sprout .. Sunday
    // full bloom), not always the full-bloom picture baked into the markup
    var todayStage = calendarDay() + 1;
    var plantImgs = document.querySelectorAll('.card[data-slug] .card__plant');
    for (var pi = 0; pi < plantImgs.length; pi++) {
      var cslug = plantImgs[pi].closest('.card').getAttribute('data-slug');
      plantImgs[pi].src = '/cards/' + cslug + '-plant-' + todayStage + '.webp';
    }

    if (!form || !input) return;

    // the dash is part of the field: "6682" becomes "6682-" by itself and the
    // caret moves past it, so nobody has to type it
    var lastLen = 0;
    input.addEventListener('input', function () {
      var raw = input.value;
      var pos = typeof input.selectionStart === 'number' ? input.selectionStart : raw.length;
      var digitsBefore = raw.slice(0, pos).replace(/\D+/g, '').length;
      var digits = raw.replace(/\D+/g, '').slice(0, 8);
      var deleting = raw.length < lastLen;
      var out;
      if (digits.length > 4) out = digits.slice(0, 4) + '-' + digits.slice(4);
      else if (digits.length === 4 && !deleting) out = digits + '-';
      else out = digits;
      lastLen = out.length;
      if (out !== raw) {
        input.value = out;
        var caret = digitsBefore + (digitsBefore >= 4 && out.length > digitsBefore ? 1 : 0);
        if (caret > out.length) caret = out.length;
        try { input.setSelectionRange(caret, caret); } catch (e) {}
      }
      input.removeAttribute('aria-invalid');
      if (status && status.classList.contains('is-error')) note('');
    });

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      if (busy) return;
      var code = (input.value || '').replace(/\D+/g, '');
      input.removeAttribute('aria-invalid');
      if (code.length !== 8) return fail(t('errCode'));

      busy = true;
      if (submit) submit.setAttribute('aria-busy', 'true');

      var chain = Promise.resolve(null);
      items.forEach(function (item) {
        chain = chain.then(function (hit) {
          if (hit) return hit;
          return pbkdf2(code, item.salt, item.iter).then(function (h) {
            return h === item.hash ? item : null;
          });
        });
      });

      chain.then(function (hit) {
        busy = false;
        if (submit) submit.removeAttribute('aria-busy');
        if (!hit) return fail(t('errCode'));
        input.value = '';
        if (opened.indexOf(hit.slug) === -1) {
          opened.push(hit.slug);
          try { localStorage.setItem(OPEN_KEY, JSON.stringify(opened)); } catch (e) {}
        }
        var card = cardEl(hit.slug);
        if (card) reveal(card, { scroll: true, focus: true, animate: !card.classList.contains('is-open') });
        var nm = (hit.name && (hit.name[lang] || hit.name.en)) || hit.slug;
        note(t('opened', { name: nm }), 'ok');
      }).catch(function () {
        busy = false;
        if (submit) submit.removeAttribute('aria-busy');
        fail(t('errCode'));
      });
    });

    function fail(msg) {
      input.setAttribute('aria-invalid', 'true');
      note(msg, 'error');
      try { input.focus(); } catch (e) {}
    }
  }

  /* ── plant page: description + 3D growth view ────────────────────────── */

  var plantData = readJson('plant-data');
  if (plantData) initPlant(plantData);

  function initPlant(plant) {
    var stageHost = document.querySelector('[data-grow-stage]');
    var weekEl = document.querySelector('[data-week]') || document.querySelector('.week');

    // the flower's week: Monday = stage 1 (sprout) ... Sunday = stage 7 (full
    // bloom); the page shows the stage for the day the visitor came
    var currentDay = calendarDay();

    function paintDay() {
      if (!weekEl) return;
      var days = weekEl.querySelectorAll('.week__day');
      for (var i = 0; i < days.length; i++) {
        var on = i === currentDay;
        days[i].classList.toggle('is-today', on);
        if (on) days[i].setAttribute('aria-current', 'true');
        else days[i].removeAttribute('aria-current');
      }
    }

    function paint() {
      var nm = document.querySelector('[data-plant-name]');
      if (nm) nm.textContent = plant.name[lang] || plant.name.en;
      var ds = document.querySelector('[data-plant-desc]');
      if (ds) ds.textContent = plant.desc[lang] || plant.desc.en;
      var wk = document.querySelector('[data-plant-wiki]');
      if (wk) {
        var w = plant.wiki[lang] || plant.wiki.en;
        wk.setAttribute('href', w.url);
        wk.setAttribute('hreflang', lang);
        wk.setAttribute('lang', lang);
        wk.innerHTML = w.label + ' <span aria-hidden="true">\u2197</span>';
      }
      paintDay();
    }

    paintDay();

    if (stageHost && plant.stages && plant.stages.length) {
      import('/plant-view.js').then(function (mod) {
        return mod.mount(stageHost, {
          stages: plant.stages,
          instances: plant.instances || null,
          day: currentDay
        });
      }).catch(function () {
        if (stageHost) stageHost.classList.add('grow3d__stage--failed');
      });
    }

    window.GardenSite.onChange(paint);
  }

  /* ── print page ──────────────────────────────────────────────────────── */

  var printBtn = document.getElementById('print-btn');
  if (printBtn) {
    printBtn.addEventListener('click', function () { window.print(); });
  }

  /* first paint: i18n + every registered listener (card names, plant block) */
  apply();
})();