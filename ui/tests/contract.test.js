/* Pruebas de la interfaz: contrato con el backend y seguridad (node ui/tests/contract.test.js). */
'use strict';
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const root = path.join(__dirname, '..');
const read = (p) => fs.readFileSync(path.join(root, p), 'utf8');
const html = read('index.html');
const js = ['js/app.js', 'js/avatar.js', 'js/fx.js', 'js/mock.js', 'js/i18n.js', 'js/icons.js', 'js/wiki.js'].map((f) => [f, read(f)]);

// 1. CSP estricta presente y sin 'unsafe-inline' para scripts
const csp = (html.match(/Content-Security-Policy" content="([^"]+)"/) || [])[1];
assert.ok(csp, 'falta la meta CSP');
for (const d of ["default-src 'none'", "script-src 'self'", "connect-src 'none'", "object-src 'none'", "base-uri 'none'", "form-action 'none'"]) {
  assert.ok(csp.includes(d), 'CSP sin ' + d);
}
assert.ok(!/script-src[^;]*unsafe/.test(csp), 'CSP permite scripts inseguros');
// 2. sin scripts inline ni manejadores on* en el HTML
assert.ok(!/<script(?![^>]*\bsrc=)[^>]*>/i.test(html), 'script inline en index.html');
assert.ok(!/\son[a-z]+\s*=/i.test(html), 'atributo on* en index.html');
assert.ok(!/style\s*=/i.test(html), 'estilo inline en index.html (CSP style-src self)');
// 3. sin eval ni Function, ni innerHTML con datos: innerHTML solo recibe iconos constantes
for (const [f, src] of js) {
  assert.ok(!/\beval\s*\(|new Function\s*\(|setTimeout\s*\(\s*['"`]/.test(src), 'eval/Function en ' + f);
  for (const m of src.matchAll(/\.innerHTML\s*=\s*([^;]+);/g)) {
    assert.ok(/^\s*window\.ICON\(/.test(m[1]), f + ': innerHTML con algo que no es un icono constante -> ' + m[1].slice(0, 60));
  }
  assert.ok(!/insertAdjacentHTML\(\s*'afterbegin'\s*,\s*(?!window\.ICON\()/.test(src), f + ': insertAdjacentHTML sin icono');
  assert.ok(!/localStorage\.setItem\([^)]*(pass|pwd)/i.test(src), f + ': contrasena en localStorage');
}
// 4. contrato: todas las llamadas existen en el simulador (y en app.py, comprobado por Python)
const app = js.find(([f]) => f === 'js/app.js')[1];
const mock = js.find(([f]) => f === 'js/mock.js')[1];
const avatar = js.find(([f]) => f === 'js/avatar.js')[1];
const calls = new Set([...app.matchAll(/call\('([a-z_]+)'/g)].map((m) => m[1]));
for (const c of calls) assert.ok(new RegExp('(^|[^a-z_])' + c + ':', 'm').test(mock), 'el simulador no implementa ' + c);
assert.ok(calls.has('get_server'), 'la interfaz no usa el endpoint ligero get_server');
assert.ok(/async function refreshServerNow\(\)/.test(app), 'falta refresco inmediato del servidor');
assert.ok(/view === 'server'\) refreshServerNow\(\)/.test(app), 'entrar en Servidor no refresca el estado');
assert.ok(/refreshServerNow\(\);\s*S\.srvTimer = setInterval\(refreshServerNow, 30000\)/.test(app),
  'el servidor no se consulta al arrancar y cada 30 s');
assert.ok(!/\bfetch\s*\(/.test(app), 'la interfaz intenta acceder a red directamente');
for (const code of ['maintenance', 'restart_soon', 'server_updating']) {
  assert.ok(app.includes("r.error === '" + code + "'"), 'falta el aviso de juego ' + code);
}
assert.ok(calls.has('check_account'), 'la interfaz no comprueba la cuenta');
for (const name of ['suggestions_list', 'suggestions_propose', 'suggestions_vote', 'suggestions_comment', 'suggestions_state', 'suggestions_delete']) {
  assert.ok(calls.has(name), 'falta contrato de sugerencias: ' + name);
}
for (const name of ['community_ranking', 'community_profile', 'community_rules']) {
  assert.ok(calls.has(name), 'falta contrato de comunidad: ' + name);
}
assert.ok(/community_available/.test(app), 'Comunidad no depende de account_check');
assert.ok(calls.has('avatar_prepare'), 'Comunidad no inicia el indice del avatar en segundo plano');
for (const asset of ['com_sugerencias.webp', 'com_clasificacion.webp', 'com_ficha.webp', 'com_normas.webp',
  'com_medalla_oro.webp', 'com_medalla_plata.webp', 'com_medalla_bronce.webp', 'com_vacio.webp']) {
  assert.ok(app.includes(asset), 'falta recurso de comunidad: ' + asset);
}
assert.ok(!app.includes('com_muerte.webp'), 'com_muerte no debe usarse en el launcher');
assert.ok(/community_profile',\s*''/.test(app), 'la ficha propia no se solicita directamente con la cuenta verificada');
assert.ok(!/innerHTML[^\n]*normas|normas[^\n]*innerHTML/i.test(app), 'Normas usa innerHTML');
assert.ok(/suggestions_available/.test(app), 'la pestaña Sugerencias no depende de account_check');
assert.ok(/preview_data/.test(app), 'la interfaz no usa miniaturas data: entregadas por Python');
assert.ok(app.includes("r.error === 'bad_password'"), 'play no muestra contraseña equivocada');
assert.ok(app.includes("r.error === 'no_user'"), 'play no confirma la creación de usuario');
assert.ok(/call\('play',\s*ignoreMemory,\s*ignoreStatus,\s*true\)/.test(app), 'no_user no permite continuar tras confirmar');
// 5. paridad de idiomas
global.window = {};
eval(read('js/i18n.js')); // fichero propio de textos, solo en la prueba
const es = Object.keys(window.I18N.es).sort(); const en = Object.keys(window.I18N.en).sort();
assert.deepStrictEqual(es, en, 'ES y EN no tienen las mismas claves');
assert.strictEqual(window.LORE.es.length, window.LORE.en.length, 'lore ES/EN distinto');
for (const key of ['srv.restartIn', 'srvp.status', 'st.maintenance', 'play.enterAnyway', 'play.wait']) {
  assert.ok(es.includes(key), 'falta texto ' + key);
}
for (const key of ['acc.correct', 'acc.badPassword', 'acc.noUser', 'acc.noUserConfirm']) {
  assert.ok(es.includes(key), 'falta texto de comprobación ' + key);
}
for (const key of ['srvp.players', 'srvp.pending', 'srvp.live', 'srvp.saved', 'srvp.direct', 'time.todayAt', 'time.in']) {
  assert.ok(es.includes(key), 'falta texto humano ' + key);
}
assert.ok(app.includes("class: 'server-state server-state--'"), 'el estado no tiene punto de color por estado');
assert.ok(app.includes("class: 'server-pending'"), 'falta el aviso destacado de mods pendientes');
assert.ok(app.includes("class: 'server-source'"), 'falta el pie de procedencia de datos');
assert.ok(/minutes > 90 \? t\('srv\.restartInLong'/.test(app), 'el chip no usa horas para reinicios lejanos');
assert.ok(/maintenance\.active/.test(app) && app.includes("title: t('notice.maintenance')"),
  'mantenimiento activo no genera un aviso');
assert.ok(!app.includes('home--notice'), 'Inicio sigue creando una fila propia para los avisos');
assert.ok(/function topBanner\(d\)/.test(app), 'falta el aviso superior unificado');
assert.ok(/logicalWidth/.test(app) && /logicalHeight/.test(app), 'fit no amplía el tamaño lógico de #app');
for (const size of [[1100, 752], [1920, 1080], [2560, 1440]]) {
  assert.ok(read('tests/recorrido.py').includes(`"width": ${size[0]}, "height": ${size[1]}`), 'recorrido sin viewport ' + size.join('x'));
}
for (const key of ['av.auto', 'av.back', 'av.front']) assert.ok(es.includes(key), 'falta texto ' + key);
assert.ok(/professionName/.test(app) && /UI_prof_/.test(app), 'falta normalización de profesiones');
assert.ok(/setAuto/.test(app) && /setBack/.test(app), 'faltan controles de giro y espalda');
assert.ok(/is-active/.test(app), 'los controles del avatar no marcan el activo');
assert.ok(/devicePixelRatio/.test(avatar) && /pixelRatio/.test(avatar), 'canvas sin resolución adaptada a DPR y escala');
assert.ok(/LINEAR_MIPMAP_LINEAR/.test(avatar), 'texturas sin filtrado trilineal');
assert.ok(/setAuto/.test(avatar) && /setBack/.test(avatar), 'visor sin giro automático o vista trasera');
assert.ok(/critical:\s*3,\s*warn:\s*2,\s*info:\s*0/.test(app), 'falta la prioridad de avisos');
assert.ok(/S\.dismissedNotice\s*=\s*signature/.test(app), 'el aviso no se puede ocultar durante la sesion');
assert.ok(/navigate\('server'\)/.test(app) && /notice__count/.test(app), 'el contador no lleva a Servidor');
assert.ok(/function topBanner\(d\) \{[^}]*?if \(d\.update && d\.update\.ready\) \{[^}]*return;/.test(app),
  'el aviso superior no sustituye al aviso de cierre inesperado');
console.log('contract.test.js: OK (' + calls.size + ' llamadas, ' + es.length + ' textos)');
