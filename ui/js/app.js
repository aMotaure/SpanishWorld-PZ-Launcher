/* SpanishWorld PZ Launcher - interfaz.
   Seguridad: los datos externos SOLO se pintan con textContent (h()); innerHTML solo recibe
   iconos constantes de icons.js. Sin manejadores inline (CSP script-src 'self'). */
'use strict';
(function () {
  const $ = (id) => document.getElementById(id);
  const q = new URLSearchParams(location.search);
  const S = { data: null, lang: 'es', view: 'home', progress: null, repair: null, support: null, ram: null,
    pollP: 0, pollR: 0, zombie: null, galleryTimer: 0, busy: false, dismissedNotice: null, modSort: 'top', modState: 'all', communitySection: 'ranking', wikiPage: 'intro' };

  /* ---------- utilidades ---------- */
  function t(key, vars) {
    const pack = window.I18N[S.lang] || window.I18N.es;
    let s = pack[key] || window.I18N.es[key] || key;
    if (vars) for (const k of Object.keys(vars)) s = s.split('{' + k + '}').join(String(vars[k]));
    return s;
  }
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    if (props) {
      for (const [k, v] of Object.entries(props)) {
        if (v === null || v === undefined || v === false) continue;
        if (k === 'class') el.className = v;
        else if (k === 'text') el.textContent = String(v);
        else if (k === 'on') for (const [ev, fn] of Object.entries(v)) el.addEventListener(ev, fn);
        else el.setAttribute(k, v === true ? '' : String(v));
      }
    }
    for (const kid of kids.flat()) {
      if (kid === null || kid === undefined || kid === false) continue;
      el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
    }
    return el;
  }
  const ico = (name, cls) => { const s = h('span', { class: 'i ' + (cls || '') }); s.innerHTML = window.ICON(name); return s; };
  function toast(msg, kind) {
    const el = $('toast');
    el.textContent = msg; el.className = 'toast ' + (kind || ''); el.hidden = false;
    clearTimeout(toast.t); toast.t = setTimeout(() => { el.hidden = true; }, 3800);
  }

  /* ---------- API (pywebview o simulador) ---------- */
  let apiObj = null;
  function api() {
    if (apiObj) return Promise.resolve(apiObj);
    return new Promise((resolve) => {
      const done = () => { apiObj = (window.pywebview && window.pywebview.api) || window.MOCK_API; resolve(apiObj); };
      if (window.pywebview && window.pywebview.api) return done();
      window.addEventListener('pywebviewready', done, { once: true });
      setTimeout(() => { if (!apiObj) done(); }, location.protocol === 'file:' ? 900 : 4000);
    });
  }
  async function call(name, ...args) {
    try { const a = await api(); return await a[name](...args); } catch (e) { return { ok: false, error: t('err.generic') }; }
  }
  async function refresh() {
    const d = await call('get_state');
    if (d && !d.error) S.data = d;
    return S.data;
  }

  /* ---------- piezas comunes ---------- */
  function panel(cls, icon, title, sub, ...body) {
    return h('section', { class: 'panel ' + (cls || '') },
      h('header', { class: 'panel__head' },
        ico(icon, 'panel__ico'),
        h('div', { class: 'panel__titles' }, h('h2', { text: title }), sub ? h('p', { text: sub }) : null),
        h('span', { class: 'panel__slash', 'aria-hidden': 'true', text: '////' })),
      h('div', { class: 'panel__body' }, ...body));
  }
  function hexButton(label, icon, onClick, opts) {
    opts = opts || {};
    const b = h('button', { class: 'hexbtn ' + (opts.small ? 'hexbtn--small' : ''), type: 'button',
      disabled: opts.disabled || null, on: { click(e) { window.FX.sfx.action(); onClick(e); } } },
      h('span', { class: 'hexbtn__label' }, ico(icon), h('b', { text: label })));
    return b;
  }
  function ghostButton(label, icon, onClick, cls) {
    return h('button', { class: 'ghostbtn ' + (cls || ''), type: 'button', on: { click(e) { window.FX.sfx.action(); onClick(e); } } }, ico(icon), h('span', { text: label }));
  }

  /* ---------- barra superior y navegacion ---------- */
  const TABS = [['home', 'home'], ['install', 'download'], ['repair', 'wrench'], ['server', 'globe'], ['community', 'globe'], ['wiki', 'file'], ['account', 'user'], ['support', 'headset']];
  function renderChrome() {
    const tabs = $('tabs'); tabs.replaceChildren();
    for (const [key, icon] of TABS) {
      if (key === 'community' && !(S.data && S.data.community_available && S.data.suggestions_available)) continue;
      tabs.append(h('button', { class: 'tab' + (S.view === key ? ' is-active' : ''), type: 'button', 'data-view': key,
        on: { click: () => { window.FX.sfx.blop(); navigate(key); } } }, ico(icon), h('span', { text: t('nav.' + key) })));
    }
    for (const b of $('lang').querySelectorAll('button')) b.classList.toggle('is-on', b.dataset.lang === S.lang);
    const mb = $('btn-music'); mb.innerHTML = window.ICON(window.FX.music.muted ? 'mute' : 'music');
    mb.title = t(window.FX.music.muted ? 'music.off' : 'music.on');
    $('btn-min').innerHTML = window.ICON('minus'); $('btn-min').title = t('win.min');
    $('btn-close').innerHTML = window.ICON('close'); $('btn-close').title = t('win.close');
    renderSocials();
  }
  function renderSocials() {
    const box = $('socials'); box.replaceChildren();
    const links = (S.data && S.data.links) || {};
    for (const net of ['discord', 'youtube', 'instagram', 'tiktok']) {
      const url = links[net]; if (!url) continue;
      box.append(h('button', { class: 'social social--' + net, type: 'button', title: net[0].toUpperCase() + net.slice(1),
        on: { click: () => call('open_url', url) } },
        h('img', { src: 'assets/social/bubble_' + net + '.png', alt: '' }),
        h('img', { class: 'social__glow', src: 'assets/social/glow_' + net + '.png', alt: '' })));
    }
  }
  function navigate(view) {
    if (!TABS.some(([k]) => k === view)) view = 'home';
    S.view = view;
    clearInterval(S.galleryTimer);
    render();
    if (view === 'server') refreshServerNow();
    if (view === 'community') loadCommunity();
  }

  async function loadCommunity() {
    if (!S.avatarPreparing) { S.avatarPreparing = true; call('avatar_prepare'); }
    if (S.communitySection === 'map') { render(); return; }
    if (S.communitySection === 'ranking') S.ranking = await call('community_ranking');
    else if (S.communitySection === 'profile') S.profile = await call('community_profile', '');
    else if (S.communitySection === 'rules') S.rules = await call('community_rules');
    else await loadSuggestions(false);
    render();
  }

  const COM_HEAD = { ranking: ['assets/com_clasificacion.webp', 'community.ranking'], profile: ['assets/com_ficha.webp', 'community.profile'],
    rules: ['assets/com_normas.webp', 'community.rules'], suggestions: ['assets/com_sugerencias.webp', 'community.suggestions'] };
  const MEDALS = ['assets/com_medalla_oro.webp', 'assets/com_medalla_plata.webp', 'assets/com_medalla_bronce.webp'];
  function comHead(section) {
    const [src, key] = COM_HEAD[section] || COM_HEAD.suggestions;
    return h('div', { class: 'com-head' }, h('img', { src, alt: '' }), h('h2', { text: t(key) }));
  }
  function comEmpty(text) { return h('div', { class: 'com-empty' }, h('img', { src: 'assets/com_vacio.webp', alt: '' }), h('p', { class: 'note', text })); }

  function communityNav() {
    const items = [['map','community.map'], ['ranking','community.ranking'], ['profile','community.profile'], ['rules','community.rules'], ['suggestions','community.suggestions']];
    return h('nav', { class: 'community__nav' }, items.map(([key,label]) => h('button', { type: 'button', class: S.communitySection === key ? 'is-on' : '', text: t(label), on: { click: () => { window.FX.sfx.blop(); S.communitySection = key; loadCommunity(); } } })));
  }

  async function openPlayer(name) {
    S.communitySection = 'profile';
    S.profile = null;
    render();
    S.profile = await call('community_profile', name);
    render();
  }

  function viewRanking() {
    const data = S.ranking;
    if (!data || data.error) return h('p', { class: 'note', text: t(data && data.error ? 'mods.' + data.error : 'mods.loading') });
    const boards = data.categorias || {};
    const keys = Object.keys(boards);
    if (!keys.length) return comEmpty(t('community.empty'));
    const key = keys.includes(S.rankKey) ? S.rankKey : keys[0];
    const board = boards[key], top = board.top || [];
    const me = ((S.data.account || {}).username || '').toLowerCase();
    const max = Math.max(1, ...top.map((row) => row.valor));
    const attrs = (row, cls) => ({ class: cls + (row.jugador.toLowerCase() === me ? ' is-me' : ''), tabindex: '0', role: 'button', title: t('rank.open'),
      on: { click: () => openPlayer(row.jugador), keydown: (e) => { if (e.key === 'Enter') openPlayer(row.jugador); } } });
    const chips = h('nav', { class: 'rank-tabs' }, keys.map((k) => h('button', { type: 'button', class: k === key ? 'is-on' : '', text: t('rank.' + k),
      on: { click: () => { S.rankKey = k; render(); } } })));
    const podium = h('ol', { class: 'rank-podium' }, top.slice(0, 3).map((row, i) => h('li', attrs(row, 'p' + (i + 1)),
      MEDALS[i] ? h('img', { src: MEDALS[i], alt: '#' + (i + 1) }) : h('b', { text: i + 1 }),
      h('span', { text: row.jugador }), h('em', { text: num(row.valor) }))));
    const bar = (value) => { const u = h('u'); u.style.width = Math.max(2, Math.round(100 * value / max)) + '%'; return u; };
    const list = h('ol', { class: 'rank-rows' }, top.slice(3).map((row) => h('li', attrs(row, ''),
      h('b', { text: row.posicion }), h('span', { text: row.jugador }),
      h('i', {}, bar(row.valor)),
      h('em', { text: num(row.valor) }))));
    const you = h('p', { class: 'rank-you', text: (board.yo ? t('rank.you', { pos: board.yo.posicion, value: num(board.yo.valor) }) : t('rank.notYet')) });
    return h('div', { class: 'rank' }, data.temporada ? h('p', { class: 'rank-season' }, h('span', { text: data.temporada })) : null, chips, you, podium, list);
  }

  const SKILL_GROUPS = {
    combat: ['Axe', 'Blunt', 'SmallBlunt', 'LongBlade', 'SmallBlade', 'Spear', 'Maintenance'],
    firearm: ['Aiming', 'Reloading'],
    physical: ['Fitness', 'Strength', 'Sprinting', 'Lightfoot', 'Nimble', 'Sneak', 'Swimming'],
    crafting: ['Woodwork', 'Cooking', 'Electricity', 'Mechanics', 'MetalWelding', 'Tailoring', 'Blacksmith', 'Carving', 'Glassmaking', 'FlintKnapping', 'Masonry', 'Pottery'],
    farming: ['Farming', 'Husbandry', 'Butchering'],
    survival: ['Doctor', 'Fishing', 'Trapping', 'PlantScavenging', 'Tracking']
  };

  function skillList(perks) {
    if (Array.isArray(perks)) return perks.filter((x) => x && x.id).map((x) => [x.id, Number(x.lvl) || 0]);
    return Object.entries(perks || {}).map(([k, v]) => [k, Number(v) || 0]);
  }
  const skillName = (id) => t('skill.' + id) === 'skill.' + id ? id : t('skill.' + id);

  function radar(levels) {
    const keys = Object.keys(SKILL_GROUPS);
    const ns = 'http://www.w3.org/2000/svg';
    const node = (tag, attrs) => { const el = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v); return el; };
    const svg = node('svg', { viewBox: '0 0 380 250', class: 'radar' });
    const point = (i, r) => [190 + Math.sin(i * 2 * Math.PI / keys.length) * r, 125 - Math.cos(i * 2 * Math.PI / keys.length) * r];
    for (const r of [22, 44, 66, 88]) svg.append(node('polygon', { class: 'radar__ring', points: keys.map((_, i) => point(i, r).join(',')).join(' ') }));
    keys.forEach((_, i) => { const [x, y] = point(i, 88); svg.append(node('line', { class: 'radar__ring', x1: 190, y1: 125, x2: x, y2: y })); });
    const total = (key) => SKILL_GROUPS[key].reduce((sum, id) => sum + (levels.get(id) || 0), 0);
    svg.append(node('polygon', { class: 'radar__shape', points: keys.map((key, i) => point(i, Math.max(3, Math.min(1, total(key) / (SKILL_GROUPS[key].length * 10)) * 88)).join(',')).join(' ') }));
    keys.forEach((key, i) => {
      const [x, y] = point(i, 104);
      const anchor = x > 200 ? 'start' : x < 180 ? 'end' : 'middle';
      const label = node('text', { x, y, class: 'radar__label', 'text-anchor': anchor });
      label.textContent = t('skill.group.' + key);
      const sum = node('text', { x, y: y + 12, class: 'radar__sum', 'text-anchor': anchor });
      sum.textContent = total(key) + ' / ' + SKILL_GROUPS[key].length * 10;
      svg.append(label, sum);
    });
    return svg;
  }

  const POSES = ['quieto', 'saludar', 'militar', 'aplaudir', 'sentado'];
  const PROFESSIONS = {
    unemployed: 'unemployed', occultist: 'occultist', fireofficer: 'fireofficer', policeofficer: 'policeofficer', parkranger: 'parkranger',
    constructionworker: 'constructionworker', securityguard: 'securityguard', carpenter: 'carpenter', burglar: 'burglar',
    chef: 'chef', repairman: 'repairman', farmer: 'farmer', fisherman: 'fisherman', doctor: 'doctor', veteran: 'veteran',
    nurse: 'nurse', lumberjack: 'lumberjack', fitnessinstructor: 'fitnessinstructor', burgerflipper: 'burgerflipper',
    electrician: 'electrician', engineer: 'engineer', metalworker: 'metalworker', mechanics: 'mechanics'
  };

  function professionName(value) {
    if (!value || /^(?:null|undefined)$/i.test(String(value).trim())) return '';
    const raw = String(value).replace(/^UI_prof_/i, '').replace(/^prof_/i, '').replace(/^Base\./i, '');
    const id = raw.replace(/[\s_-]/g, '').toLowerCase();
    if (PROFESSIONS[id]) return t('prof.' + PROFESSIONS[id]);
    if (!/^(?:UI_prof_|prof_)/i.test(String(value))) return String(value);
    return raw.replace(/[_-]+/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/\b\w/g, (c) => c.toUpperCase());
  }
  const profileText = (value) => { if (value == null || value === false || value === 0) return ''; var s = String(value).trim(); return /^(?:null|undefined|none|0)$/i.test(s) || !s ? '' : s; };

  /* El lienzo se conserva entre repintados: el contexto WebGL y el giro no se pierden. */
  function avatarStage(f) {
    if (!S.av) {
      const canvas = h('canvas', { class: 'av__canvas' });
      const note = h('p', { class: 'av__note' });
      const poses = h('div', { class: 'av__poses' });
      const hint = h('span', { class: 'av__hint' });
      const identity = h('div', { class: 'av__identity' });
      const tools = h('div', { class: 'av__tools' });
      S.av = { canvas, note, poses, hint, identity, tools, view: window.Avatar.mount(canvas), key: '', player: '', pose: 'quieto', auto: false, back: false };
      S.av.box = h('section', { class: 'av' }, canvas, note, h('div', { class: 'av__bar' }, poses, tools, hint));
    }
    const av = S.av;
    const player = f.jugador;
    const meta = [profileText(f.titulo), professionName(f.profesion), profileText(f.faccion)].filter(Boolean).join(' · ');
    var idKids = [h('h3', { text: player })];
    if (meta) idKids.push(h('p', { text: meta }));
    var desc = profileText(f.descripcion);
    if (desc) idKids.push(h('span', { text: desc }));
    av.identity.replaceChildren.apply(av.identity, idKids);
    av.hint.textContent = t('av.hint');
    const refreshControls = () => {
      av.poses.replaceChildren(...POSES.map((p) => h('button', { type: 'button', class: av.pose === p ? 'is-active' : '', text: t('av.pose.' + p),
        on: { click: () => { if (av.view) { av.view.play(p); av.pose = p; refreshControls(); } } } })));
      av.tools.replaceChildren(
        h('button', { type: 'button', class: av.auto ? 'is-active' : '', text: t('av.auto'), on: { click: () => { av.auto = !av.auto; if (av.view) av.view.setAuto(av.auto); refreshControls(); } } }),
        h('button', { type: 'button', class: av.back ? 'is-active' : '', text: t(av.back ? 'av.front' : 'av.back'), on: { click: () => { av.back = !av.back; if (av.view) av.view.setBack(av.back); refreshControls(); } } }));
    };
    if (av.view) av.view.view.onPose = (pose) => { av.pose = pose; refreshControls(); };
    refreshControls();
    av.player = player;
    if (av.key !== player) loadAvatar(player);
    setTimeout(() => { if (av.view && av.canvas.isConnected) { av.view.draw(); av.view.start(); } }, 0);
    return av.box;
  }

  async function loadAvatar(player) {
    const av = S.av;
    if (!av.view) { av.note.textContent = t('av.error'); return; }
    av.key = player;
    av.note.textContent = t('av.loading');
    const scene = await call('avatar_scene', player);
    if (av.key !== player) return;
    if (!scene || !scene.ok) {
      av.note.textContent = t(scene && scene.error === 'sin_ropa' ? 'av.none' : 'av.error');
      await av.view.load({ parts: [] });
      av.key = '';
      return;
    }
    await av.view.load(scene);
    av.note.textContent = scene.missing && scene.missing.length ? t('av.missing', { list: scene.missing.slice(0, 4).join(', ') }) : '';
  }

  function dossier(f) {
    if (f.parcial) {
      return h('div', { class: 'dos dos--parcial' }, h('p', { class: 'note', text: t('profile.partial') }),
        window.Avatar ? h('div', { class: 'dos__hero' }, avatarStage(f)) : null);
    }
    const levels = new Map(skillList(f.perks));
    const known = new Set(Object.values(SKILL_GROUPS).flat());
    const others = [...levels.keys()].filter((id) => !known.has(id) && levels.get(id) > 0);
    const totalLevels = [...levels.values()].reduce((a, b) => a + b, 0);
    const maxed = [...levels.values()].filter((v) => v >= 10).length;
    const stat = (key, value) => {
      const pos = (f.puestos || {})[key];
      return h('div', { class: 'dos__stat' }, h('span', { text: t('rank.' + key) }), h('b', { text: value === undefined ? '—' : value }),
        h('em', { text: pos ? t('dos.pos', { pos: pos.posicion, total: pos.total }) : t('dos.noData') }));
    };
    const row = (id) => {
      const level = levels.get(id) || 0;
      const fill = h('i'); fill.style.width = (level * 10) + '%';
      return h('div', { class: level ? '' : 'is-zero' }, h('span', { text: skillName(id) }), h('u', {}, fill), h('b', { text: level }));
    };
    const group = (key, ids) => h('section', { class: 'dos__group' }, h('h4', { text: t('skill.group.' + key) }),
      h('div', { class: 'dos__bars' }, ids.map(row)));
    const block = (title, ...content) => h('section', { class: 'dos__block' }, h('h4', { text: title }), ...content);
    const chips = (list) => list && list.length ? h('div', { class: 'dos__chips' }, list.map((x) => h('span', { text: x }))) : h('p', { class: 'note', text: t('dos.later') });
    const stage = window.Avatar ? avatarStage(f) : null;
    return h('div', { class: 'dos' },
      stage ? S.av.identity : null,
      h('div', { class: 'dos__hero dos__hero--tres' },
        h('div', { class: 'dos__col' },
          h('div', { class: 'dos__stats' }, ['zombis', 'horas_sobrevividas', 'muertes', 'distancia_km', 'tiempo_jugado_horas'].map((k) => stat(k, f[k])))),
        stage || h('div'),
        h('div', { class: 'dos__col' },
          block(t('dos.profile'), radar(levels), h('p', { class: 'dos__sumline', text: t('dos.totals', { levels: totalLevels, maxed }) })),
          block(t('dos.weapon'), f.arma_favorita ? h('div', { class: 'dos__weapon' }, weaponIcon(f.arma_favorita.icono), h('p', { text: t('dos.weaponLine', { name: f.arma_favorita.nombre, kills: f.arma_favorita.bajas }) })) : h('p', { class: 'note', text: t('dos.later') })),
          h('div', { class: 'dos__more' }, [['dos.traits', f.rasgos], ['dos.clothes', f.ropa]].map(([key, list]) =>
            h('button', { type: 'button', class: 'ghostbtn dos__morebtn', disabled: !(list && list.length), on: { click: () => { window.FX.sfx.action(); chipsWindow(f.jugador, t(key), list); } } },
              h('span', { text: t(key) }), h('b', { text: (list || []).length })))))),
      block(t('dos.skills'), h('div', { class: 'dos__groups' }, Object.entries(SKILL_GROUPS).map(([key, ids]) => group(key, ids)),
        others.length ? group('other', others) : null)));
  }

  function chipsWindow(player, title, list) {
    const box = h('div', { class: 'chipwin', role: 'dialog', 'aria-modal': 'true' });
    const close = () => {
      document.removeEventListener('keydown', onKey);
      box.classList.add('is-closing');
      setTimeout(() => box.remove(), 180);
    };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    const chips = list.map((x, i) => { const c = h('span', { text: x }); c.style.animationDelay = Math.min(i * 22, 500) + 'ms'; return c; });
    box.append(h('div', { class: 'chipwin__card' },
      h('header', {}, h('div', {}, h('h3', { text: title }), h('p', { text: player })),
        h('button', { type: 'button', class: 'chipwin__x', 'aria-label': t('vp.close'), text: '×', on: { click: close } })),
      h('div', { class: 'chipwin__list' }, chips)));
    box.addEventListener('click', (e) => { if (e.target === box) close(); });
    document.addEventListener('keydown', onKey);
    document.body.append(box);
  }

  function weaponIcon(icon) {
    if (!icon) return null;
    const img = h('img', { alt: '' });
    if (!icon.box) { img.src = icon.src; return img; }
    const page = new Image();
    page.onload = () => {
      const [x, y, w, hh] = icon.box;
      const canvas = document.createElement('canvas');
      canvas.width = w; canvas.height = hh;
      canvas.getContext('2d').drawImage(page, x, y, w, hh, 0, 0, w, hh);
      img.src = canvas.toDataURL();
    };
    page.src = icon.src;
    return img;
  }

  function viewProfile() {
    const own = (S.data.account || {}).username || '';
    const data = S.profile;
    const input = h('input', { class: 'field__input', maxlength: '48', placeholder: t('community.searchHint'), value: (data && data.ficha && data.ficha.jugador) || own });
    const search = async (name) => { S.profile = await call('community_profile', name); render(); };
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') search(input.value.trim()); });
    input.setAttribute('list', 'sw-players');
    input.addEventListener('focus', () => input.select());
    input.addEventListener('change', () => { if ((S.players || []).includes(input.value)) search(input.value); });
    const players = h('datalist', { id: 'sw-players' }, (S.players || []).map((n) => h('option', { value: n })));
    if (!S.players) {
      S.players = [];
      call('community_ranking').then((r) => {
        const names = new Set();
        Object.values((r && r.categorias) || {}).forEach((c) => (c.top || []).forEach((x) => names.add(x.jugador)));
        if (!names.size) { S.players = null; return; }
        S.players = [...names].sort((a, b) => a.localeCompare(b));
        players.replaceChildren(...S.players.map((n) => h('option', { value: n })));
      });
    }
    const mine = data && !data.propia ? ghostButton(t('season.myProfile'), 'user', () => search('')) : null;
    const clothes = data && data.propia ? ghostButton(t(data.ropa_visible === false ? 'profile.clothesShow' : 'profile.clothesHide'), 'user', async () => { await call('community_clothes_visibility', data.ropa_visible === false); if (S.av) S.av.key = ''; search(''); }) : null;
    const body = data && data.ficha ? dossier(data.ficha) : comEmpty(data && data.error ? t('profile.' + data.error) : t('mods.loading'));
    return h('div', {}, h('div', { class: 'com-bar' }, h('div', { class: 'field__box' }, input, players), ghostButton(t('community.search'), 'user', () => search(input.value.trim())), mine, clothes), body);
  }

  function viewRules() {
    const text = window.RULES_ES;
    const box = h('div', { class: 'rules' }); let list = null;
    for (const raw of text.split(/\r?\n/)) {
      const line = raw.trim(); if (!line) { list = null; continue; }
      if (/^#{1,3}\s+/.test(line)) { list = null; box.append(h('h3', { text: line.replace(/^#{1,3}\s+/, '') })); }
      else if (/^[-*]\s+/.test(line)) { if (!list) { list = h('ul'); box.append(list); } list.append(h('li', { text: line.replace(/^[-*]\s+/, '') })); }
      else { list = null; box.append(h('p', { text: line })); }
    }
    return h('div', { class: 'board board--rules' }, box);
  }

  const PLACES = [["Asakusa", 0.5364, 0.6497], ["Base del centro comercial", 0.6794, 0.0739], ["Base militar", 0.453, 0.6114], ["Big Bear Lake", 0.2881, 0.5265], ["Búnker Serenity", 0.2336, 0.5219], ["Cathaya Valley", 0.3684, 0.7188], ["Crossroads", 0.5843, 0.4503], ["DawnTown", 0.1566, 0.4616], ["Floatopia", 0.232, 0.3078], ["Fort Waterfront", 0.5178, 0.6155], ["Greenleaf", 0.3308, 0.5867], ["IrisEyot", 0.2334, 0.6299], ["Louisville", 0.646, 0.1283], ["Mansión Riverside", 0.4249, 0.3386], ["Maplewood", 0.4138, 0.4747], ["March Ridge", 0.5058, 0.7115], ["Mount Crow", 0.6768, 0.5703], ["Muldraugh", 0.5359, 0.5441], ["Nettle Township", 0.344, 0.5237], ["Over the River", 0.6761, 0.385], ["Prisión TWD", 0.6086, 0.5294], ["Raven Creek", 0.2539, 0.9006], ["Riverside", 0.3205, 0.2985], ["Rosewood", 0.4056, 0.6473], ["Savannah", 0.7674, 0.4598], ["West Point", 0.5809, 0.3823]];

  function viewMap() {
    const img = h('img', { class: 'srvmap__img', src: 'assets/mapa_servidor.webp', alt: t('community.map'), draggable: 'false' });
    const box = h('div', { class: 'srvmap' }, img);
    let zoom = 1, drag = null;
    const setZoom = (next, cx, cy) => {
      next = Math.min(6, Math.max(1, next));
      const x = cx === undefined ? box.clientWidth / 2 : cx, y = cy === undefined ? box.clientHeight / 2 : cy;
      const fx = (box.scrollLeft + x) / zoom, fy = (box.scrollTop + y) / zoom;
      zoom = next; img.style.width = (100 * zoom) + '%';
      box.scrollLeft = fx * zoom - x; box.scrollTop = fy * zoom - y;
    };
    box.addEventListener('wheel', (e) => { e.preventDefault(); const r = box.getBoundingClientRect(); setZoom(zoom * (e.deltaY < 0 ? 1.25 : 0.8), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
    box.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY, box.scrollLeft, box.scrollTop]; box.setPointerCapture(e.pointerId); });
    box.addEventListener('pointermove', (e) => { if (drag) { box.scrollLeft = drag[2] - (e.clientX - drag[0]); box.scrollTop = drag[3] - (e.clientY - drag[1]); } });
    box.addEventListener('pointerup', () => { drag = null; });
    const fill = () => {
      if (!box.clientHeight || !img.naturalHeight) return;
      setZoom(Math.max(1, box.clientHeight / (box.clientWidth * img.naturalHeight / img.naturalWidth)));
      box.scrollLeft = (img.clientWidth - box.clientWidth) * 0.42;
    };
    img.addEventListener('load', () => requestAnimationFrame(fill));
    if (img.complete) requestAnimationFrame(fill);
    const go = h('select', { class: 'srvmap__go', 'aria-label': t('map.go') }, h('option', { value: '', text: t('map.go') }),
      PLACES.map(([name], i) => h('option', { value: String(i), text: name })));
    go.addEventListener('change', () => {
      const place = PLACES[Number(go.value)]; if (!go.value || !place) return;
      setZoom(4);
      box.scrollLeft = place[1] * img.clientWidth - box.clientWidth / 2;
      box.scrollTop = place[2] * img.clientHeight - box.clientHeight / 2;
    });
    return h('div', { class: 'srvmap-wrap' }, go, box, h('div', { class: 'srvmap__tools' },
      h('button', { type: 'button', text: '+', on: { click: () => setZoom(zoom * 1.4) } }),
      h('button', { type: 'button', text: '−', on: { click: () => setZoom(zoom / 1.4) } })),
      h('p', { class: 'note', text: t('community.mapHint') }));
  }

  function viewCommunity() {
    let body = S.communitySection === 'map' ? viewMap() : S.communitySection === 'ranking' ? viewRanking() : S.communitySection === 'profile' ? viewProfile() : S.communitySection === 'rules' ? viewRules() : viewSuggestions();
    return h('div', { class: 'community' }, communityNav(), h('div', { class: 'community__main' },
      S.communitySection === 'map' || S.communitySection === 'profile' ? null : comHead(S.communitySection), h('div', { class: 'community__body community__body--' + S.communitySection }, body)));
  }

  async function loadSuggestions(andRender = true) { S.suggestions = await call('suggestions_list'); if (andRender) render(); }
  function viewSuggestions() {
    const data = S.suggestions;
    const url = h('input', { class: 'field__input', maxlength: '240', placeholder: t('mods.url') });
    const propose = hexButton(t('mods.propose'), 'download', async () => {
      const me = (data && data.yo) || {};
      if (data && !me.puede) { toast(t('mods.hours', { have: Math.floor(me.horas || 0), need: me.min_horas || 50 }), 'bad'); return; }
      const val = url.value.trim();
      if (!/^(?:\d+|https:\/\/steamcommunity\.com\/(?:sharedfiles|workshop)\/filedetails\/\?id=\d+(?:&\S*)?)$/.test(val)) { toast(t('mods.badUrl'), 'bad'); return; }
      const r = await call('suggestions_propose', val);
      if (r && r.ok) { toast(t('mods.sent'), 'ok'); url.value = ''; loadSuggestions(); return; }
      const why = r && (r.error || r.result);
      const key = 'mods.err.' + why;
      toast(why && window.I18N.es[key] ? t(key) : t('mods.error') + (why ? ' (' + why + ')' : ''), 'bad');
    }, { small: true });
    if (!data) return h('div', { class: 'mods' }, panel('', 'globe', t('mods.title'), t('mods.sub'), h('p', { class: 'note', text: t('mods.loading') })));
    if (data.error) return h('div', { class: 'mods' }, panel('', 'globe', t('mods.title'), t('mods.sub'), h('p', { class: 'note', text: t('mods.' + data.error) })));
    const yo = data.yo || {};
    const notice = localStorage.getItem('sw-mods-notice') ? null : h('div', { class: 'mods__notice' }, h('span', { text: t('mods.privacy') }), h('button', { type: 'button', text: '×', on: { click: (e) => { localStorage.setItem('sw-mods-notice', '1'); e.currentTarget.parentNode.remove(); } } }));
    const visible = (data.mods || []).filter((m) => S.modState === 'all' || m.estado === S.modState).slice().sort((a,b) => S.modSort === 'new' ? b.id-a.id : (b.a_favor-b.en_contra)-(a.a_favor-a.en_contra));
    const filters = h('div', { class: 'mods__filters' },
      h('button', { type: 'button', text: t('mods.top'), on: { click: () => { S.modSort='top'; render(); } } }),
      h('button', { type: 'button', text: t('mods.new'), on: { click: () => { S.modSort='new'; render(); } } }),
      h('select', { on: { change: (e) => { S.modState=e.target.value; render(); } } }, ['all','pendiente','estudio','aceptado','rechazado'].map((x) => h('option', { value:x, selected:x===S.modState }, t('mods.state.'+x)))));
    const cards = visible.map((m) => h('article', { class: 'modcard' },
      m.preview_data ? h('img', { class: 'modcard__img', src: m.preview_data, alt: '' }) : h('div', { class: 'modcard__img modcard__img--empty' }),
      h('div', { class: 'modcard__body' }, h('div', { class: 'modcard__top' }, h('h3', { class: 'modcard__link', title: t('vp.page'), text: m.titulo, on: { click: () => call('open_workshop', m.url) } }), h('span', { class: 'modstate modstate--' + m.estado, text: t('mods.state.' + m.estado) })),
        h('p', { class: 'modcard__meta', text: t('mods.meta', { subs: m.subs || 0, author: m.autor || '—' }) }),
        m.ya_instalado ? h('b', { class: 'modcard__installed', text: t('mods.installed') }) : null,
        m.motivo ? h('p', { class: 'modcard__reason', text: m.motivo }) : null,
        h('div', { class: 'modcard__actions' },
          h('button', { type: 'button', text: '▲ ' + m.a_favor, disabled: !yo.puede, on: { click: async () => { await call('suggestions_vote', m.id, m.mi_voto === 1 ? 0 : 1); loadSuggestions(); } } }),
          h('button', { type: 'button', text: '▼ ' + m.en_contra, disabled: !yo.puede, on: { click: async () => { await call('suggestions_vote', m.id, m.mi_voto === -1 ? 0 : -1); loadSuggestions(); } } }),
          h('details', {}, h('summary', { text: t('mods.comments', { n: m.n_comentarios }) }), h('div', { class: 'modcomments' },
            (m.comentarios || []).map((c) => h('p', {}, h('b', { text: c.autor + ': ' }), h('span', { text: c.texto }),
              yo.staff ? h('button', { type: 'button', text: '×', title: t('mods.deleteComment'), on: { click: async () => { await call('suggestions_delete', null, c.id); loadSuggestions(); } } }) : null)),
            yo.puede ? (() => { const input = h('input', { maxlength: '300', placeholder: t('mods.comment') }); return h('div', { class: 'modcomments__form' }, input,
              h('button', { type: 'button', text: t('mods.send'), on: { click: async () => { await call('suggestions_comment', m.id, input.value); loadSuggestions(); } } })); })() : null)),
          yo.staff ? (() => { const sel=h('select', {}, ['pendiente','estudio','aceptado','rechazado'].map((x) => h('option', { value: x, selected: x === m.estado }, t('mods.state.' + x)))); const reason=h('input', { maxlength:'300', value:m.motivo || '', placeholder:t('mods.reason') }); return h('span', { class:'modcard__staff' }, sel, reason, h('button', { type:'button', text:t('mods.saveState'), on:{ click:async()=>{ await call('suggestions_state',m.id,sel.value,reason.value); loadSuggestions(); } } })); })() : null,
          yo.staff ? h('button', { type: 'button', text: t('mods.delete'), on: { click: async () => { await call('suggestions_delete', m.id, null); loadSuggestions(); } } }) : null))));
    return h('div', { class: 'mods' }, notice, panel('p-mods', 'globe', t('mods.title'), t('mods.sub'),
      !yo.puede ? h('p', { class: 'mods__hours', text: t('mods.hours', { have: Math.floor(yo.horas), need: yo.min_horas }) }) : null,
      h('div', { class: 'mods__propose' }, url, propose), filters, h('div', { class: 'mods__grid' }, cards.length ? cards : comEmpty(t('community.empty')))));
  }

  /* ---------- INICIO ---------- */
  function pcPanel(d) {
    const sys = d.system || {};
    const cpu = sys.cpu_cores ? sys.cpu + ' (' + t('pc.cores', { c: sys.cpu_cores, t: sys.cpu_threads }) + ')' : sys.cpu;
    const rows = [
      ['cpu', t('pc.cpu'), cpu, true],
      ['gpu', t('pc.gpu'), sys.gpu + (sys.vram_gb ? ' (' + sys.vram_gb + ' GB)' : ''), true],
      ['ram', t('pc.ram'), sys.ram_gb + ' GB', !d.ram.low_ram],
      ['windows', t('pc.os'), sys.os, true],
      ['disk', t('pc.disk'), sys.disk_free_gb ? t('pc.free', { f: sys.disk_free_gb, t: sys.disk_total_gb }) : '—', (sys.disk_free_gb || 99) >= 5]
    ];
    const table = h('div', { class: 'spec' }, rows.map(([icon, label, value, ok]) =>
      h('div', { class: 'spec__row' }, ico(icon, 'spec__ico'), h('span', { class: 'spec__label', text: label }),
        h('span', { class: 'spec__value', title: value, text: value }), ico(ok ? 'checkCircle' : 'alert', ok ? 'spec__ok' : 'spec__warn'))));
    const low = d.ram.low_ram;
    const seal = h('div', { class: 'seal' + (low ? ' seal--warn' : '') }, ico(low ? 'alert' : 'checkCircle', 'seal__ico'),
      h('strong', { text: t(low ? 'pc.low' : 'pc.ready') }), h('p', { text: t(low ? 'pc.lowTxt' : 'pc.readyTxt') }));
    return panel('p-pc', 'cpu', t('pc.title'), t('pc.sub'), h('div', { class: 'pc' }, table, seal));
  }
  function accountForm(d, big) {
    const acc = d.account || {};
    const user = h('input', { class: 'field__input', type: 'text', maxlength: '32', autocomplete: 'off', spellcheck: 'false',
      placeholder: t('acc.userPh'), value: acc.username || '' });
    const pass = h('input', { class: 'field__input', type: 'password', maxlength: '128', autocomplete: 'off',
      placeholder: acc.has_password ? t('acc.passKeep') : t('acc.passPh') });
    const eye = h('button', { class: 'field__eye', type: 'button', title: t('acc.show') });
    eye.innerHTML = window.ICON('eye');
    eye.addEventListener('click', () => {
      const show = pass.type === 'password'; pass.type = show ? 'text' : 'password';
      eye.innerHTML = window.ICON(show ? 'eyeoff' : 'eye'); eye.title = t(show ? 'acc.hide' : 'acc.show');
    });
    const first = !acc.has_password;
    const pass2 = first && big ? h('input', { class: 'field__input', type: 'password', maxlength: '128', autocomplete: 'off', placeholder: t('acc.pass2Ph') }) : null;
    const remember = h('input', { type: 'checkbox', class: 'check__box' });
    remember.checked = acc.remember !== false;
    const save = h('button', { class: 'smallbtn', type: 'button', text: t('acc.save'), on: { click: async () => {
      if (pass2 && pass.value !== pass2.value) { pass2.closest('.field').classList.add('field--bad'); toast(t('acc.mismatch'), 'bad'); return; }
      save.disabled = true;
      const r = await call('save_account', user.value.trim(), pass.value, remember.checked);
      save.disabled = false; pass.value = '';
      if (r && r.ok) {
        toast(t('acc.saved'), 'ok'); await refresh();
        S.data.account_check = await call('check_account'); render();
      } else toast((r && r.error) || t('err.generic'), 'bad');
    } } });
    const pressEnter = (e) => { if (e.key === 'Enter') save.click(); };
    user.addEventListener('keydown', pressEnter); pass.addEventListener('keydown', pressEnter);
    return h('div', { class: 'acc' + (big ? ' acc--big' : '') },
      h('label', { class: 'field' }, h('span', { class: 'field__label', text: t('acc.user') }),
        h('span', { class: 'field__box' }, ico('user', 'field__ico'), user)),
      h('label', { class: 'field' }, h('span', { class: 'field__label', text: t('acc.pass') }),
        h('span', { class: 'field__box' }, ico('lock', 'field__ico'), pass, eye)),
      pass2 ? h('label', { class: 'field' }, h('span', { class: 'field__label', text: t('acc.pass2') }),
        h('span', { class: 'field__box' }, ico('lock', 'field__ico'), pass2)) : null,
      d.account_check ? h('div', { class: 'acc__status acc__status--' + d.account_check.result,
        text: t(d.account_check.result === 'ok' ? 'acc.correct' : d.account_check.result === 'bad_password' ? 'acc.badPassword' : 'acc.noUser') }) : null,
      h('div', { class: 'acc__foot' },
        h('label', { class: 'check' }, remember, h('span', { class: 'check__mark' }), h('span', { text: t('acc.remember') })),
        h('span', { class: 'acc__local' }, ico('shield'), h('em', { text: t('acc.local') })),
        save));
  }
  function serverChip(d) {
    const s = d.server || {};
    if (s.verified === false) return h('div', { class: 'srv srv--fake' }, ico('alert'), h('span', { text: t('srv.fake') }));
    const online = s.online === true;
    const known = typeof s.state === 'string';
    const restart = restartLabel(s.next_restart_at);
    return h('div', { class: 'srv' },
      h('span', { class: 'srv__dot' + (online ? ' is-on' : '') }),
      h('span', { class: 'srv__txt', text: known ? t('st.' + s.state) + (s.players !== null && s.players !== undefined ? ' · ' + t('srv.players', { p: s.players, m: s.max_players }) : '') : online ? t('srv.online') : t('srv.offline') }),
      restart ? h('span', { class: 'srv__restart', text: restart }) : null,
      s.verified === true ? h('span', { class: 'srv__ver' }, ico('shield'), h('span', { text: t('srv.verified') })) : null);
  }
  function restartLabel(value) {
    if (!value) return '';
    const minutes = Math.ceil((new Date(value).getTime() - Date.now()) / 60000);
    if (minutes <= 0) return '';
    return minutes > 90 ? t('srv.restartInLong', { duration: durationLabel(minutes * 60) }) : t('srv.restartIn', { n: minutes });
  }
  function dateLabel(value) {
    if (!value) return '—';
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? '—' : date.toLocaleString(S.lang === 'en' ? 'en-GB' : 'es-ES');
  }
  function durationLabel(seconds) {
    const minutes = Math.max(0, Math.round(seconds / 60));
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    if (hours && rest) return t('time.hoursMinutes', { h: hours, m: rest });
    if (hours) return t('time.hours', { h: hours });
    return t('time.minutes', { m: minutes });
  }
  function humanDate(value, withCountdown) {
    if (!value) return '—';
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return '—';
    const now = new Date();
    const sameDay = date.toDateString() === now.toDateString();
    const time = date.toLocaleTimeString(S.lang === 'en' ? 'en-GB' : 'es-ES', { hour: '2-digit', minute: '2-digit' });
    const base = sameDay ? t('time.todayAt', { time: time }) : date.toLocaleString(S.lang === 'en' ? 'en-GB' : 'es-ES', { dateStyle: 'short', timeStyle: 'short' });
    const seconds = (date.getTime() - now.getTime()) / 1000;
    return withCountdown && seconds > 0 ? base + ' (' + t('time.in', { duration: durationLabel(seconds) }) + ')' : base;
  }
  function sourceLabel(s) {
    if (s.source === 'api') return t('srvp.live', { age: durationLabel(s.age_s || 0) });
    if (s.source === 'cache') return t('srvp.saved', { age: durationLabel(s.age_s || 0) });
    return t('srvp.direct');
  }
  function activeNotices(d) {
    const server = d.server || {};
    const notices = (server.notices || []).filter((n) => !n.until || new Date(n.until) > new Date());
    if (server.maintenance && server.maintenance.active) notices.unshift({
      id: 'maintenance', level: 'critical', title: t('notice.maintenance'),
      body: server.maintenance.message || t('notice.maintenanceText')
    });
    return notices;
  }
  function noticeBanner(d, limit) {
    const notices = activeNotices(d);
    if (!notices.length) return null;
    return h('div', { class: 'notices', role: 'status' }, notices.slice(0, limit || 5).map((n) =>
      h('div', { class: 'notice notice--' + n.level }, ico(n.level === 'critical' ? 'alert' : 'info'),
        h('span', { class: 'notice__text' }, h('b', { text: n.title }), h('span', { text: n.body })),
        n.link && d.links && d.links[n.link]
          ? h('button', { class: 'notice__link', type: 'button', text: t('srv.more'), on: { click: () => call('open_url', d.links[n.link]) } }) : null)));
  }
  function ctaFor(d) {
    if (d.install_running) return ['cta.continue', 'download', () => navigate('install')];
    if (d.ready_to_play) return ['cta.play', 'play', doPlay];
    return ['cta.install', 'download', () => { navigate('install'); startInstall(); }];
  }
  function askJars(jars) {
    return new Promise((resolve) => {
      const box = h('div', { class: 'jarask', role: 'dialog', 'aria-modal': 'true' });
      let index = 0;
      const close = (value) => { box.remove(); resolve(value); };
      const paint = () => {
        const j = jars[index];
        const decide = async (allow) => {
          const r = await call('decide_jar', j.hash, allow);
          if (!r || !r.ok) { toast((r && r.error) || t('err.generic'), 'bad'); close(false); return; }
          index += 1;
          if (index >= jars.length) close(true); else paint();
        };
        box.replaceChildren(h('div', { class: 'jarask__card' },
          h('h3', { text: t('jar.title') }),
          jars.length > 1 ? h('p', { class: 'jarask__count', text: t('jar.count', { n: index + 1, total: jars.length }) }) : null,
          h('p', { class: 'jarask__name', text: j.name }),
          h('p', { class: 'jarask__meta', text: [j.author, j.file, t('jar.changed', { when: new Date(j.changed * 1000).toLocaleString(S.lang === 'es' ? 'es-ES' : 'en-GB') })].filter(Boolean).join(' · ') }),
          h('p', { class: 'jarask__tag' + (j.verified ? ' is-ok' : ''), text: t(j.verified ? 'jar.verified' : 'jar.unverified') }),
          j.current === true || j.current === false ? h('p', { class: 'jarask__meta', text: t(j.current ? 'jar.nowAllowed' : 'jar.nowDenied') }) : null,
          h('p', { class: 'jarask__warn', text: t('jar.warn') }),
          j.url ? h('button', { class: 'jarask__link', type: 'button', text: t('jar.page'), on: { click: () => call('open_url', j.url) } }) : null,
          h('div', { class: 'jarask__btns' },
            h('button', { class: 'ls__btn', type: 'button', text: t('jar.allow'), on: { click: () => decide(true) } }),
            h('button', { class: 'ls__btn ls__btn--ghost', type: 'button', text: t('jar.deny'), on: { click: () => decide(false) } }),
            h('button', { class: 'ls__btn ls__btn--ghost', type: 'button', text: t('jar.cancel'), on: { click: () => close(false) } }))));
      };
      paint();
      document.body.append(box);
    });
  }

  async function reviewJars() {
    const r = await call('review_jars');
    if (!r || !r.ok) { toast((r && r.error) || t('err.generic'), 'bad'); return; }
    if (r.forgotten) toast(t('jar.forgotten', { n: r.forgotten }), 'info');
    if (!r.jars.length) { toast(t('jar.none'), 'info'); return; }
    if (await askJars(r.jars)) toast(t('jar.saved'), 'ok');
  }

  async function doPlay() {
    if (!S.data.has_account) { toast(t('acc.need'), 'bad'); navigate('account'); return; }
    let ignoreMemory = false;
    let ignoreStatus = false;
    let r = await call('play', ignoreMemory, ignoreStatus, false);
    if (r && r.error === 'low_memory') {
      const go = await confirmBox(t('mem.title'), t('mem.text', { free: r.free_gb, need: r.need_gb }), t('mem.play'), t('mem.cancel'));
      if (!go) return;
      ignoreMemory = true;
      r = await call('play', ignoreMemory, ignoreStatus, false);
    }
    if (r && r.error === 'jar_approval') { if (await askJars(r.jars)) return doPlay(); return; }
    if (r && r.error === 'maintenance') {
      const go = await confirmBox(t('play.maintenance'), r.message || t('play.maintenanceText'), t('play.enterAnyway'), t('play.wait'));
      if (!go) return;
      ignoreStatus = true;
      r = await call('play', ignoreMemory, ignoreStatus, false);
    } else if (r && r.error === 'restart_soon') {
      const go = await confirmBox(t('play.restart'), t('play.restartText', { when: dateLabel(r.next_restart_at) }), t('play.enterAnyway'), t('play.wait'));
      if (!go) return;
      ignoreStatus = true;
      r = await call('play', ignoreMemory, ignoreStatus, false);
    } else if (r && r.error === 'server_updating') {
      const go = await confirmBox(t('play.updating'), t('play.updatingText', { when: dateLabel(r.next_restart_at) }), t('play.enterAnyway'), t('play.wait'));
      if (!go) return;
      ignoreStatus = true;
      r = await call('play', ignoreMemory, ignoreStatus, false);
    }
    if (r && r.error === 'no_user') {
      const go = await confirmBox(t('acc.noUser'), t('acc.noUserConfirm'), t('play.enterAnyway'), t('play.wait'));
      if (!go) return;
      r = await call('play', ignoreMemory, ignoreStatus, true);
    }
    if (r && r.ok && r.watch) launchScreen();
    else if (r && r.ok) toast('Spanish World…', 'ok');
    else if (r && r.error === 'need_account') { toast(t('acc.need'), 'bad'); navigate('account'); }
    else if (r && r.error === 'bad_password') { toast(t('acc.badPassword'), 'bad'); navigate('account'); }
    else toast((r && r.error) || t('err.generic'), 'bad');
  }

  /* cuadro de confirmacion propio (sin alert/confirm del navegador) */
  function confirmBox(title, text, okText, cancelText) {
    return new Promise((resolve) => {
      const close = (v) => { box.remove(); resolve(v); };
      const box = h('div', { class: 'cbox', role: 'dialog' }, h('div', { class: 'cbox__panel' },
        h('h3', { text: title }), h('p', { text: text }),
        h('div', { class: 'cbox__btns' },
          h('button', { class: 'ls__btn', type: 'button', text: okText, on: { click: () => close(true) } }),
          h('button', { class: 'ls__btn ls__btn--ghost', type: 'button', text: cancelText, on: { click: () => close(false) } }))));
      document.body.append(box);
    });
  }

  /* ---------- pantalla de carga mientras el juego arranca detras ---------- */
  function launchScreen() {
    const old = $('launch'); if (old) old.remove();
    const N = 14;
    const slides = Array.from({ length: N }, (_, i) => h('div', { class: 'ls__slide' + (i === 0 ? ' is-on' : '') }));
    slides.forEach((s, i) => { s.style.backgroundImage = 'url("assets/carga_' + String(i + 1).padStart(2, '0') + '.jpg")'; });
    const phase = h('h2', { class: 'ls__phase', text: t('ls.boot') });
    const detail = h('p', { class: 'ls__detail' });
    const fill = h('div', { class: 'ls__fill' });
    const pct = h('span', { class: 'ls__pct', text: '0%' });
    const zcv = h('canvas', { class: 'ls__zombie', width: '120', height: '120', 'aria-hidden': 'true' });
    const quip = h('p', { class: 'ls__quip' });
    const showBtn = h('button', { class: 'ls__show', type: 'button', text: t('ls.show'),
      on: { click: () => call('launch_show_game') } });
    const msg = h('div', { class: 'ls__msg', hidden: true });
    const box = h('div', { id: 'launch', class: 'ls', role: 'status' },
      slides, h('div', { class: 'ls__shade' }),
      h('header', { class: 'ls__brand' },
        h('img', { class: 'ls__coin', src: 'assets/logo_moneda_estatica.png', alt: '' }),
        h('img', { class: 'ls__marca', src: 'assets/marca.webp', alt: 'Spanish World' })),
      h('div', { class: 'ls__bottom' },
        phase,
        h('div', { class: 'ls__barwrap' }, h('div', { class: 'ls__bar' }, fill), zcv, pct), detail,
        h('div', { class: 'ls__row' }, quip)),
      showBtn, msg);
    document.body.append(box);
    // Mientras el juego carga, la pagina tiene que gastar lo minimo (medido: la version animada le quitaba ~2 min):
    // fuera la lluvia y la interfaz de detras, zombi a 4 imagenes/s, moneda fija.
    window.FX.matrix.stop();
    $('app').style.visibility = 'hidden';
    const z = new window.FX.Zombie(zcv); z.alive = false;
    const zTimer = setInterval(() => { z.frame = (z.frame + 1) % 12; z.draw(); }, 250);
    const restore = () => { clearInterval(zTimer); $('app').style.visibility = ''; window.FX.matrix.run(); };
    // Baraja nueva en cada carga: no se repite ninguna hasta haberlas sacado todas.
    let deck = [];
    const draw = () => {
      if (!deck.length) {
        deck = t('ls.quips').split('|');
        for (let i = deck.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [deck[i], deck[j]] = [deck[j], deck[i]]; }
      }
      return deck.pop();
    };
    const nextQuip = () => { quip.classList.remove('is-in'); setTimeout(() => { quip.textContent = draw(); quip.classList.add('is-in'); }, 350); };
    nextQuip();
    let si = 0;
    const timers = [setInterval(nextQuip, 5200), setInterval(() => {
      slides[si].classList.remove('is-on'); si = (si + 1) % N; slides[si].classList.add('is-on');
    }, 12000)];
    const stop = () => { timers.forEach(clearInterval); clearInterval(zTimer); };
    const fail = (key, retry, vars) => {
      stop(); showBtn.hidden = true;
      msg.hidden = false;
      msg.replaceChildren(h('p', { text: t(key, vars) }), h('div', { class: 'ls__msgbtns' },
        retry ? h('button', { class: 'ls__btn', type: 'button', text: t('ls.restartSteam'), on: { click: async (e) => {
          e.target.disabled = true; e.target.textContent = t('ls.restartingSteam');
          const r = await call('launch_restart_steam');
          box.remove(); restore();
          if (r && r.ok && r.watch) launchScreen(); else { toast((r && r.error) || t('err.generic'), 'bad'); await refresh(); render(); }
        } } }) : null,
        h('button', { class: 'ls__btn', type: 'button', text: t('ls.back'), on: { click: async () => { await call('launch_back'); box.remove(); restore(); await refresh(); render(); } } }),
        h('button', { class: 'ls__btn ls__btn--ghost', type: 'button', text: t('ls.support'), on: { click: async () => { await call('launch_back'); box.remove(); restore(); navigate('support'); } } })));
    };
    let shown = 0;
    (async function poll() {
      const s = await call('get_launch');
      if (!s || s.status === 'none') { stop(); box.remove(); return; }
      shown = Math.max(shown, s.percent || 0);
      fill.style.width = shown + '%'; pct.textContent = shown + '%';
      zcv.style.left = 'calc(' + shown + '% - 36px)';
      phase.textContent = s.phase === 'updating' && s.mods_total
        ? t('ls.updating', { d: s.mods_done || 0, t: s.mods_total }) : t('ls.' + (s.status === 'handoff' ? 'go' : s.phase));
      detail.textContent = s.item ? t('ls.d.' + s.item.key, { n: s.item.name }) : '';
      showBtn.textContent = s.phase === 'updating' ? t('ls.skip') : t('ls.show');
      if (s.status === 'failed' && s.error === 'jar_approval') {
        stop(); await call('launch_back'); box.remove(); restore(); return doPlay();
      }
      if (s.status === 'failed') { fail(s.error === 'version' && s.next_restart_at ? 'ls.versionAt' : ({ closed: 'ls.closed', missing: 'ls.missing', mods_timeout: 'ls.modsTimeout', version: 'ls.version', server_updating: 'ls.serverUpdating', steam_stuck: 'ls.steamStuck', disconnected: 'ls.disconnected' }[s.error] || 'ls.nostart'), s.error === 'steam_stuck', { when: dateLabel(s.next_restart_at) }); return; }
      if (s.status === 'handoff') { stop(); return; }
      setTimeout(poll, 500);
    })();
  }
  /* ---------- primera persona (Viewpoint) ---------- */
  async function viewpointWindow() {
    const r = await call('viewpoint_state');
    if (!r || !r.ok) { toast((r && r.error) || t('err.generic'), 'bad'); return; }
    let mods = r.mods;
    let busy = false;
    let working = new Set();
    const byId = () => new Map(mods.map((m) => [m.id, m]));
    const name = (m) => (S.lang === 'en' && window.VP_EN[m.id]) || m.name;
    const active = () => new Set(mods.filter((m) => m.active).map((m) => m.id));
    const withDeps = (ids) => {
      const map = byId(); const out = new Set();
      const add = (id) => { if (out.has(id) || !map.has(id)) return; out.add(id); map.get(id).requires.forEach(add); };
      ids.forEach(add); return out;
    };
    const withoutDependants = (set, id) => {
      set.delete(id);
      mods.filter((m) => m.requires.includes(id) && set.has(m.id)).forEach((m) => withoutDependants(set, m.id));
      return set;
    };
    const box = h('div', { class: 'vpwin', role: 'dialog', 'aria-modal': 'true' });
    const list = h('div', { class: 'vpwin__list' });
    const sum = h('p', { class: 'vpwin__sum' });
    const status = h('p', { class: 'vpwin__download', hidden: true });
    const refreshState = async () => { const fresh = await call('viewpoint_state'); if (fresh && fresh.ok) mods = fresh.mods; };
    // Pone la selección: descarga lo que falte (solo lo que el jugador ha activado) y la aplica.
    const commit = async (wanted) => {
      if (busy) return;
      busy = true;
      const want = [...withDeps(wanted)];
      const missing = mods.filter((m) => want.includes(m.id) && !m.downloaded);
      working = new Set(missing.map((m) => m.id));
      paint();
      try {
        if (missing.length) {
          const started = await call('viewpoint_download', want);
          if (!started || !started.ok) { toast((started && started.error) === 'game_running' ? t('vp.gameOpen') : ((started && started.error) || t('vp.downloadError')), 'bad'); return; }
          status.hidden = false;
          for (;;) {
            const pr = await call('viewpoint_progress');
            status.textContent = t('vp.downloading', { x: Math.min(pr.done + 1, pr.total), n: pr.total, mb: pr.mb });
            if (!pr.running) {
              if (!pr.ok) { toast(t(pr.error === 'steamcmd_download' ? 'vp.networkError' : 'vp.steamcmdError'), 'bad'); return; }
              break;
            }
            await new Promise((resolve) => setTimeout(resolve, 400));
          }
          status.hidden = true;
        }
        const res = await call('viewpoint_apply', want);
        if (res && res.ok) { if (res.jars.length) await askJars(res.jars); }
        else { const c = res && res.error; toast(c === 'game_running' ? t('vp.gameOpen') : c === 'no_zombiebuddy' ? t('vp.needInstall') : c || t('err.generic'), 'bad'); }
      } finally {
        busy = false; working = new Set(); status.hidden = true;
        await refreshState(); paint();
      }
    };
    const toggle = (m, on) => {
      const now = active();
      if (on) { now.add(m.id); commit(now); } else commit(withoutDependants(now, m.id));
    };
    const remove = async (m) => {
      if (busy) return;
      busy = true; paint();
      const res = await call('viewpoint_remove', m.workshop_id);
      busy = false;
      if (res && res.ok) toast(t('vp.removed'), 'ok'); else toast((res && res.error) === 'game_running' ? t('vp.gameOpen') : t('err.generic'), 'bad');
      await refreshState(); paint();
    };
    const row = (m) => {
      const on = m.active;
      const sw = h('button', { class: 'vpwin__switch' + (on ? ' is-on' : ''), type: 'button', role: 'switch', 'aria-checked': String(on),
        disabled: busy, title: on ? t('vp.turnOff') : t('vp.turnOn'), on: { click: () => { window.FX.sfx.action(); toggle(m, !on); } } }, h('span', { class: 'vpwin__knob' }));
      const state = working.has(m.id) ? h('span', { class: 'vpwin__no', text: t('vp.working') })
        : m.downloaded ? h('span', { class: 'vpwin__ok', text: t('vp.installed') })
        : h('span', { class: 'vpwin__no', text: t('vp.notInstalled', { mb: m.mb }) });
      const gone = m.removable
        ? h('button', { class: 'jarask__link', type: 'button', disabled: busy, text: t('vp.remove'), title: t('vp.removeHint'), on: { click: () => remove(m) } })
        : m.downloaded ? h('button', { class: 'jarask__link', type: 'button', text: t('vp.removeSteam'), title: t('vp.subHint'), on: { click: () => call('open_workshop', m.workshop_id) } }) : null;
      return h('div', { class: 'vpwin__row' + (on ? ' is-on' : '') }, sw,
        h('button', { class: 'vpwin__name vpwin__page', type: 'button', title: t('vp.page'), text: name(m), on: { click: () => call('open_workshop', m.workshop_id) } }),
        m.partial ? h('em', { class: 'vpwin__tag', text: t('vp.partial') }) : null,
        h('span', { class: 'vpwin__mb', text: m.mb + ' MB' }), state, gone);
    };
    function paint() {
      const top = list.scrollTop;
      list.replaceChildren(h('h4', { text: t('vp.recommended') }), ...mods.filter((m) => m.recommended).map(row),
        h('h4', { text: t('vp.extras') }), ...mods.filter((m) => !m.recommended && !m.partial).map(row),
        h('h4', { text: t('vp.partialTitle') }), h('p', { class: 'note', text: t('vp.partialNote') }), ...mods.filter((m) => m.partial).map(row));
      list.scrollTop = top;
      const picked = mods.filter((m) => m.active);
      const sizes = new Map(picked.map((m) => [m.workshop_id, m.mb]));
      sum.textContent = t('vp.sum', { n: picked.length, mb: [...sizes.values()].reduce((a, b) => a + b, 0) });
    }
    const button = (key, fn, ghost) => h('button', { class: 'ls__btn' + (ghost ? ' ls__btn--ghost' : ''), type: 'button', text: t(key), on: { click: () => { window.FX.sfx.action(); fn(); } } });
    box.append(h('div', { class: 'vpwin__card' },
      h('h3', { text: t('vp.title') }),
      h('p', { class: 'note', text: t('vp.intro') }),
      h('div', { class: 'vpwin__presets' },
        button('vp.solo', () => commit(new Set(['Viewpoint'])), true),
        button('vp.pickRec', () => commit(new Set(mods.filter((m) => m.recommended).map((m) => m.id))), true),
        button('vp.pickNone', () => commit(new Set()), true),
        button('vp.collection', () => call('open_workshop', '3827719916'), true)),
      list, sum, status,
      h('div', { class: 'jarask__btns' }, button('vp.close', () => box.remove(), true))));
    paint();
    document.body.append(box);
  }

  function heroBand(d) {
    const [label, icon, fn] = ctaFor(d);
    const fake = d.server && d.server.verified === false;
    const secondary = d.ready_to_play
      ? ghostButton(t('cta.reinstall'), 'download', () => { navigate('install'); startInstall(); }, 'ghostbtn--hero')
      : ghostButton(t('cta.repair'), 'wrench', () => { navigate('repair'); startRepair(); }, 'ghostbtn--hero');
    const status = d.install_running ? t('status.installing') : d.ready_to_play ? t('status.ready') : t('status.pending');
    return h('section', { class: 'hero' },
      h('div', { class: 'hero__brand' },
        h('img', { class: 'hero__coin', src: window.FX.reduced.matches ? 'assets/logo_moneda_estatica.png' : 'assets/logo_moneda.webp', alt: 'Spanish World' }),
        h('img', { class: 'hero__marca', src: 'assets/marca.webp', alt: 'SpanishWorld PZ Launcher' })),
      h('div', { class: 'hero__cta' },
        hexButton(t(label), icon, fn, { disabled: fake && label === 'cta.play' }),
        h('p', { class: 'hero__status' + (d.ready_to_play ? ' is-ok' : '') }, ico(d.ready_to_play ? 'checkCircle' : 'alert'),
          h('span', { text: status + ' · v' + d.version + ' · ' + d.server.host + ':' + d.server.port }))),
      h('div', { class: 'hero__side' }, h('div', { class: 'hero__btns' }, secondary, ghostButton(t('vp.open'), 'play', viewpointWindow, 'ghostbtn--hero')), serverChip(d), autoJoinButton(d)));
  }
  function advPanel(d) {
    const r = d.ram; const cur = S.ram || r.current || r.recommended;
    S.ram = { xms: cur.xms, xmx: cur.xmx };
    const opt = (v, rec) => h('option', { value: v, text: v + ' GB' + (v === rec ? '  ★' : '') });
    const selMin = h('select', { class: 'select', on: { change: (e) => { S.ram.xms = +e.target.value; } } }, r.options.filter((v) => v <= 8).map((v) => opt(v, r.recommended.xms)));
    const selMax = h('select', { class: 'select', on: { change: (e) => { S.ram.xmx = +e.target.value; } } }, r.options.map((v) => opt(v, r.recommended.xmx)));
    selMin.value = String(S.ram.xms); selMax.value = String(S.ram.xmx);
    const selTex = h('select', { class: 'select', on: { change: async (e) => {
      const res = await call('save_textures', e.target.value === '1');
      if (res && res.ok) { toast(t(res.running ? 'adv.texRestart' : 'adv.texSaved'), 'ok'); refresh(); } else toast((res && res.error) || t('err.generic'), 'bad');
    } } }, h('option', { value: '1', text: t('adv.texOn') }), h('option', { value: '0', text: t('adv.texOff') }));
    selTex.value = d.textures && d.textures.compress === false ? '0' : '1';
    const g = d.game || {};
    const pathRow = g.found
      ? h('div', { class: 'path' },
          h('span', { class: 'path__box' }, ico('folder'), h('span', { class: 'path__txt', title: g.path, text: g.path })),
          ghostButton(t('adv.change'), 'folder', chooseDir, 'ghostbtn--small'),
          h('span', { class: 'path__auto' }, ico('check'), h('span', { text: g.auto === false ? t('adv.manual') : t('adv.auto') })))
      : h('div', { class: 'path path--missing' }, h('p', { class: 'note note--warn' }, ico('alert'), h('span', { text: t('adv.notfound') })),
          hexButton(t('adv.choose'), 'folder', chooseDir, { small: true }));
    return panel('p-adv', 'cpu', t('adv.title'), t('adv.sub'),
      h('div', { class: 'ramrow' },
        h('label', { class: 'ramrow__item' }, ico('ram'), h('span', { text: t('adv.min') }), selMin),
        h('label', { class: 'ramrow__item' }, ico('ram'), h('span', { text: t('adv.max') }), selMax),
        ghostButton(t('adv.save'), 'check', async () => {
          const res = await call('save_ram', S.ram.xms, S.ram.xmx);
          if (res && res.ok) { toast(t('adv.saved', { xms: S.ram.xms, xmx: S.ram.xmx }), 'ok'); refresh(); } else toast((res && res.error) || t('err.generic'), 'bad');
        }, 'ghostbtn--small'),
        h('span', { class: 'badge' }, ico('check'), h('span', { text: t('adv.rec') + ': ' + r.recommended.xms + '-' + r.recommended.xmx + ' GB' }))),
      h('div', { class: 'ramrow' }, h('label', { class: 'ramrow__item' }, ico('cpu'), h('span', { text: t('adv.tex') }), selTex),
        selTex.value === '0' ? h('p', { class: 'note note--warn' }, ico('alert'), h('span', { text: t('adv.texWarn') }))
          : r.low_ram ? h('p', { class: 'note note--warn' }, ico('alert'), h('span', { text: t('adv.low') })) : null),
      h('div', { class: 'pathwrap' }, h('span', { class: 'pathwrap__label' }, ico('folder'), h('span', { text: t('adv.path') })), pathRow));
  }
  async function chooseDir() {
    const r = await call('choose_game_dir');
    if (r && r.path) { await refresh(); render(); } else if (r && r.error) toast(r.error, 'bad');
  }
  function toolsPanel() {
    const item = (icon, title, sub, view, fn) => h('button', { class: 'tool', type: 'button', on: { click: () => { navigate(view); if (fn) fn(); } } },
      ico(icon, 'tool__ico'), h('span', { class: 'tool__txt' }, h('b', { text: title }), h('small', { text: sub })), ico('chevron', 'tool__chev'));
    return panel('p-tools', 'wrench', t('tools.title'), t('tools.sub'),
      item('wrench', t('tools.repair'), t('tools.repairSub'), 'repair'),
      item('headset', t('tools.support'), t('tools.supportSub'), 'support'));
  }
  function viewHome(d) {
    return h('div', { class: 'home' },
      h('div', { class: 'home__row1' }, pcPanel(d), panel('p-acc', 'user', t('acc.title'), t('acc.sub'), accountForm(d))),
      heroBand(d),
      h('div', { class: 'home__row3' }, advPanel(d), d.community_available && d.has_account ? seasonPanel(d) : toolsPanel()));
  }

  /* ---------- INSTALACION ---------- */
  const STEPS = ['checks', 'collection', 'zombiebuddy', 'ram', 'approvals', 'modorder', 'account', 'verify'];
  const num = (v) => v === undefined || v === null ? '—' : Math.round(Number(v)).toLocaleString(S.lang === 'es' ? 'es-ES' : 'en-GB');

  function seasonPanel(d) {
    const body = h('div', { class: 'season' });
    const paint = (r) => {
      const f = r && r.ficha;
      if (!f) { body.replaceChildren(h('p', { class: 'note', text: t(r && r.error ? 'season.none' : 'mods.loading') })); return; }
      const cell = (key) => {
        const pos = (f.puestos || {})[key];
        return h('div', {}, h('span', { text: t('rank.' + key) }), h('b', { text: num(f[key]) }), h('em', { text: pos ? t('dos.pos', { pos: pos.posicion, total: pos.total }) : '' }));
      };
      body.replaceChildren(h('div', { class: 'season__grid' }, ['tiempo_jugado_horas', 'horas_sobrevividas', 'muertes'].map(cell)),
        h('div', { class: 'season__go' },
          ghostButton(t('season.myProfile'), 'user', () => { S.communitySection = 'profile'; navigate('community'); }),
          ghostButton(t('season.ranking'), 'globe', () => { S.communitySection = 'ranking'; navigate('community'); })));
    };
    paint(S.season);
    if (!S.season || Date.now() - (S.seasonAt || 0) > 120000) {
      S.seasonAt = Date.now();
      call('community_profile', '').then((r) => { S.season = r || { error: 'unavailable' }; paint(S.season); });
    }
    return panel('p-season', 'user', t('season.title'), t('season.sub'), body);
  }

  async function startInstall() {
    const opts = S.ram ? { xms: S.ram.xms, xmx: S.ram.xmx } : {};
    const r = await call('start_install', opts);
    if (!r || !r.ok) { toast((r && r.error) || t('err.generic'), 'bad'); return; }
    S.progress = await call('get_progress');
    render(); pollProgress();
  }
  function pollProgress() {
    clearTimeout(S.pollP);
    S.pollP = setTimeout(async () => {
      S.progress = await call('get_progress');
      if (S.view === 'install') updateInstall();
      if (S.progress && S.progress.running) pollProgress();
      else { await refresh(); if (S.view === 'install') render(); }
    }, 700);
  }
  function timeline(p) {
    const steps = (p && p.steps) || STEPS.map((k) => ({ key: k, status: 'pending', detail: '' }));
    return panel('p-steps', 'download', t('ins.steps'), t('ins.stepsSub'),
      h('ol', { class: 'steps' }, steps.map((s, i) => h('li', { class: 'step step--' + s.status, 'data-key': s.key },
        h('span', { class: 'step__node' }, s.status === 'done' ? ico('check') : s.status === 'error' ? ico('alert') : h('b', { text: String(i + 1) })),
        h('span', { class: 'step__txt' }, h('b', { text: t('step.' + s.key) }), h('small', { text: s.status === 'error' && s.detail ? s.detail : t('st.' + s.status) }))))));
  }
  function collectionGuide(p) {
    const m = p.mods || { done: 0, total: 0, missing: [] };
    const pct = m.total ? Math.round((m.done / m.total) * 100) : 0;
    const steam1 = h('div', { class: 'mock-steam' }, h('div', { class: 'mock-steam__bar' }, h('i'), h('i'), h('i')),
      h('div', { class: 'mock-steam__title', text: 'SpanishWorld' }),
      h('div', { class: 'mock-steam__grid' }, Array.from({ length: 6 }, () => h('span'))),
      h('div', { class: 'mock-steam__btn is-target', text: t('col.subscribe') }), ico('cursor', 'mock-cursor'));
    const steam2 = h('div', { class: 'mock-steam mock-steam--dialog' }, h('div', { class: 'mock-steam__q', text: t('col.dialog') }),
      h('div', { class: 'mock-steam__opt', text: t('col.add') }), h('div', { class: 'mock-steam__opt is-target', text: t('col.overwrite') }), ico('cursor', 'mock-cursor'));
    const list = h('ul', { class: 'missing' }, (m.missing || []).map((x) => h('li', { title: x.name, text: x.name })));
    return h('div', { class: 'guide' },
      h('div', { class: 'guide__head' }, h('h3', { text: t('col.title') }), h('p', { text: t('col.sub') })),
      h('div', { class: 'guide__steps' },
        h('figure', { class: 'guide__fig' }, steam1, h('figcaption', {}, h('b', { text: '1' }), h('span', { text: t('col.s1') }))),
        h('figure', { class: 'guide__fig' }, steam2, h('figcaption', {}, h('b', { text: '2' }), h('span', { text: t('col.s2') })))),
      h('div', { class: 'guide__progress' },
        h('div', { class: 'bar' }, h('span', { class: 'bar__fill', 'data-pct': pct })),
        h('p', { text: t('col.progress', { d: m.done, t: m.total }) })),
      (m.missing && m.missing.length) ? h('div', { class: 'guide__missing' }, h('span', { text: t('col.missing') }), list) : null,
      h('div', { class: 'guide__actions' },
        ghostButton(t('col.open'), 'globe', () => call('open_collection')),
        hexButton(t('col.confirm'), 'check', async () => { await call('confirm_subscribed'); }, { small: true })));
  }
  function scene(p, d) {
    const running = p && p.running; const finished = p && p.finished;
    const canvas = h('canvas', { class: 'zombie', width: '362', height: '362', 'aria-hidden': 'true' });
    const coin = h('img', { class: 'scene__coin', src: window.FX.reduced.matches ? 'assets/logo_moneda_estatica.png' : 'assets/logo_moneda.webp', alt: '' });
    let body;
    if (p && p.waiting_subscription) body = collectionGuide(p);
    else if (finished && p.ok) body = h('div', { class: 'scene__msg is-ok' }, ico('checkCircle'), h('h3', { text: t('ins.done') }),
      hexButton(t('cta.play'), 'play', doPlay));
    else if (finished && !p.ok) body = h('div', { class: 'scene__msg is-bad' }, ico('alert'), h('h3', { text: t('ins.fail') }),
      h('p', { class: 'scene__err', text: p.error || t('err.generic') }),
      h('div', { class: 'scene__btns' }, hexButton(t('ins.retry'), 'refresh', startInstall, { small: true }),
        ghostButton(t('tools.support'), 'headset', () => navigate('support'))));
    else if (!running) body = h('div', { class: 'scene__msg' }, h('p', { text: t('ins.idle') }),
      hexButton(t(d.ready_to_play ? 'cta.reinstall' : 'cta.install'), 'download', startInstall));
    else body = h('div', { class: 'scene__msg scene__msg--run' }, h('p', { class: 'scene__now', text: t('ins.running') }));
    const pct = p ? (p.percent || 0) : 0;
    const el = h('section', { class: 'panel p-scene' },
      h('header', { class: 'panel__head' }, ico('download', 'panel__ico'),
        h('div', { class: 'panel__titles' }, h('h2', { text: t('ins.title') }), h('p', { text: t('ins.sub') })),
        h('span', { class: 'panel__slash', text: '////' })),
      h('div', { class: 'scene' + (p && p.waiting_subscription ? ' scene--guide' : '') },
        h('div', { class: 'scene__stage' }, coin, canvas),
        h('div', { class: 'scene__body' }, body),
        h('div', { class: 'scene__pct' }, h('b', { class: 'scene__num', text: String(pct) }), h('span', { text: '%' }))),
      h('details', { class: 'log' }, h('summary', { text: t('ins.log') }),
        h('pre', { class: 'log__pre', text: ((p && p.log) || []).join('\n') })));
    if (S.zombie) S.zombie.alive = false;
    S.zombie = new window.FX.Zombie(canvas);
    return el;
  }
  function viewInstall(d) {
    return h('div', { class: 'install' }, scene(S.progress, d), timeline(S.progress));
  }
  function updateInstall() {
    const p = S.progress; if (!p) return;
    const wasGuide = !!document.querySelector('.scene--guide');
    if (wasGuide !== !!p.waiting_subscription || p.finished) { render(); return; }
    const num = document.querySelector('.scene__num'); if (num) num.textContent = String(p.percent || 0);
    const steps = document.querySelector('.p-steps'); if (steps) steps.replaceWith(timeline(p));
    if (p.waiting_subscription) {
      const g = document.querySelector('.guide'); if (g) g.replaceWith(collectionGuide(p));
      applyBars();
    }
    const pre = document.querySelector('.log__pre'); if (pre) pre.textContent = (p.log || []).join('\n');
  }
  function fitHex(root) {
    for (const b of (root || document).querySelectorAll('.hexbtn')) {
      const label = b.querySelector('.hexbtn__label'); const txt = label && label.querySelector('b');
      if (!txt) continue;
      txt.style.removeProperty('font-size');
      const max = b.clientWidth * 0.66;
      let size = parseFloat(getComputedStyle(txt).fontSize);
      while (label.scrollWidth > max && size > 10) { size -= 1; txt.style.setProperty('font-size', size + 'px'); }
    }
  }
  function applyBars() {
    for (const f of document.querySelectorAll('.bar__fill')) f.style.setProperty('--pct', (+f.dataset.pct || 0) + '%');
  }

  /* ---------- CUENTA ---------- */
  function viewAccount(d) {
    return h('div', { class: 'account' },
      h('div', { class: 'account__art' },
        h('img', { class: 'account__coin', src: window.FX.reduced.matches ? 'assets/logo_moneda_estatica.png' : 'assets/logo_moneda.webp', alt: '' }),
        d.community_available && d.has_account ? seasonPanel(d) : h('img', { class: 'account__marca', src: 'assets/marca.webp', alt: '' })),
      panel('p-acc p-acc--big', 'user', t('acc.title'), t('acc.sub'),
        h('p', { class: 'note' }, ico('checkCircle'), h('span', { text: t('acc.help1') })),
        h('p', { class: 'note' }, ico('checkCircle'), h('span', { text: t('acc.help2') })),
        accountForm(d, true),
        h('div', { class: 'acc__hint' }, h('span', { text: t('acc.forgot') }),
          ghostButton(t('sup.discord'), 'discordSmall', () => call('open_url', d.links.discord)))));
  }

  /* ---------- REPARAR ---------- */
  async function startRepair() {
    const r = await call('start_repair');
    if (!r || !r.ok) return;
    S.repair = { running: true, items: [], summary: '' };
    if (S.view === 'repair') render();
    pollRepair();
  }
  function pollRepair() {
    clearTimeout(S.pollR);
    S.pollR = setTimeout(async () => {
      S.repair = await call('get_repair');
      if (S.view === 'repair') render();
      if (S.repair && S.repair.running) pollRepair(); else refresh();
    }, 700);
  }
  function viewRepair() {
    const r = S.repair;
    const rank = { error: 0, fixed: 1, ok: 2 };
    const items = r ? (r.items || []).slice().sort((a, b) => rank[a.status] - rank[b.status]) : [];
    const count = (s) => items.filter((x) => x.status === s).length;
    const head = panel('p-rep-head', 'wrench', t('rep.title'), t('rep.sub'),
      h('div', { class: 'rephead' },
        h('div', { class: 'rephead__txt' },
          h('p', { class: 'rephead__sum', text: r ? (r.running ? t('rep.scanning') : (r.summary || '')) : t('rep.intro') }),
          r && items.length ? h('div', { class: 'pills' },
            h('span', { class: 'pill pill--ok' }, ico('check'), h('span', { text: t('rep.ok', { n: count('ok') }) })),
            h('span', { class: 'pill pill--fixed' }, ico('refresh'), h('span', { text: t('rep.fixed', { n: count('fixed') }) })),
            h('span', { class: 'pill pill--error' }, ico('alert'), h('span', { text: t('rep.error', { n: count('error') }) })))
            : null),
        r && r.running ? h('div', { class: 'scanner' }, h('span')) :
          h('div', { class: 'rephead__btns' }, hexButton(t(r ? 'rep.again' : 'rep.run'), 'refresh', startRepair, { small: true }),
            ghostButton(t('jar.review'), 'shield', reviewJars))));
    const list = h('div', { class: 'replist' }, items.map((x) => h('div', { class: 'repitem repitem--' + x.status },
      ico(x.status === 'ok' ? 'checkCircle' : x.status === 'fixed' ? 'refresh' : 'alert', 'repitem__ico'),
      h('div', { class: 'repitem__txt' }, h('b', { text: x.check }), h('span', { title: x.detail, text: x.detail })))));
    return h('div', { class: 'repair' }, head,
      items.length ? h('section', { class: 'panel p-replist' }, list) :
        h('section', { class: 'panel p-replist p-replist--empty' },
          h('div', { class: 'repchecks' }, t('rep.checks').split('·').map((x) => h('div', {}, ico('checkCircle'), h('span', { text: x.trim() })))),
          h('p', { class: 'note' }, ico('shield'), h('span', { text: t('rep.tip') }))));
  }

  /* ---------- SOPORTE ---------- */
  const SUP_FILES = [['console.txt', 'sup.f.console'], ['DebugLog', 'sup.f.debug'], ['hs_err_pid', 'sup.f.hs'],
    ['ProjectZomboid64.json + default.txt', 'sup.f.cfg'], ['options.ini', 'sup.f.options'],
    ['swl_gc.log', 'sup.f.gc'], ['.jfr', 'sup.f.jfr'], ['informe_launcher.txt', 'sup.f.report']];
  function supZombie() {
    const cv = h('canvas', { class: 'zombie zombie--sup', width: '362', height: '362', 'aria-hidden': 'true' });
    if (S.zombie) S.zombie.alive = false;
    S.zombie = new window.FX.Zombie(cv);
    return h('div', { class: 'sup__art' }, cv);
  }
  /* ---------- wiki ---------- */
  const WIKI_PAGES = [
    { id: 'intro', icon: 'home', title: 'wiki.intro' },
    { id: 'mods', icon: 'folder', title: 'wiki.mods' },
    { id: 'faq', icon: 'alert', title: 'wiki.faq' }
  ];
  function viewWiki() {
    if (!S.wikiPage) S.wikiPage = 'intro';
    const nav = h('nav', { class: 'wiki__nav' },
      WIKI_PAGES.map((p) => h('button', { class: 'wiki__link' + (S.wikiPage === p.id ? ' is-active' : ''), type: 'button',
        on: { click: () => { window.FX.sfx.blop(); S.wikiPage = p.id; render(); } } },
        ico(p.icon), h('span', { text: t(p.title) }))));
    const content = (window.WIKI && window.WIKI[S.lang] && window.WIKI[S.lang][S.wikiPage])
      || (window.WIKI && window.WIKI.es && window.WIKI.es[S.wikiPage]) || [];
    const body = h('div', { class: 'wiki__body' },
      content.map((block) => {
        if (block.type === 'h2') return h('h2', { class: 'wiki__h2', text: block.text });
        if (block.type === 'h3') return h('h3', { class: 'wiki__h3', text: block.text });
        if (block.type === 'list') return h('ul', { class: 'wiki__list' }, block.items.map((li) => h('li', { text: li })));
        if (block.type === 'link') return h('p', { class: 'wiki__link' }, h('a', { href: block.url, text: block.text, on: { click: (e) => { e.preventDefault(); call('open_url', block.url); } } }));
        return h('p', { class: 'wiki__p', text: block.text || '' });
      }));
    return h('div', { class: 'wiki' }, nav,
      panel('p-wiki', 'file', t(WIKI_PAGES.find((p) => p.id === S.wikiPage).title), t('wiki.sub'), body));
  }

  function viewSupport(d) {
    const s = S.support;
    const has = (name) => s && s.files && s.files.some((f) => f.toLowerCase().includes(name.split(' ')[0].replace('.txt', '').toLowerCase()));
    const left = panel('p-sup', 'headset', t('sup.title'), t('sup.sub'),
      h('ol', { class: 'numsteps' }, ['sup.s1', 'sup.s2', 'sup.s3'].map((k, i) => h('li', {}, h('b', { text: String(i + 1) }), h('span', { text: t(k) })))),
      supZombie(),
      h('div', { class: 'sup__btns' },
        hexButton(t('sup.prepare'), 'folder', async () => {
          const r = await call('collect_support_files');
          if (r && r.ok) { S.support = r; render(); } else toast((r && r.error) || t('err.generic'), 'bad');
        }, { small: true }),
        ghostButton(t('sup.discord'), 'discordSmall', () => call('open_url', d.links.discord))));
    const right = panel('p-incl', 'file', s ? t('sup.done') : t('sup.incl'), s ? '' : t('sup.inclSub'),
      h('ul', { class: 'files' }, SUP_FILES.map(([name, key]) => h('li', { class: 'file' + (s ? (has(name) ? ' is-ok' : ' is-missing') : '') },
        ico(s ? (has(name) ? 'checkCircle' : 'minus') : 'file', 'file__ico'),
        h('span', { class: 'file__txt' }, h('code', { text: name }), h('small', { text: s && !has(name) ? t(name === 'hs_err_pid' ? 'sup.noCrash' : 'sup.missingFile') : t(key) }))))),
      s ? h('div', { class: 'sup__after' }, h('span', { class: 'path__txt', title: s.folder, text: s.folder }),
        ghostButton(t('sup.folder'), 'folder', () => call('open_folder', s.folder), 'ghostbtn--small'))
        : h('p', { class: 'note' }, ico('shield'), h('span', { text: t('sup.noPass') })));
    const faq = panel('p-faq', 'shield', t('faq.title'), t('faq.sub'), h('div', { class: 'faq' },
      [1, 2, 3, 4, 5].map((i) => h('details', {}, h('summary', { text: t('faq.q' + i) }), h('p', { text: t('faq.a' + i) })))));
    const tabs = h('div', { class: 'supcol' }, faq, right);
    return h('div', { class: 'support' }, left, tabs);
  }

  /* ---------- SERVIDOR ---------- */
  function viewServer(d) {
    let idx = 0; let paused = 0;
    const pos = Array.from({ length: 14 }, () => ({ x: 50, y: 40 }));
    const imgs = Array.from({ length: 14 }, (_, i) => h('img', { class: 'gallery__img' + (i === 0 ? ' is-on' : ''), alt: '',
      draggable: 'false', src: 'assets/carga_' + String(i + 1).padStart(2, '0') + '.jpg', loading: i < 2 ? 'eager' : 'lazy' }));
    const dots = h('div', { class: 'gallery__dots' }, imgs.map((_, i) => h('button', { type: 'button', class: 'dot' + (i === 0 ? ' is-on' : ''),
      'aria-label': String(i + 1), on: { click: (e) => { e.stopPropagation(); paused = Date.now(); show(i); } } })));
    function show(i) {
      idx = i;
      imgs.forEach((im, k) => im.classList.toggle('is-on', k === i));
      [...dots.children].forEach((b, k) => b.classList.toggle('is-on', k === i));
    }
    const hint = h('span', { class: 'gallery__hint', text: t('srvp.hint') });
    const gallery = h('div', { class: 'gallery' }, imgs, h('div', { class: 'gallery__shade' }),
      h('div', { class: 'gallery__info' }, h('h2', { text: t('srvp.title') }),
        h('span', { class: 'gallery__host', text: d.server.host + ':' + d.server.port }), serverChip(d)),
      h('img', { class: 'gallery__marca', src: 'assets/marca.webp', alt: '' }), hint, dots);
    // arrastrar para recorrer la imagen; clic sin arrastrar = verla entera
    let drag = null;
    gallery.addEventListener('pointerdown', (e) => {
      if (e.button !== 0 || e.target.closest('.dot')) return;
      drag = { x: e.clientX, y: e.clientY, px: pos[idx].x, py: pos[idx].y, moved: false };
      gallery.setPointerCapture(e.pointerId); gallery.classList.add('is-dragging'); paused = Date.now();
    });
    gallery.addEventListener('pointermove', (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x; const dy = e.clientY - drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) drag.moved = true;
      const p = pos[idx];
      p.x = Math.max(0, Math.min(100, drag.px - dx * 0.12));
      p.y = Math.max(0, Math.min(100, drag.py - dy * 0.35));
      imgs[idx].style.setProperty('object-position', p.x + '% ' + p.y + '%');
    });
    const end = () => {
      if (!drag) return;
      const click = !drag.moved; drag = null; gallery.classList.remove('is-dragging'); paused = Date.now();
      if (click) lightbox(imgs[idx].src);
    };
    gallery.addEventListener('pointerup', end);
    gallery.addEventListener('pointercancel', end);
    clearInterval(S.galleryTimer);
    if (!window.FX.reduced.matches) {
      S.galleryTimer = setInterval(() => {
        if (!document.hidden && !drag && Date.now() - paused > 12000 && $('overlay').hidden) show((idx + 1) % imgs.length);
      }, 7000);
    }
    const lore = (window.LORE[S.lang] || window.LORE.es);
    const s = d.server || {};
    const state = s.state || (s.online ? 'up' : 'down');
    const facts = h('div', { class: 'server-facts' },
      h('span', {}, h('b', { text: t('srvp.state') }), h('em', { class: 'server-state server-state--' + state }, h('i'), h('span', { text: t('st.' + state) }))),
      h('span', {}, h('b', { text: t('srvp.players') }), h('em', { text: s.players === null || s.players === undefined ? '—' : s.players + '/' + s.max_players })),
      h('span', {}, h('b', { text: t('srvp.restart') }), h('em', { text: humanDate(s.next_restart_at, true) })),
      h('span', {}, h('b', { text: t('srvp.since') }), h('em', { text: humanDate(s.since || s.loaded_at, false) })),
      h('span', {}, h('b', { text: t('srvp.version') }), h('em', { text: s.game_version || '—' })),
      h('span', {}, h('b', { text: t('srvp.mods') }), h('em', { text: s.mod_count === null || s.mod_count === undefined ? '—' : s.mod_count })));
    const pending = s.pending && s.pending.length
      ? h('div', { class: 'server-pending', text: t('srvp.pending', { time: humanDate(s.next_restart_at, false) }) }) : null;
    const restarts = d.server && d.server.next_restart_at ? h('div', { class: 'restarts' }, h('b', { text: t('srv.nextOnes') }),
      [0, 6, 12, 18].map((hours) => {
        const when = new Date(new Date(d.server.next_restart_at).getTime() + hours * 3600000);
        return h('span', { text: when.toLocaleTimeString(S.lang === 'es' ? 'es-ES' : 'en-GB', { hour: '2-digit', minute: '2-digit' }) });
      })) : null;
    const statusPanel = h('div', { class: 'server-status' }, facts, restarts, d.community_available && d.has_account ? onlinePanel() : null, pending, noticeBanner(d),
      h('div', { class: 'server-source', text: sourceLabel(s) }));
    return h('div', { class: 'server' },
      h('section', { class: 'panel p-gallery' }, gallery),
      panel('p-server-status', 'info', t('srvp.status'), t('srvp.statusSub'), statusPanel),
      panel('p-lore', 'globe', t('lore.title'), t('srvp.sub'),
        h('div', { class: 'lore', on: { click: () => loreExpand(lore) } }, h('div', { class: 'lore__cols' }, lore.map((pp) => h('p', { text: pp }))),
          h('div', { class: 'lore__expand' }, ico('eye'), h('span', { text: t('lore.expand') })))));
  }
  function loreExpand(lore) {
    const ov = $('overlay'); ov.replaceChildren(); ov.hidden = false;
    const close = () => { box.classList.add('lore-overlay--out'); setTimeout(() => { ov.hidden = true; ov.replaceChildren(); }, 300); document.removeEventListener('keydown', onKey); };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    const box = h('div', { class: 'lore-overlay' },
      h('button', { class: 'lore-overlay__close', type: 'button', on: { click: close } }, ico('close')),
      h('h2', { class: 'lore-overlay__title', text: t('lore.title') }),
      h('div', { class: 'lore-overlay__body' }, lore.map((pp) => h('p', { text: pp }))));
    ov.append(h('div', { class: 'lore-overlay__backdrop', on: { click: close } }), box);
    requestAnimationFrame(() => box.classList.add('lore-overlay--in'));
  }
  function lightbox(src) {
    const ov = $('overlay'); ov.replaceChildren(); ov.hidden = false;
    const close = () => { ov.hidden = true; ov.replaceChildren(); document.removeEventListener('keydown', onKey); };
    const onKey = (e) => { if (e.key === 'Escape') close(); };
    document.addEventListener('keydown', onKey);
    ov.append(h('div', { class: 'lightbox', on: { click: close } },
      h('img', { class: 'lightbox__img', src: src, alt: '' }),
      h('span', { class: 'lightbox__close', text: t('srvp.close') })));
  }

  /* ---------- bienvenida ---------- */
  function welcome() {
    const ov = $('overlay'); ov.hidden = false; ov.replaceChildren();
    const box = h('div', { class: 'welcome' });
    const firstTime = !(S.data && S.data.lang);
    const paint = () => {
      const lng = (code, label) => h('button', { type: 'button', class: 'welcome__lang' + (S.lang === code ? ' is-on' : ''),
        on: { click: async () => { S.lang = code; await call('set_language', code); renderChrome(); paint(); } } },
        h('b', { text: label }), h('small', { text: code === 'es' ? 'Español' : 'English' }));
      box.replaceChildren(...[
        h('img', { class: 'welcome__coin', src: window.FX.reduced.matches ? 'assets/logo_moneda_estatica.png' : 'assets/logo_moneda.webp', alt: '' }),
        h('img', { class: 'welcome__marca', src: 'assets/marca.webp', alt: 'SpanishWorld PZ Launcher' }),
        h('h1', { text: t('welcome.title') }),
        h('p', { text: firstTime ? t('welcome.sub') : t('welcome.back') }),
        firstTime ? h('div', { class: 'welcome__langs' }, lng('es', 'ES'), lng('en', 'EN')) : null,
        hexButton(t('welcome.enter'), 'play', async () => {
          if (S.data && !S.data.lang) await call('set_language', S.lang);
          ov.hidden = true; ov.replaceChildren(); render();
        })].filter(Boolean));
      fitHex(box);
    };
    ov.append(box); paint();
  }

  function topBanner(d) {
    const old = $('crash');
    if (d.update && d.update.ready) { if (old) old.remove(); return; }
    const priorities = { critical: 3, warn: 2, info: 0 };
    const notices = activeNotices(d).map((notice, index) => ({ kind: 'notice', notice, index }));
    const choices = notices.slice();
    if (d.crash && S.view !== 'support') choices.push({ kind: 'crash', notice: {
      id: 'crash', level: 'warn', title: '', body: t('crash.text')
    }, index: notices.length });
    choices.sort((a, b) => {
      const score = (x) => x.notice.id === 'maintenance' ? 4 : x.kind === 'crash' ? 1 : (priorities[x.notice.level] || 0);
      return score(b) - score(a) || a.index - b.index;
    });
    const chosen = choices[0];
    if (!chosen) { if (old) old.remove(); return; }
    const n = chosen.notice;
    const signature = [n.id || '', n.title || '', n.body || ''].join('\n');
    if (S.dismissedNotice === signature) { if (old) old.remove(); return; }
    const more = notices.length - (chosen.kind === 'notice' ? 1 : 0);
    const level = n.id === 'maintenance' || n.level === 'critical' ? 'critical' : n.level === 'warn' ? 'warn' : 'info';
    const bar = h('div', { id: 'crash', class: 'upd upd--' + level, role: 'status' },
      ico(chosen.kind === 'crash' ? 'headset' : level === 'critical' ? 'alert' : 'info', 'upd__ico'),
      h('span', { class: 'upd__text', text: [n.title, n.body].filter(Boolean).join(' · ') }),
      chosen.kind === 'crash' ? h('button', { class: 'upd__btn', type: 'button', text: t('crash.support'), on: { click: async () => {
        await call('dismiss_crash'); S.data.crash = null; bar.remove(); navigate('support');
      } } }) : null,
      more > 0 ? h('button', { class: 'notice__count', type: 'button', title: t('srv.more'), text: '+' + more,
        on: { click: () => navigate('server') } }) : null,
      h('button', { class: 'upd__x', type: 'button', 'aria-label': t('crash.close'), text: '×', on: { click: async () => {
        if (chosen.kind === 'crash') { await call('dismiss_crash'); S.data.crash = null; } else S.dismissedNotice = signature;
        bar.remove();
      } } }));
    if (old) { bar.style.animation = 'none'; old.replaceWith(bar); } else $('app').append(bar);
  }

  /* aviso de actualizacion descargada (el motor ya ha verificado la firma) */
  function updateBanner(d) {
    const old = $('upd');
    if (!d.update || !d.update.ready) { if (old) old.remove(); return; }
    const bar = h('div', { id: 'upd', class: 'upd', role: 'status' },
      ico('download', 'upd__ico'),
      h('span', { text: t('upd.ready', { v: d.update.version }) }),
      h('button', { class: 'upd__btn', type: 'button', text: t('upd.btn'), on: { click: async () => {
        const r = await call('apply_update');
        if (!r || !r.ok) toast(r && r.error === 'busy' ? t('upd.busy') : t('err.generic'), 'bad');
      } } }));
    if (old) { bar.style.animation = 'none'; old.replaceWith(bar); } else $('app').append(bar);
  }

  /* la descarga va en segundo plano: se pregunta cada 5 s (hasta 3 min) para avisar en cuanto este lista */
  function watchUpdate(left) {
    if (left <= 0 || (S.data.update && S.data.update.ready)) return;
    setTimeout(async () => {
      const u = await call('get_update');
      if (u && u.ready) { S.data.update = u; updateBanner(S.data); topBanner(S.data); return; }
      watchUpdate(left - 1);
    }, 5000);
  }

  /* estado del servidor: se refresca solo cada 30 s */
  async function refreshServerNow() {
    if (document.hidden) return;
    const server = await call('get_server');
    if (!server || server.error) return;
    S.data.server = server;
    watchServer(server);
    for (const el of document.querySelectorAll('.srv')) el.replaceWith(serverChip(S.data));
    if (S.view === 'home' || S.view === 'server') render();
  }
  const canPlayNow = (s) => s && s.state === 'up' && !(s.next_restart_at && new Date(s.next_restart_at).getTime() - Date.now() < 15 * 60000);

  function watchServer(s) {
    if (s.next_restart_at) {
      const left = new Date(s.next_restart_at).getTime() - Date.now();
      if (left > 0 && left <= 10 * 60000 && S.warned !== s.next_restart_at) {
        S.warned = s.next_restart_at;
        toast(t('alert.restartSoon', { min: Math.max(1, Math.round(left / 60000)) }), 'info');
        call('alert_window');
      }
    }
    const wasDown = S.wasDown;
    S.wasDown = s.state !== 'up';
    if (wasDown && s.state === 'up' && !S.autoJoin) { toast(t('alert.back'), 'ok'); call('alert_window'); }
    if (S.autoJoin && canPlayNow(s) && (!S.autoSince || s.since !== S.autoSince)) {
      S.autoJoin = false;
      call('alert_window');
      navigate('home');
      doPlay();
    }
  }

  function autoJoinButton(d) {
    const s = d.server || {};
    if (!s.state || (canPlayNow(s) && !S.autoJoin)) return null;
    return h('button', { class: 'autojoin' + (S.autoJoin ? ' is-on' : ''), type: 'button', text: t(S.autoJoin ? 'auto.waiting' : 'auto.join'),
      on: { click: () => { S.autoJoin = !S.autoJoin; S.autoSince = S.autoJoin ? s.since : null; if (S.autoJoin) toast(t('auto.help'), 'info'); render(); } } });
  }

  function onlinePanel() {
    const box = h('div', { class: 'online' });
    const paint = (r) => {
      if (!r) { box.replaceChildren(h('span', { class: 'note', text: t('mods.loading') })); return; }
      if (r.error) { box.replaceChildren(h('span', { class: 'note', text: t(r.error === 'no_account' ? 'online.need' : 'mods.' + r.error) })); return; }
      const list = r.jugadores || [];
      box.replaceChildren(h('b', { text: t('online.title', { n: list.length }) }), ...(list.length ? list.map((name) => h('span', { text: name })) : [h('em', { text: t('online.none') })]));
    };
    paint(S.online);
    if (!S.online || Date.now() - (S.onlineAt || 0) > 55000) {
      S.onlineAt = Date.now();
      call('community_online').then((r) => { S.online = r || { error: 'unavailable' }; paint(S.online); });
    }
    return box;
  }

  function newsStrip(d) {
    let bar = $('news');
    if (!bar) { bar = h('footer', { id: 'news', class: 'news' }); $('app').append(bar); }
    const social = () => ['youtube', 'instagram', 'tiktok', 'discord'].filter((k) => d.links && d.links[k]).map((k) =>
      h('button', { type: 'button', class: 'news__item news__item--link', on: { click: () => call('open_url', d.links[k]) } },
        h('b', { text: t('news.follow') }), h('span', { text: k.charAt(0).toUpperCase() + k.slice(1) })));
    const items = (S.news && S.news.items) || [];
    const key = JSON.stringify([S.lang, items.slice(0, 4).map((n) => [n.titulo, n.url]), d.links]);
    if (bar.dataset.key !== key) bar.replaceChildren(...(items.length ? items.slice(0, 4).map((n) => h('button', { type: 'button', class: 'news__item', title: n.titulo, on: { click: () => call('open_url', n.url) } },
      n.imagen ? h('img', { src: n.imagen, alt: '' }) : null,
      h('span', { class: 'news__txt' }, h('b', { text: n.red === 'youtube' ? 'YouTube' : t('news.notice') }), h('span', { text: n.titulo })))) : social()));
    bar.dataset.key = key;
    if (d.community_available && d.has_account && (!S.newsAt || Date.now() - S.newsAt > 900000)) {
      S.newsAt = Date.now();
      call('community_news').then((r) => { if (r && r.items && r.items.length) { S.news = r; newsStrip(d); } });
    }
  }

  function serverRefresh() {
    clearInterval(S.srvTimer);
    refreshServerNow();
    S.srvTimer = setInterval(refreshServerNow, 30000);
  }

  /* ---------- render ---------- */
  function render() {
    const d = S.data; if (!d) return;
    renderChrome();
    updateBanner(d);
    topBanner(d);
    newsStrip(d);
    const v = $('view');
    const views = { home: viewHome, install: viewInstall, account: viewAccount, community: viewCommunity, repair: viewRepair, support: viewSupport, server: viewServer, wiki: viewWiki };
    const tab = S.view === 'community' ? S.view + ':' + S.communitySection : S.view;
    v.classList.toggle('is-same', v.dataset.tab === tab);
    v.replaceChildren(views[S.view](d));
    v.dataset.view = S.view;
    v.dataset.tab = tab;
    applyBars();
    fitHex();
  }

  /* ---------- arranque ---------- */
  function wireChrome() {
    for (const b of $('lang').querySelectorAll('button')) {
      b.addEventListener('click', async () => { S.lang = b.dataset.lang; await call('set_language', S.lang); render(); });
    }
    $('btn-music').addEventListener('click', () => window.FX.music.toggle());
    window.FX.music.onchange = renderChrome;
    $('btn-min').addEventListener('click', () => call('window_minimize'));
    $('btn-max').addEventListener('click', () => call('window_maximize'));
    window.addEventListener('keydown', (e) => { if (e.key === 'F11') { e.preventDefault(); call('window_maximize'); } });
    $('btn-close').addEventListener('click', () => call('window_close'));
    document.addEventListener('pointerdown', () => window.FX.music.start(), { once: true });
    for (const ev of ['dragover', 'drop']) document.addEventListener(ev, (e) => e.preventDefault());
    document.addEventListener('click', (e) => { const a = e.target.closest('a'); if (a) e.preventDefault(); });
  }
  /* La escala conserva la legibilidad y el eje sobrante amplía el lienzo lógico para cubrir la ventana. */
  function fit() {
    const sc = Math.min(window.innerWidth / 1100, window.innerHeight / 752);
    const app = $('app');
    const logicalWidth = window.innerWidth / sc;
    const logicalHeight = window.innerHeight / sc;
    app.style.width = logicalWidth + 'px';
    app.style.height = logicalHeight + 'px';
    app.style.setProperty('--app-scale', sc);
    app.style.setProperty('transform', 'scale(' + sc + ')');
    if (S.av && S.av.view) S.av.view.draw();
  }
  async function boot() {
    fit(); window.addEventListener('resize', fit);
    wireChrome();
    await refresh();
    if (!S.data) { $('view').append(h('p', { class: 'note note--warn', text: t('err.generic') })); return; }
    S.lang = S.data.lang || 'es';
    if (S.data.has_account) S.data.account_check = await call('check_account');
    const want = q.get('screen');
    if (want === 'collection') {
      S.view = 'install';
      await call('start_install', {});
      S.progress = await call('get_progress'); render();
      for (let i = 0; i < 4; i++) { S.progress = await call('get_progress'); if (S.progress.waiting_subscription) break; await new Promise((r) => setTimeout(r, 700)); }
      pollProgress();
    } else if (want) S.view = want;
    if (S.data.install_running) { S.progress = await call('get_progress'); pollProgress(); }
    render();
    $('app').classList.remove('booting');
    window.FX.matrix.start();
    if (!want) welcome();
    serverRefresh();
    watchUpdate(36);
    if (want === 'repair') startRepair();
  }
  boot();
})();
