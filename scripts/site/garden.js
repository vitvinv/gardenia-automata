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
    var btns = document.querySelectorAll('.lang button[data-lang]');
    for (var b = 0; b < btns.length; b++) {
      btns[b].setAttribute('aria-pressed', btns[b].getAttribute('data-lang') === lang ? 'true' : 'false');
    }
    for (var l = 0; l < listeners.length; l++) listeners[l](lang);
  }

  function setLang(next) {
    if (next !== 'en' && next !== 'ru') return;
    lang = next;
    try { localStorage.setItem(LANG_KEY, lang); } catch (e) {}
    apply();
  }

  var langWrap = document.querySelector('.lang');
  if (langWrap) {
    langWrap.addEventListener('click', function (e) {
      var b = e.target && e.target.closest ? e.target.closest('[data-lang]') : null;
      if (b) setLang(b.getAttribute('data-lang'));
    });
  }

  window.GardenSite = {
    lang: function () { return lang; },
    t: t,
    onChange: function (fn) { listeners.push(fn); try { fn(lang); } catch (e) {} },
    setLang: setLang
  };

  /* ── helpers ─────────────────────────────────────────────────────────── */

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
      card.classList.add('is-open');
      var a = card.querySelector('.card__link');
      if (a) {
        a.removeAttribute('inert');
        a.removeAttribute('tabindex');
        a.removeAttribute('aria-hidden');
      }
      if (opts && opts.scroll && card.scrollIntoView) {
        // the flip happens below the fold on tall screens: bring it into view
        card.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
      }
      if (opts && opts.focus && a) {
        setTimeout(function () { try { a.focus({ preventScroll: true }); } catch (e) {} }, reduceMotion ? 0 : 420);
      }
    }

    for (var s = 0; s < items.length; s++) {
      var c = cardEl(items[s].slug);
      if (c && opened.indexOf(items[s].slug) !== -1) reveal(c, null);
    }
    window.GardenSite.onChange(paintNames);

    if (!form || !input) return;

    input.addEventListener('input', function () {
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
        if (card) reveal(card, { scroll: true, focus: true });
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
    var dayEl = document.querySelector('[data-grow-day]');
    var toggle = document.getElementById('grow-toggle');
    var viewer = null;
    var currentDay = 0;

    // growth stages are Monday..Sunday (0..6). The loop always starts at the
    // sprout so "watch it grow" reads from the beginning; ?age=N picks another
    // starting stage.
    function startDay() {
      var m = /[?&]age=([^&]*)/.exec(window.location.search);
      if (m && m[1] !== '' && isFinite(Number(m[1]))) {
        return Math.min(6, Math.max(0, Math.round(Number(m[1]))));
      }
      return 0;
    }

    function paintDay() {
      if (dayEl) {
        var days = (dict().days || '').split('|');
        dayEl.textContent = t('dayOf', { n: currentDay + 1, day: days[currentDay] || '' });
      }
      if (toggle && viewer) {
        var playing = viewer.isPlaying();
        toggle.setAttribute('data-state', playing ? 'playing' : 'paused');
        toggle.setAttribute('aria-label', playing ? t('pause') : t('play'));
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

    currentDay = startDay();
    paintDay();

    if (stageHost && plant.stages && plant.stages.length) {
      import('/plant-view.js').then(function (mod) {
        return mod.mount(stageHost, {
          stages: plant.stages,
          instances: plant.instances || null,
          day: currentDay,
          autoplay: true,   // growth is the content; only the turntable spin respects reduced motion
          onChange: function (i) { currentDay = i; paintDay(); }
        });
      }).then(function (v) {
        viewer = v;
        paintDay();
        if (toggle) {
          toggle.addEventListener('click', function () {
            viewer.setPlaying(!viewer.isPlaying());
            paintDay();
          });
        }
      }).catch(function () {
        if (stageHost) stageHost.classList.add('grow3d__stage--failed');
        if (toggle) toggle.hidden = true;
      });
    } else if (toggle) {
      toggle.hidden = true;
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