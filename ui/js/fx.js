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
      this.master.gain.value = 0.07;
      const lp = this.ctx.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 2600;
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
    schedule() {
      // 65 BPM, corcheas de ~0,46 s; motivo menor y repetitivo, pocas notas
      const beat = 60 / 65 / 2;
      const lead = [440, 0, 523.25, 0, 493.88, 0, 0, 0, 440, 0, 392, 0, 415.3, 0, 0, 0];
      const bass = [55, 55, 55, 55, 52, 52, 49, 49];
      while (this.next < this.ctx.currentTime + 0.4) {
        const s = this.step % 64;
        if (s % 8 === 0) this.fm(bass[(s / 8) % 8], this.next, beat * 7.5, 0.5, 1.2, 0.5);
        const n = lead[s % 16];
        if (n && (s < 32 || s % 4 === 0)) this.fm(n / 2, this.next, beat * 3.5, 3.01, 1.6, 0.18);
        if (s % 16 === 12) this.fm(1760, this.next, 0.9, 7.03, 0.4, 0.03);
        this.next += beat;
        this.step++;
      }
      this.timer = setTimeout(() => this.schedule(), 120);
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

  window.FX = { matrix, Zombie, music, reduced };
})();
