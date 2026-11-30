const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync(require('node:path').join(__dirname, '..', 'mock_api.js'), 'utf8');
const appSource = fs.readFileSync(require('node:path').join(__dirname, '..', 'app.js'), 'utf8');
const cssSource = fs.readFileSync(require('node:path').join(__dirname, '..', 'style.css'), 'utf8');
const htmlSource = fs.readFileSync(require('node:path').join(__dirname, '..', 'index.html'), 'utf8');
const sandbox = { window: {}, URLSearchParams, setTimeout, clearTimeout, Date, Promise, console };
vm.runInNewContext(source, sandbox);
const api = sandbox.window.launcherMock;

const catalogSource = fs.readFileSync(require('node:path').join(__dirname, '..', 'i18n', 'catalogs.js'), 'utf8');
const catalogSandbox = {window:{}};
vm.runInNewContext(catalogSource, catalogSandbox);
for (const language of ['es','en']) {
  const json = JSON.parse(fs.readFileSync(require('node:path').join(__dirname, '..', 'i18n', `${language}.json`), 'utf8'));
  assert.equal(JSON.stringify(json), JSON.stringify(catalogSandbox.window.catalogs[language]), `${language} JSON/catalog mismatch`);
}

(async () => {
  const state = await api.get_state();
  for (const key of ['version','lang','first_run','system','game','steam','zb','ram','mods','account','ready_to_play','install_running','server','links']) {
    assert.ok(key in state, `get_state lacks ${key}`);
  }
  assert.deepEqual(Array.from(state.ram.options), [2,4,6,8,12,16]);
  assert.equal(state.server.name, 'Spanish World');
  assert.equal(state.server.host, 'spanishworld.ddns.net');
  assert.equal(state.server.port, 16261);
  assert.equal(state.system.disk_free_gb, 312);
  assert.equal(state.system.disk_total_gb, 1000);
  assert.equal(state.system.cpu_cores, 16);
  assert.equal(state.system.cpu_threads, 32);
  assert.equal(state.game.path, 'D:\\SteamLibrary\\steamapps\\common\\ProjectZomboid');

  // V9: a strict CSP and event binding keep backend-capable UI surfaces inert.
  assert.match(htmlSource, /Content-Security-Policy/);
  for (const directive of ["default-src 'none'", "script-src 'self'", "connect-src 'none'", "object-src 'none'", "base-uri 'none'", "form-action 'none'"]) {
    assert.ok(htmlSource.includes(directive), `CSP lacks ${directive}`);
  }
  assert.doesNotMatch(htmlSource, /\son[a-z]+\s*=/i, 'index.html contains an inline event handler');
  assert.doesNotMatch(appSource, /\.onclick\s*=/, 'use addEventListener, not onclick properties');
  assert.doesNotMatch(appSource, /(?:eval|new\s+Function)\s*\(/, 'dynamic code execution is forbidden');
  assert.doesNotMatch(appSource, /(?:innerHTML|outerHTML)\s*=\s*`[^`]*\$\{(?!\s*(?:esc|escapeHtml)\s*\()/s,
    'template assigned to HTML contains an interpolation that is not visibly escaped');

  assert.match(cssSource, /grid-template-rows:\s*184px 94px 248px/);
  assert.match(cssSource, /\.home-dashboard[^}]*gap:\s*12px/);
  assert.match(cssSource, /\.home-row[^}]*min-height:\s*0/);
  assert.match(cssSource, /\.ready-seal[^}]*position:\s*static/);
  assert.match(appSource, /id="secondary-action"/);
  assert.match(appSource, /startRepair\(\)/);
  assert.match(appSource, /startInstall\(\)/);
  assert.match(appSource, /server\.port/);
  assert.match(appSource, /Todo listo/);
  assert.match(appSource, /repair-advice/);

  // V6: hardware values remain inside their weighted cards and expose full tooltips.
  assert.equal(state.system.cpu, 'AMD Ryzen 9 7950X3D 16-Core Processor');
  assert.equal(state.system.gpu, 'NVIDIA GeForce RTX 4070 Ti SUPER');
  assert.match(appSource, /class="spec-value" title="\$\{escapeHtml\(plainValue\)\}"/);
  assert.match(cssSource, /\.system-list[^}]*grid-template-columns:\s*minmax\(0,1\.35fr\) minmax\(0,1\.35fr\) minmax\(0,\.8fr\) minmax\(0,\.9fr\)/);
  assert.match(cssSource, /\.spec>div[^}]*min-width:\s*0/);
  assert.match(cssSource, /\.spec-value[^}]*overflow:\s*hidden[^}]*text-overflow:\s*ellipsis[^}]*white-space:\s*nowrap/);

  // V6: the collection guide is a pair of complete, localized flat illustrations.
  for (const token of ['workshop-illustration','modal-illustration','mod-thumb','neon-ring','guide-cursor']) {
    assert.match(appSource, new RegExp(token), `collection illustration lacks ${token}`);
  }
  assert.match(appSource, /tr\('workshopCollection'\)/);
  assert.match(appSource, /tr\('subscriptionQuestion'\)/);
  assert.match(appSource, /tr\('addSubscriptions'\)/);
  assert.match(appSource, /tr\('overwriteSubscriptions'\)/);
  assert.match(cssSource, /@keyframes\s+neonRing/);

  // V7: installation artwork rotates through all JPG loading images without eager loading.
  for (let image = 1; image <= 14; image++) {
    const filename = `carga_${String(image).padStart(2, '0')}.jpg`;
    assert.match(appSource, new RegExp(filename.replace('.', '\\.')), `carousel lacks ${filename}`);
  }
  assert.doesNotMatch(appSource, /carga_\d{2}\.png/);
  assert.match(appSource, /new Image\(\)/);
  assert.match(appSource, /visibilitychange/);
  assert.match(appSource, /prefers-reduced-motion/);
  assert.match(appSource, /CAROUSEL_INTERVAL\s*=\s*7000/);
  assert.match(appSource, /CAROUSEL_FADE\s*=\s*1500/);
  assert.match(appSource, /class="loading-carousel-dots"/);
  assert.match(cssSource, /\.loading-carousel-layer[^}]*transition:\s*opacity 1\.5s/);
  assert.match(cssSource, /@keyframes\s+loadingKenBurns/);
  assert.match(cssSource, /@media\(prefers-reduced-motion:reduce\)[^{]*\{[^}]*\.loading-carousel-layer/s);

  // V8: server lore owns the loading-art gallery; install uses a transparent canvas scene.
  assert.match(appSource, /server:renderServer/);
  assert.match(appSource, /id="zombie-canvas"/);
  assert.match(appSource, /imageSmoothingEnabled\s*=\s*false/);
  assert.match(appSource, /requestAnimationFrame/);
  assert.match(appSource, /logo_512\.png/);
  assert.match(appSource, /zombi-obrero-8\.png/);
  assert.match(appSource, /getImageData/);
  assert.match(appSource, /destination-out/);
  assert.match(appSource, /screen.*server/s);
  assert.match(cssSource, /\.synth-grid/);
  assert.match(cssSource, /\.neon-panel/);
  assert.match(cssSource, /\.home-dashboard[^}]*grid-template-rows:\s*184px 94px 248px/);
  for (const language of ['es','en']) {
    assert.equal(catalogSandbox.window.catalogs[language].nav.server, language === 'es' ? 'Servidor' : 'Server');
    assert.ok(catalogSandbox.window.catalogs[language].loreTitle);
    assert.ok(catalogSandbox.window.catalogs[language].loreParagraphs.length >= 5);
  }

  // V6: advanced options always use their spare vertical space for RAM guidance.
  assert.match(appSource, /d\.ram\.low_ram\?tr\('lowRam'\):tr\('ramGuidance'\)/);
  for (const language of ['es','en']) {
    assert.ok(catalogSandbox.window.catalogs[language].ramGuidance);
    assert.ok(catalogSandbox.window.catalogs[language].subscriptionQuestion);
  }

  const readySandbox = {window:{location:{search:'?ready=1'}}, URLSearchParams, setTimeout, clearTimeout, Date, Promise, console};
  vm.runInNewContext(source, readySandbox);
  const readyState = await readySandbox.window.launcherMock.get_state();
  assert.equal(readyState.ready_to_play, true);
  assert.equal(readyState.account.has_password, false);

  await api.set_language('es');
  assert.equal((await api.get_state()).first_run, false);
  assert.equal((await api.start_install({xms:4,xmx:12,game_dir:null})).ok, true);
  const progress = await api.get_progress();
  assert.deepEqual(Array.from(progress.steps, s => s.key),
    ['checks','collection','zombiebuddy','ram','approvals','modorder','account','verify']);
  for (const key of ['running','finished','ok','error','failed_step','percent','waiting_subscription','mods','log']) assert.ok(key in progress);
  const hostileNames = progress.mods.missing.map(mod => mod.name);
  assert.ok(hostileNames.includes('<img src=x onerror=alert(1)>'));
  assert.ok(hostileNames.includes('\"><script>alert(2)</script>'));

  assert.equal((await api.confirm_subscribed()).ok, true);
  assert.equal((await api.save_account('Survivor','secret',true)).ok, true);
  assert.equal((await api.start_repair()).ok, true);
  await new Promise(resolve => setTimeout(resolve, 1700));
  const repair = await api.get_repair();
  assert.equal(repair.items.length, 11);
  assert.ok(Array.isArray(repair.items));
  assert.ok(['ok','fixed','error'].includes(repair.items[0].status));

  const support = await api.collect_support_files();
  assert.equal(support.ok, true);
  assert.ok(support.files.length >= 2);
  for (const method of ['open_collection','cancel_install','play','open_folder','open_url','choose_game_dir','window_minimize','window_close']) {
    assert.equal(typeof api[method], 'function', `${method} missing`);
  }
  console.log('contract.test.js: all assertions passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
