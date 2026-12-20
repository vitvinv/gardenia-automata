/* Gardenia Automata — shared page script (cards page + plant pages).
   Plain script: reads window.GARDEN_I18N (set by the page template), applies
   data-i18n / data-i18n-href / data-i18n-aria, unlocks plant cards with the
   sticker code (PBKDF2, see scripts/site_codes.py) and fills the plant block.
   No network requests leave the page except the lazy 3D card module. */
(function () {
  'use strict';

  var LANG_KEY = 'garden_lang';
  var lang = 'en';
  try { lang = localStorage.getItem(LANG_KEY) || ''; } catch (e) {}
  if (lang !== 'en' && lang !== 'ru') lang = /^ru\b/i.test(navigator.language || '') ? 'ru' : 'en';

  var listeners = [];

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

    function mount3d(card) {
      if (card.__card3d) return;
      card.__card3d = true;
      var view = card.querySelector('[data-card-view]');
      var slug = card.getAttribute('data-slug');
      if (!view || !slug) return;
      import('/plant-card.js')
        .then(function (mod) { return mod.mount(view, '/' + slug + '/plant.glb'); })
        .catch(function () { card.classList.add('card--nogl'); });
    }

    function reveal(card, focus) {
      card.classList.add('is-open');
      var a = card.querySelector('.card__link');
      if (a) a.removeAttribute('inert');
      mount3d(card);
      if (focus && a) {
        setTimeout(function () { try { a.focus(); } catch (e) {} }, 80);
      }
    }

    for (var s = 0; s < items.length; s++) {
      var c = cardEl(items[s].slug);
      if (c && opened.indexOf(items[s].slug) !== -1) reveal(c, false);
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
        if (card) reveal(card, true);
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

  /* ── plant page: description, growth clip, day of the week ───────────── */

  var plantData = readJson('plant-data');
  if (plantData) initPlant(plantData);

  function initPlant(plant) {
    var video = document.getElementById('grow');
    var dayEl = document.querySelector('[data-grow-day]');
    var toggle = document.getElementById('grow-toggle');

    function cycleDay() {
      var m = /[?&]age=([^&]*)/.exec(window.location.search);
      if (m && m[1] !== '' && isFinite(Number(m[1]))) {
        return Math.min(6, Math.max(0, Math.round(Number(m[1]))));
      }
      return (new Date().getDay() + 6) % 7;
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
      if (dayEl) {
        var d = cycleDay();
        var days = (dict().days || '').split('|');
        dayEl.textContent = t('dayOf', { n: d + 1, day: days[d] || '' });
      }
    }

    if (video) {
      var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      video.muted = true;
      if (reduce) {
        video.removeAttribute('autoplay');
        try { video.pause(); } catch (e) {}
      } else {
        var p = video.play();
        if (p && p.catch) p.catch(function () {});
      }
      if (toggle) {
        var paintToggle = function () {
          var paused = video.paused;
          toggle.setAttribute('data-state', paused ? 'paused' : 'playing');
          toggle.setAttribute('aria-label', paused ? t('play') : t('pause'));
        };
        toggle.addEventListener('click', function () {
          if (video.paused) {
            var p2 = video.play();
            if (p2 && p2.catch) p2.catch(function () {});
          } else {
            video.pause();
          }
          paintToggle();
        });
        video.addEventListener('play', paintToggle);
        video.addEventListener('pause', paintToggle);
        paintToggle();
      }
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