/* Efectos: lluvia Matrix tenue, zombi obrero animado y musica. Todo se pausa con la ventana oculta. */
'use strict';
(function () {
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');

  /* ---------- Lluvia Matrix (solo bordes, muy tenue) ---------- */
  const matrix = {
    cv: null, ctx: null, cols: [], timer: null,
    start() {
      this.cv = document.getElementById('matrix');
      if (!this.cv || reduced.matches) return;
      this.ctx = this.cv.getContext('2d');
      this.cv.width = 1100; this.cv.height = 700;
      const xs = [];
      for (let x = 6; x < 110; x += 14) xs.push(x);
      for (let x = 994; x < 1096; x += 14) xs.push(x);
      for (let x = 160; x < 940; x += 46) xs.push(x);
      this.cols = xs.map((x) => ({ x, y: Math.random() * -700, speed: 1.2 + Math.random() * 2.2, top: x > 150 && x < 950 }));
      this.run();
      document.addEventListener('visibilitychange', () => (document.hidden ? this.stop() : this.run()));
    },
    run() { if (!this.ctx || this.timer) return; this.timer = setInterval(() => this.frame(), 70); },
    stop() { clearInterval(this.timer); this.timer = null; },
    frame() {
      const c = this.ctx;
      c.fillStyle = 'rgba(5,5,14,0.16)';
      c.fillRect(0, 0, 1100, 700);
      c.font = '12px "Red Hat Mono", monospace';
      for (const col of this.cols) {
        const limit = col.top ? 150 : 700;
        const ch = String.fromCharCode(0x30A0 + Math.floor(Math.random() * 90));
        const a = col.top ? 0.22 : 0.35;
        c.fillStyle = 'rgba(80,255,200,' + a + ')';
        c.fillText(Math.random() < 0.5 ? ch : String(Math.floor(Math.random() * 2)), col.x, col.y);
        col.y += col.speed * 6;
        if (col.y > limit + Math.random() * 200) col.y = Math.random() * -200;
      }
    }
  };

  /* ---------- Zombi obrero: tira de 12 fotogramas ---------- */
  const ZOMBIE_TIMES = [320, 150, 120, 200, 110, 70, 90, 120, 120, 110, 130, 300];
  function Zombie(canvas) {
    this.cv = canvas; this.ctx = canvas.getContext('2d'); this.frame = 0; this.acc = 0; this.last = 0;
    this.img = new Image(); this.raf = 0; this.alive = true;
    this.img.onload = () => { this.draw(); if (!reduced.matches) this.loop(0); };
    this.img.src = 'assets/zombi_12.webp';
  }
  Zombie.prototype.draw = function () {
    if (!this.img.naturalWidth) return;
    const cell = this.img.naturalHeight;
    const c = this.ctx;
    c.imageSmoothingEnabled = false;
    c.clearRect(0, 0, this.cv.width, this.cv.height);
    c.drawImage(this.img, this.frame * cell, 0, cell, cell, 0, 0, this.cv.width, this.cv.height);
  };
  Zombie.prototype.loop = function (t) {
    if (!this.alive) return;
    if (!document.hidden && this.cv.isConnected) {
      const dt = this.last ? t - this.last : 0;
      this.acc += dt;
      if (this.acc >= ZOMBIE_TIMES[this.frame]) {
        this.acc = 0; this.frame = (this.frame + 1) % 12; this.draw();
      }
    }
    this.last = t;
    if (!this.cv.isConnected) { this.alive = false; return; }
    this.raf = requestAnimationFrame((n) => this.loop(n));
  };

  /* ---------- Musica: pista propia (assets/musica.mp3) o terror Mega Drive sintetizado ---------- */
  const music = {
    ctx: null, master: null, timer: null, step: 0, next: 0, file: null, usingFile: false,
    muted: localStorage.getItem('sw-muted') === '1', onchange: null,
    start() {
      if (this.muted || this.ctx || this.usingFile) return;
      this.file = document.getElementById('music-file');
      if (this.file) {
        this.file.volume = 0.35;
        this.file.play().then(() => { this.usingFile = true; }).catch(() => this.synth());
        return;
      }
      this.synth();
    },
    synth() {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC || this.ctx) return;
      this.ctx = new AC();
      this.master = this.ctx.createGain();
      this.master.gain.value = 0.11;
      const lp = this.ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 6500;
      this.master.connect(lp).connect(this.ctx.destination);
      this.next = this.ctx.currentTime + 0.1;
      this.schedule();
    },
    // voz FM sencilla (portadora + moduladora), al estilo YM2612
    fm(freq, time, dur, ratio, index, vol) {
      const c = this.ctx;
      const car = c.createOscillator(); const mod = c.createOscillator(); const mg = c.createGain(); const g = c.createGain();
      car.frequency.value = freq; mod.frequency.value = freq * ratio; mg.gain.value = freq * index;
      mod.connect(mg).connect(car.frequency);
      g.gain.setValueAtTime(0, time);
      g.gain.linearRampToValueAtTime(vol, time + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0008, time + dur);
      car.connect(g).connect(this.master);
      car.start(time); mod.start(time); car.stop(time + dur + 0.05); mod.stop(time + dur + 0.05);
    },
    // onda cuadrada chiptune con envolvente corta
    sq(freq, time, dur, vol, type) {
      const c = this.ctx; const o = c.createOscillator(); const g = c.createGain();
      o.type = type || 'square'; o.frequency.value = freq;
      g.gain.setValueAtTime(0, time); g.gain.linearRampToValueAtTime(vol, time + 0.008);
      g.gain.exponentialRampToValueAtTime(0.0008, time + dur);
      o.connect(g).connect(this.master); o.start(time); o.stop(time + dur + 0.03);
    },
    noise(time, dur, vol, hp) {
      const c = this.ctx;
      if (!this.nbuf) {
        this.nbuf = c.createBuffer(1, c.sampleRate * 0.3, c.sampleRate);
        const d = this.nbuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
      }
      const src = c.createBufferSource(); src.buffer = this.nbuf;
      const f = c.createBiquadFilter(); f.type = 'highpass'; f.frequency.value = hp;
      const g = c.createGain(); g.gain.setValueAtTime(vol, time); g.gain.exponentialRampToValueAtTime(0.0008, time + dur);
      src.connect(f).connect(g).connect(this.master); src.start(time); src.stop(time + dur + 0.02);
    },
    kick(time) {
      const c = this.ctx; const o = c.createOscillator(); const g = c.createGain();
      o.frequency.setValueAtTime(140, time); o.frequency.exponentialRampToValueAtTime(42, time + 0.16);
      g.gain.setValueAtTime(0.55, time); g.gain.exponentialRampToValueAtTime(0.001, time + 0.22);
      o.connect(g).connect(this.master); o.start(time); o.stop(time + 0.25);
    },
    schedule() {
      // synthwave pixel a 100 BPM (semicorcheas): La m - Fa - Do - Sol, bajo pulsante, arpegio y melodia ligera
      const s16 = 60 / 100 / 4;
      const chords = [[220, 261.63, 329.63], [174.61, 220, 261.63], [261.63, 329.63, 392], [196, 246.94, 293.66]];
      const roots = [55, 43.65, 65.41, 49];
      const melody = [659.25, 0, 0, 587.33, 0, 0, 523.25, 0, 587.33, 0, 0, 0, 0, 0, 0, 0,
        523.25, 0, 0, 440, 0, 0, 392, 0, 440, 0, 0, 0, 0, 0, 0, 0,
        392, 0, 0, 440, 0, 0, 523.25, 0, 659.25, 0, 0, 587.33, 0, 0, 0, 0,
        587.33, 0, 0, 523.25, 0, 0, 493.88, 0, 392, 0, 0, 0, 0, 0, 0, 0];
      while (this.next < this.ctx.currentTime + 0.3) {
        const s = this.step % 256;           // 16 compases de 16 semicorcheas
        const bar = Math.floor(s / 16) % 4;
        const beat = s % 16;
        const ch = chords[bar];
        if (beat % 2 === 0) this.fm(roots[bar], this.next, s16 * 1.8, 1, 1.4, 0.32);           // bajo FM en corcheas
        this.sq(ch[beat % 3] * 2, this.next, s16 * 0.9, 0.035);                                // arpegio
        const phrase = Math.floor(s / 64);
        const m = melody[s % 64];
        if (m && phrase % 2 === 1) this.sq(m, this.next, s16 * 3.2, 0.05, 'triangle');      // melodia en frases alternas
        if (beat === 0 || beat === 8) this.kick(this.next);
        if (beat === 4 || beat === 12) this.noise(this.next, 0.14, 0.18, 1800);               // caja
        if (beat % 2 === 1) this.noise(this.next, 0.035, 0.05, 7000);                          // charles
        this.next += s16;
        this.step++;
      }
      this.timer = setTimeout(() => this.schedule(), 90);
    },
    stopAll() {
      if (this.usingFile && this.file) { this.file.pause(); this.usingFile = false; }
      if (this.ctx) { clearTimeout(this.timer); this.ctx.close(); this.ctx = null; }
    },
    toggle() {
      this.muted = !this.muted;
      localStorage.setItem('sw-muted', this.muted ? '1' : '0');
      if (this.muted) this.stopAll(); else this.start();
      if (this.onchange) this.onchange();
    }
  };
  document.addEventListener('visibilitychange', () => {
    if (music.ctx) (document.hidden ? music.ctx.suspend() : music.ctx.resume());
  });

  /* ---------- Efectos de sonido hover ---------- */
  const sfx = {
    ctx: null,
    _ensure() {
      if (this.ctx) return this.ctx;
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return null;
      this.ctx = new AC();
      return this.ctx;
    },
    _lastBlop: 0,
    blop() {
      if (reduced.matches || music.muted) return;
      const now = performance.now();
      if (now - this._lastBlop < 80) return;
      this._lastBlop = now;
      const c = this._ensure(); if (!c) return;
      if (c.state === 'suspended') c.resume();
      const t = c.currentTime;
      const o = c.createOscillator(); const g = c.createGain();
      const hp = c.createBiquadFilter();
      o.type = 'square'; o.frequency.value = 800;
      hp.type = 'highpass'; hp.frequency.value = 400;
      g.gain.setValueAtTime(0.03, t);
      g.gain.exponentialRampToValueAtTime(0.001, t + 0.03);
      o.connect(hp).connect(g).connect(c.destination);
      o.start(t); o.stop(t + 0.04);
    },
    _lastAction: 0,
    action() {
      if (reduced.matches || music.muted) return;
      const now = performance.now();
      if (now - this._lastAction < 120) return;
      this._lastAction = now;
      const c = this._ensure(); if (!c) return;
      if (c.state === 'suspended') c.resume();
      const t = c.currentTime;
      for (let i = 0; i < 3; i++) {
        const o = c.createOscillator(); const g = c.createGain();
        o.type = 'square'; o.frequency.value = [1000, 1200, 1500][i];
        g.gain.setValueAtTime(0.04, t + i * 0.05);
        g.gain.exponentialRampToValueAtTime(0.001, t + i * 0.05 + 0.03);
        o.connect(g).connect(c.destination);
        o.start(t + i * 0.05); o.stop(t + i * 0.05 + 0.04);
      }
    }
  };

  window.FX = { matrix, Zombie, music, reduced, sfx };
})();
