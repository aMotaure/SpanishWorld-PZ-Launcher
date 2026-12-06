/* Simulador del backend para abrir la interfaz en un navegador (sin pywebview).
   Parametros: ?screen=home|install|account|repair|support|server|collection ?ready=1 ?verified=0
   ?lowram=1 ?nogame=1 ?fail=1 ?first=1 ?update=1 */
'use strict';
(function () {
  const q = new URLSearchParams(location.search);
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const STEPS = ['checks', 'collection', 'zombiebuddy', 'ram', 'approvals', 'modorder', 'account', 'verify'];
  const ready = q.get('ready') === '1';
  const lowram = q.get('lowram') === '1';
  const nogame = q.get('nogame') === '1';
  const st = {
    lang: q.get('first') === '1' ? null : 'es',
    account: { username: ready ? 'Superviviente' : '', remember: true, has_password: ready },
    account_check: ready ? { result: 'ok', hours: 42.5 } : null,
    progress: null, repair: { running: false, items: [], summary: '' }, timer: null
  };
  const missingMods = [
    { id: '1', name: 'Authentic Z - Lite' }, { id: '2', name: 'Vehicle Repair Overhaul' },
    { id: '3', name: '<img src=x onerror=alert(1)>' }, { id: '4', name: '"><script>alert(2)</script>' },
    { id: '5', name: 'Bandits NPC (B42)' }, { id: '6', name: 'Lifestyle: Hobbies' }
  ];
  function state() {
    return {
      version: '1.2.0', lang: st.lang, first_run: !st.lang,
      crash: q.get('crash') === '1' && !st.crashSeen ? 1796116151 : null,
      update: { ready: q.get('update') === '1', version: q.get('update') === '1' ? '1.1.5' : null },
      system: { cpu: 'AMD Ryzen 9 7950X3D', gpu: 'NVIDIA GeForce RTX 4070 Ti SUPER', vram_gb: 16,
        ram_gb: lowram ? 12 : 32, os: 'Windows 11 Pro (64 bits)', disk_free_gb: 312, disk_total_gb: 931,
        cpu_cores: 16, cpu_threads: 32 },
      game: { found: !nogame, path: nogame ? null : 'D:\\SteamLibrary\\steamapps\\common\\ProjectZomboid',
        running: false, auto: true },
      steam: { running: true }, zb: { installed: ready, version: ready ? '2.3.4' : null },
      ram: { recommended: { xms: 4, xmx: lowram ? 6 : 12 }, options: [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 18, 20, 24, 26],
        current: ready ? { xms: 4, xmx: 12 } : null, max: lowram ? 6 : 26, low_ram: lowram },
      mods: { total: 65, done: ready ? 65 : 0 },
      account: Object.assign({}, st.account), has_account: st.account.has_password,
      suggestions_available: true, community_available: true,
      ready_to_play: ready || (st.progress && st.progress.ok === true),
      install_running: !!(st.progress && st.progress.running),
      server: { name: 'Spanish World', host: 'spanishworld.ddns.net', port: 16261, online: true, players: 14,
        max_players: 60, verified: q.get('verified') === '0' ? false : true, state: 'up',
        next_restart_at: new Date(Date.now() + 42 * 60000).toISOString(), maintenance: { active: false },
        notices: [{ id: 'mock-1', level: 'info', title: 'Próximo evento', body: 'Consulta Discord para los detalles.', link: 'discord' }],
        game_version: '42.22', mod_count: 313, loaded_at: new Date(Date.now() - 3 * 3600000).toISOString(),
        pending: [], source: 'api', age_s: 30 },
      links: { discord: 'https://discord.gg/XVmdp2uetP', youtube: 'https://www.youtube.com/@SpanishWorld2026',
        instagram: 'https://www.instagram.com/spanishworldw/', tiktok: 'https://www.tiktok.com/@spanishworldserver' }
    };
  }
  function newProgress() {
    return { running: true, finished: false, ok: null, error: null, failed_step: null, percent: 0,
      steps: STEPS.map((k) => ({ key: k, status: 'pending', detail: '' })), waiting_subscription: false,
      mods: { done: 0, total: 65, missing: missingMods.slice() }, log: [] };
  }
  async function runInstall() {
    const p = st.progress;
    for (let i = 0; i < STEPS.length; i++) {
      p.steps[i].status = 'running';
      p.percent = Math.round((i / STEPS.length) * 100);
      if (STEPS[i] === 'collection') {
        p.waiting_subscription = true;
        for (let d = 0; d <= 65; d += 5) {
          if (st.confirmed) d = 65;
          p.mods.done = d; p.mods.missing = d >= 65 ? [] : missingMods.slice(0, Math.max(1, Math.round((65 - d) / 11)));
          p.percent = Math.round(((i + d / 65) / STEPS.length) * 100);
          await wait(700);
        }
        p.waiting_subscription = false;
      } else {
        await wait(900);
      }
      if (q.get('fail') === '1' && STEPS[i] === 'ram') {
        p.steps[i].status = 'error'; p.steps[i].detail = 'Cierra Project Zomboid antes de continuar.';
        Object.assign(p, { running: false, finished: true, ok: false, error: p.steps[i].detail, failed_step: 'ram' });
        return;
      }
      p.steps[i].status = 'done';
      p.steps[i].detail = 'OK';
      p.log.push('[SW] ' + STEPS[i] + ': correcto');
    }
    Object.assign(p, { running: false, finished: true, ok: true, percent: 100 });
  }
  const repairItems = [
    { check: 'Mods Java sin verificar', status: 'error', detail: '1 mods Java han cambiado y aún no los ha validado el equipo de Spanish World (SW_RoomGuard). No se aprueban solos: ZombieBuddy te preguntará al abrir el juego.' },
    { check: 'Cuenta', status: 'error', detail: 'Aún no has puesto tu usuario y contraseña en la pestaña Cuenta.' },
    { check: 'Orden de mods', status: 'fixed', detail: 'Mods del servidor puestos en su orden (tus mods extra se conservan).' },
    { check: 'Memoria RAM', status: 'fixed', detail: 'Ajustada a 4-12 GB.' },
    { check: 'Juego', status: 'ok', detail: 'D:\\SteamLibrary\\steamapps\\common\\ProjectZomboid' },
    { check: 'Mods de la colección', status: 'ok', detail: '65 mods descargados y al día.' },
    { check: 'ZombieBuddy', status: 'ok', detail: 'Versión 2.3.4 bien instalada.' },
    { check: 'Opciones de lanzamiento de Steam', status: 'ok', detail: 'Sin conflictos.' },
    { check: 'Aprobaciones de ZombieBuddy', status: 'ok', detail: '10 mods Java aprobados.' },
    { check: 'Espacio en disco', status: 'ok', detail: '312 GB libres.' },
    { check: '<b>Nombre raro</b>', status: 'ok', detail: '<script>alert(3)</script> se ve como texto' }
  ];
  const api = {
    get_state: async () => { await wait(120); return state(); },
    get_server: async () => { await wait(60); return state().server; },
    set_language: async (l) => { st.lang = l === 'en' ? 'en' : 'es'; return { ok: true }; },
    start_install: async () => { st.confirmed = false; st.progress = newProgress(); runInstall(); return { ok: true }; },
    get_progress: async () => JSON.parse(JSON.stringify(st.progress || newProgress())),
    confirm_subscribed: async () => { st.confirmed = true; return { ok: true }; },
    cancel_install: async () => ({ ok: true }),
    open_collection: async () => ({ ok: true }),
    save_account: async (u, p, r) => {
      await wait(250);
      if (!u) return { ok: false, error: 'Escribe un nombre de usuario.' };
      if (!p && !st.account.has_password) return { ok: false, error: 'Escribe una contraseña.' };
      st.account = { username: u, remember: !!r, has_password: true }; return { ok: true };
    },
    check_account: async () => st.account.has_password ? { result: 'ok', hours: 42.5 } : null,
    suggestions_list: async () => ({ yo: { horas: 42.5, min_horas: 50, puede: false, staff: false }, mods: [
      { id: 1, titulo: 'Common Sense', preview_data: null, subs: 1860000, tags: ['Build 42'], build: '42', a_favor: 84,
        en_contra: 3, mi_voto: 0, estado: 'estudio', motivo: 'Revisando compatibilidad.', autor: 'Superviviente', fecha: '2026-12-02',
        n_comentarios: 1, comentarios: [{ id: 1, autor: 'Motta', texto: 'Lo estamos probando.', fecha: '2026-12-02' }], ya_instalado: false }
    ] }),
    suggestions_propose: async () => ({ ok: true, id: 1 }),
    suggestions_vote: async () => ({ ok: true }), suggestions_comment: async () => ({ ok: true }),
    suggestions_state: async () => ({ ok: true }), suggestions_delete: async () => ({ ok: true }),
    community_ranking: async () => {
      const board = (n, base) => ({ top: Array.from({ length: n }, (_, i) => ({ posicion: i + 1, jugador: ['Lena', 'Cuty', 'Red_Death', 'Tony Jules', 'Joseph FIR'][i % 5] + (i > 4 ? ' ' + i : ''), valor: base - i * 7 })), yo: { posicion: 12, jugador: 'Superviviente', valor: 120 }, total: 111 });
      return { temporada: 'Temporada 3', categorias: { zombis: board(25, 4820), horas_sobrevividas: board(25, 3186), muertes: board(25, 190), distancia_km: board(25, 1450), tiempo_jugado_horas: board(25, 228) } };
    },
    community_profile: async (player) => ({ ficha: { jugador: player || 'Superviviente', horas_sobrevividas: 983, muertes: 2, tiempo_jugado_horas: 67, profesion: 'Carpintero', perks: { Aiming: 7, Reloading: 10, Axe: 3, LongBlade: 9, Woodwork: 8, Fitness: 4, Strength: 6, Farming: 5, Doctor: 9, Fishing: 1 }, rasgos: ['Fuerte', 'Valiente', 'Madrugador'], ropa: ['Chaqueta militar', 'Pantalón vaquero', 'Botas'], arma_favorita: { nombre: 'Katana', bajas: 214 }, puestos: { muertes: { posicion: 12, total: 71 }, tiempo_jugado_horas: { posicion: 20, total: 111 } } }, propia: !player || player === 'Superviviente', visible: false }),
    review_jars: async () => ({ ok: true, forgotten: 0, jars: [{ mod_id: 'vce', hash: 'x', name: 'Vanilla Camera Expanded', author: 'jeo', file: 'VCE.jar', changed: 1796244000, verified: true, current: false, url: 'https://steamcommunity.com/' }] }),
    avatar_prepare: async () => ({ ok: true }),
    avatar_scene: async () => ({ ok: false, error: 'sin_ropa' }),
    viewpoint_remove: async () => ({ ok: true, removed: [] }),
    viewpoint_state: async () => ({ ok: true, mods: [
      { id: 'Viewpoint', workshop_id: '1', name: 'Project Viewpoint', mb: 36, recommended: true, partial: false, requires: [], downloaded: true, active: true },
      { id: 'DGVWindows3D', workshop_id: '2', name: 'Ventanas 3D', mb: 86, recommended: true, partial: false, requires: ['Viewpoint'], downloaded: true, active: false },
      { id: 'ViewpointFences', workshop_id: '3', name: 'Vallas y portones 3D', mb: 172, recommended: false, partial: false, requires: ['Viewpoint'], downloaded: false, active: false },
      { id: 'ImmersiveDriving', workshop_id: '4', name: 'Conducción inmersiva', mb: 1, recommended: false, partial: true, requires: ['Viewpoint'], downloaded: true, active: false },
    ] }),
    viewpoint_download: async () => ({ ok: true, missing: 0 }),
    viewpoint_progress: async () => ({ running: false, finished: true, ok: true, error: null, done: 0, total: 0, mb: 0 }),
    viewpoint_apply: async (ids) => ({ ok: true, active: ids, jars: [] }),
    save_textures: async () => ({ ok: true, running: false }),
    save_ram: async () => ({ ok: true, applied: true }),
    decide_jar: async () => ({ ok: true }),
    community_news: async () => ({ items: [{ red: 'youtube', titulo: 'OPERACIÓN CEREBRO | La batalla por nuestra libertad', url: 'https://www.youtube.com/watch?v=abc123', fecha: '2026-10-18', imagen: null }, { red: 'aviso', titulo: 'Evento el sábado a las 22:00', url: 'https://discord.gg/x', fecha: '', imagen: null }, { red: 'youtube', titulo: 'Spanish World', url: 'https://www.youtube.com/watch?v=def456', fecha: '2026-10-03', imagen: null }] }),
    community_online: async () => ({ jugadores: ['Manfred', 'Joseph FIR', 'Xinaski', 'Neiflesh'] }),
    alert_window: async () => ({ ok: true }),
    community_clothes_visibility: async () => ({ ok: true }),
    community_visibility: async (show) => ({ ok: true, mostrar: show }),
    community_rules: async () => ({ texto: '# Normas del servidor SpanishWorld\n\nBienvenido a SpanishWorld. Estas normas existen para que todos disfruten de la experiencia.\n\n## Convivencia\n- Respeta a todos los jugadores. No se tolera acoso, insultos ni discriminación.\n- El PvP solo está permitido en las zonas marcadas o mediante acuerdo entre ambas partes.\n- No destruyas ni saquees las bases de otros jugadores sin motivo de rol.\n- Si encuentras una base abandonada, respeta sus recursos durante al menos 7 días.\n\n## Construcción\n- Construye a una distancia razonable de otros jugadores (mínimo 15 tiles).\n- No bloquees carreteras, puentes ni puntos de interés con construcciones.\n- Las bases en zonas de exclusión serán eliminadas sin aviso.\n- Limpia los restos de construcciones abandonadas si dejas una zona.\n\n## Vehículos\n- Máximo 3 vehículos por jugador activo.\n- No abandones vehículos en medio de las carreteras.\n- Los vehículos abandonados más de 14 días pueden ser reclamados por otros.\n\n## Trampas y exploits\n- Está prohibido usar cualquier tipo de cheat, trainer o exploit.\n- No abuses de bugs del juego. Si encuentras uno, repórtalo en Discord.\n- Las cuentas con trampas serán baneadas permanentemente.\n\n## Comunicación\n- Usa el chat del juego con respeto. Sin spam ni mayúsculas excesivas.\n- El canal de radio 1 es para emergencias y coordinación general.\n- Para soporte, usa el canal #soporte de Discord.\n\n## Eventos\n- Los eventos del servidor se anuncian en Discord con antelación.\n- Durante los eventos, pueden aplicarse normas especiales temporales.\n- Participa con deportividad: ganar no es más importante que pasarlo bien.\n\nEl incumplimiento reiterado de estas normas puede resultar en sanciones temporales o permanentes.' }),
    play: async (ignoreMemory) => {
      if (q.get('jar') === '1') return { ok: false, error: 'jar_approval', jars: [{ mod_id: 'vce', hash: 'x', name: 'Vanilla Camera Expanded', author: 'jeo', file: 'VCE.jar', changed: 1796244000, url: 'https://steamcommunity.com/sharedfiles/filedetails/?id=3817699144' }] };
      if (!st.account.has_password) return { ok: false, error: 'need_account' };
      if (q.get('lowmem') === '1' && !ignoreMemory) return { ok: false, error: 'low_memory', free_gb: 9.4, need_gb: 18 };
      st.launch = { t0: Date.now(), forced: false };
      return { ok: true, watch: true };
    },
    get_launch: async () => {
      if (!st.launch) return { status: 'none' };
      const speed = Number(q.get('lsspeed') || 4);
      const e = (Date.now() - st.launch.t0) / 1000 * speed;
      const P = [['boot', 0, 0], ['mods', 8, 4], ['scripts', 45, 24], ['clothing', 50, 27], ['lua', 55, 30], ['models', 98, 55], ['booting', 150, 84], ['connecting', 163, 96]];
      let i = 0; while (i + 1 < P.length && e >= P[i + 1][1]) i++;
      const nxt = P[i + 1] || [null, P[i][1] + 5, 100];
      const pct = Math.round(P[i][2] + (nxt[2] - P[i][2]) * Math.min(0.95, (e - P[i][1]) / (nxt[1] - P[i][1])));
      const base = { phase: P[i][0], item: { key: 'mod', name: 'damnlib' }, percent: pct, elapsed: Math.round(e), expected: 164, lines: Math.round(e * 100) };
      if (q.get('lsfail') === '1' && e > 60) return Object.assign(base, { status: 'failed', error: 'closed' });
      if (st.launch.forced || P[i][0] === 'connecting') return Object.assign(base, { status: 'handoff', percent: 100 });
      return Object.assign(base, { status: 'loading' });
    },
    launch_show_game: async () => { if (st.launch) st.launch.forced = true; return { ok: true }; },
    launch_back: async () => { st.launch = null; return { ok: true }; },
    launch_restart_steam: async () => { await wait(1500); st.launch = { t0: Date.now(), forced: false }; return { ok: true, watch: true }; },
    start_repair: async () => {
      st.repair = { running: true, items: [], summary: '' };
      (async () => {
        for (const it of repairItems) { await wait(220); st.repair.items.push(it); }
        st.repair.running = false; st.repair.summary = '2 problemas arreglados. 2 cosas que tienes que revisar.';
      })();
      return { ok: true };
    },
    get_repair: async () => JSON.parse(JSON.stringify(st.repair)),
    collect_support_files: async () => {
      await wait(600);
      return { ok: true, folder: 'C:\\Users\\Jugador\\SpanishWorld Launcher\\Soporte\\2026-11-30_10-00-00',
        files: ['console.txt', 'DebugLog-2026-11-30.txt', 'ProjectZomboid64.json', 'default.txt', 'informe_launcher.txt'] };
    },
    open_folder: async () => ({ ok: true }),
    open_url: async () => ({ ok: true }),
    open_workshop: async () => ({ ok: true }),
    choose_game_dir: async () => ({ path: null }),
    window_maximize: () => ({ ok: true, full: false }),
    window_minimize: async () => ({ ok: true }),
    dismiss_crash: async () => { st.crashSeen = true; return { ok: true }; },
    get_update: async () => ({ ready: q.get('update') === '1', version: q.get('update') === '1' ? '1.1.5' : null }),
    apply_update: async () => ({ ok: true }),
    window_close: async () => ({ ok: true })
  };
  window.MOCK_API = api;
})();
