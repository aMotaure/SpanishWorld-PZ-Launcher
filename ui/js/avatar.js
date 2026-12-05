/* Visor 3D del personaje: WebGL propio con esqueleto, suelo y camara contenida. */
(function () {
  'use strict';

  const VS = 'attribute vec3 p; attribute vec3 n; attribute vec2 t; uniform mat4 m; uniform mat3 r; varying vec3 vn; varying vec2 vt; varying vec3 vp;' +
    'void main(){ vn = r * n; vt = t; vp = p; gl_Position = m * vec4(p, 1.0); }';
  const FS = 'precision mediump float; uniform sampler2D s; uniform float flat_; uniform float dissolve; varying vec3 vn; varying vec2 vt; varying vec3 vp;' +
    'float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); }' +
    'void main(){ vec4 c = texture2D(s, vt); if (flat_ > 0.5) { gl_FragColor = c; return; } if (c.a < 0.35) discard;' +
    'if (dissolve < 0.99) { float h = hash(floor(vp.xy * 40.0 + vp.zz * 20.0));' +
    'float edge = smoothstep(dissolve - 0.08, dissolve, h); if (h > dissolve) discard;' +
    'c.rgb += vec3(0.1, 0.9, 1.0) * (1.0 - edge) * 0.7; }' +
    'vec3 nn=normalize(vn); float key=max(0.0,dot(nn,normalize(vec3(0.35,0.7,0.65))));' +
    'float fill=max(0.0,dot(nn,normalize(vec3(-0.6,0.25,0.5)))); float rim=pow(1.0-abs(nn.z),3.2);' +
    'float top=max(0.0,dot(nn,vec3(0.0,1.0,0.0)))*0.08;' +
    'vec3 lit=c.rgb*(0.55+0.45*key+0.18*fill+top)+vec3(0.06,0.20,0.26)*rim; gl_FragColor=vec4(lit,c.a); }';
  const LIMITS = { zoom: [0.9, 1.5], pitch: [-0.05, 0.4] };
  const HOME = { yaw: 0.3, pitch: 0.14, zoom: 1 };

  function image(src) {
    return new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = bad; i.src = src; });
  }

  function tinted(img, rgb) {
    const cv = document.createElement('canvas');
    cv.width = img.width; cv.height = img.height;
    const g = cv.getContext('2d');
    g.drawImage(img, 0, 0);
    g.globalCompositeOperation = 'multiply';
    g.fillStyle = 'rgb(' + rgb.map((v) => Math.round(v * 255)).join(',') + ')';
    g.fillRect(0, 0, cv.width, cv.height);
    g.globalCompositeOperation = 'destination-in';
    g.drawImage(img, 0, 0);
    return cv;
  }

  async function composed(layers, erase) {
    const imgs = [];
    for (const layer of layers) imgs.push(typeof layer === 'string' ? await image(layer) : tinted(await image(layer.src), layer.tint));
    const size = imgs.reduce((m, i) => Math.max(m, i.width), 4);
    const side = Math.min(1024, 2 ** Math.ceil(Math.log2(size)));
    const cv = document.createElement('canvas');
    cv.width = side; cv.height = side;
    const g = cv.getContext('2d');
    if (!imgs.length) { g.fillStyle = '#8a8a8a'; g.fillRect(0, 0, side, side); }
    imgs.forEach((i) => g.drawImage(i, 0, 0, side, side));
    /* el cuerpo no se ve debajo de las prendas que lo tapan */
    g.globalCompositeOperation = 'destination-out';
    for (const src of erase || []) g.drawImage(await image(src), 0, 0, side, side);
    return cv;
  }

  function floorImage() {
    const cv = document.createElement('canvas');
    cv.width = 512; cv.height = 512;
    return cv;
  }

  function mount(canvas) {
    const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: true });
    if (!gl) return null;
    const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const prog = gl.createProgram();
    gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS));
    gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(prog);
    gl.useProgram(prog);
    const loc = { p: gl.getAttribLocation(prog, 'p'), n: gl.getAttribLocation(prog, 'n'), t: gl.getAttribLocation(prog, 't') };
    const um = gl.getUniformLocation(prog, 'm');
    const ur = gl.getUniformLocation(prog, 'r');
    const uf = gl.getUniformLocation(prog, 'flat_');
    const ud = gl.getUniformLocation(prog, 'dissolve');
    const view = Object.assign({ parts: [], anims: {}, anim: 'quieto', start: 0, token: 0, running: false, dissolve: 1, dissolveStart: 0, panX: 0, panY: 0 }, HOME);
    function sfxDerez() {
      try {
        var ac = new (window.AudioContext || window.webkitAudioContext)();
        var t = ac.currentTime, dur = 1.6;
        var buf = ac.createBuffer(1, ac.sampleRate * dur, ac.sampleRate);
        var data = buf.getChannelData(0);
        for (var i = 0; i < data.length; i++) {
          var p = i / data.length;
          data[i] = (Math.random() * 2 - 1) * (1 - p * p) + Math.sin(2 * Math.PI * 220 * i / ac.sampleRate) * p * p;
        }
        var src = ac.createBufferSource(); src.buffer = buf;
        var f = ac.createBiquadFilter(); f.type = 'bandpass';
        f.frequency.setValueAtTime(300, t); f.frequency.exponentialRampToValueAtTime(2000, t + dur * 0.5);
        f.frequency.exponentialRampToValueAtTime(440, t + dur); f.Q.value = 3;
        var g = ac.createGain();
        g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.18, t + 0.2);
        g.gain.setValueAtTime(0.18, t + dur - 0.3); g.gain.linearRampToValueAtTime(0, t + dur);
        src.connect(f).connect(g).connect(ac.destination);
        src.start(t); src.stop(t + dur);
        src.onended = function () { ac.close(); };
      } catch (e) { /* audio no disponible */ }
    }

    const buffer = (values) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, values, gl.DYNAMIC_DRAW); return b; };
    function texture(img) {
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      return tex;
    }
    /* --- moneda 3D: disco con grosor --- */
    var COIN_R = 0.40, COIN_H = 0.025, COIN_SEG = 48;
    var floorCanvas = floorImage();
    function coinTex(img) {
      var tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      return tex;
    }
    /* cara superior: abanico de triangulos */
    var topP = [], topN = [], topT = [];
    for (var i = 0; i < COIN_SEG; i++) {
      var a0 = i / COIN_SEG * Math.PI * 2, a1 = (i + 1) / COIN_SEG * Math.PI * 2;
      topP.push(0, 0, 0);                                      topN.push(0, 1, 0); topT.push(0.5, 0.5);
      topP.push(COIN_R * Math.cos(a0), 0, COIN_R * Math.sin(a0)); topN.push(0, 1, 0); topT.push(0.5 + 0.5 * Math.cos(a0), 0.5 + 0.5 * Math.sin(a0));
      topP.push(COIN_R * Math.cos(a1), 0, COIN_R * Math.sin(a1)); topN.push(0, 1, 0); topT.push(0.5 + 0.5 * Math.cos(a1), 0.5 + 0.5 * Math.sin(a1));
    }
    var floorTop = { p: buffer(new Float32Array(topP)), n: buffer(new Float32Array(topN)),
      t: buffer(new Float32Array(topT)), tex: coinTex(floorCanvas), count: COIN_SEG * 3 };
    /* borde lateral: banda cilindrica */
    var sP = [], sN = [], sT = [];
    var edgeCv = document.createElement('canvas'); edgeCv.width = 64; edgeCv.height = 64;
    var eg = edgeCv.getContext('2d');
    var edgeGrad = eg.createLinearGradient(0, 0, 0, 64);
    edgeGrad.addColorStop(0, '#1a3040'); edgeGrad.addColorStop(0.3, '#0d1a24');
    edgeGrad.addColorStop(0.5, '#1e3848'); edgeGrad.addColorStop(0.7, '#0d1a24');
    edgeGrad.addColorStop(1, '#14252f');
    eg.fillStyle = edgeGrad; eg.fillRect(0, 0, 64, 64);
    for (var i = 0; i < COIN_SEG; i++) {
      var a0 = i / COIN_SEG * Math.PI * 2, a1 = (i + 1) / COIN_SEG * Math.PI * 2;
      var nx0 = Math.cos(a0), nz0 = Math.sin(a0), nx1 = Math.cos(a1), nz1 = Math.sin(a1);
      var u0 = i / COIN_SEG, u1 = (i + 1) / COIN_SEG;
      sP.push(COIN_R*nx0, 0, COIN_R*nz0,  COIN_R*nx0, -COIN_H, COIN_R*nz0,  COIN_R*nx1, -COIN_H, COIN_R*nz1);
      sN.push(nx0,0,nz0, nx0,0,nz0, nx1,0,nz1);
      sT.push(u0,1, u0,0, u1,0);
      sP.push(COIN_R*nx0, 0, COIN_R*nz0,  COIN_R*nx1, -COIN_H, COIN_R*nz1,  COIN_R*nx1, 0, COIN_R*nz1);
      sN.push(nx0,0,nz0, nx1,0,nz1, nx1,0,nz1);
      sT.push(u0,1, u1,0, u1,1);
    }
    var floorSide = { p: buffer(new Float32Array(sP)), n: buffer(new Float32Array(sN)),
      t: buffer(new Float32Array(sT)), tex: coinTex(edgeCv), count: COIN_SEG * 6 };
    /* cara inferior */
    var bP = [], bN = [], bT = [];
    for (var i = 0; i < COIN_SEG; i++) {
      var a0 = i / COIN_SEG * Math.PI * 2, a1 = (i + 1) / COIN_SEG * Math.PI * 2;
      bP.push(0, -COIN_H, 0); bN.push(0, -1, 0); bT.push(0.5, 0.5);
      bP.push(COIN_R * Math.cos(a1), -COIN_H, COIN_R * Math.sin(a1)); bN.push(0, -1, 0); bT.push(0.5, 0.5);
      bP.push(COIN_R * Math.cos(a0), -COIN_H, COIN_R * Math.sin(a0)); bN.push(0, -1, 0); bT.push(0.5, 0.5);
    }
    var floorBot = { p: buffer(new Float32Array(bP)), n: buffer(new Float32Array(bN)),
      t: buffer(new Float32Array(bT)), tex: floorSide.tex, count: COIN_SEG * 3 };
    image('assets/logo_moneda_estatica.png').then(function (logo) {
      view.floorLogo = logo;
      start();
    }).catch(function () {});

    /* huesos del instante actual, mezclando los dos fotogramas vecinos */
    function matrices(seconds) {
      let anim = view.anims[view.anim] || view.anims.quieto;
      if (!anim) return null;
      let at = Math.max(0, seconds - view.start);
      if (!anim.loop && at > anim.seconds) { view.anim = 'quieto'; view.start = seconds; anim = view.anims.quieto; at = 0; if (view.onPose) view.onPose('quieto'); }
      const n = anim.frames.length;
      const x = n < 2 ? 0 : ((at % anim.seconds) / anim.seconds) * (n - 1);
      const a = anim.frames[Math.floor(x)], b = anim.frames[Math.min(n - 1, Math.floor(x) + 1)], f = x - Math.floor(x);
      return a.map((v, i) => v + (b[i] - v) * f);
    }

    function skin(part, m) {
      const { pos, nor, bi, bw, outPos, outNor } = part;
      for (let v = 0; v < part.count; v++) {
        let px = 0, py = 0, pz = 0, nx = 0, ny = 0, nz = 0;
        const x = pos[v * 3], y = pos[v * 3 + 1], z = pos[v * 3 + 2], a = nor[v * 3], b = nor[v * 3 + 1], c = nor[v * 3 + 2];
        for (let k = 0; k < 4; k++) {
          const w = bw[v * 4 + k];
          if (!w) continue;
          const o = bi[v * 4 + k] * 12;
          px += w * (m[o] * x + m[o + 1] * y + m[o + 2] * z + m[o + 3]);
          py += w * (m[o + 4] * x + m[o + 5] * y + m[o + 6] * z + m[o + 7]);
          pz += w * (m[o + 8] * x + m[o + 9] * y + m[o + 10] * z + m[o + 11]);
          nx += w * (m[o] * a + m[o + 1] * b + m[o + 2] * c);
          ny += w * (m[o + 4] * a + m[o + 5] * b + m[o + 6] * c);
          nz += w * (m[o + 8] * a + m[o + 9] * b + m[o + 10] * c);
        }
        outPos[v * 3] = px; outPos[v * 3 + 1] = py; outPos[v * 3 + 2] = pz;
        outNor[v * 3] = nx; outNor[v * 3 + 1] = ny; outNor[v * 3 + 2] = nz;
      }
      gl.bindBuffer(gl.ARRAY_BUFFER, part.p); gl.bufferSubData(gl.ARRAY_BUFFER, 0, outPos);
      gl.bindBuffer(gl.ARRAY_BUFFER, part.n); gl.bufferSubData(gl.ARRAY_BUFFER, 0, outNor);
    }

    function paint(part) {
      for (const [name, size] of [['p', 3], ['n', 3], ['t', 2]]) {
        gl.bindBuffer(gl.ARRAY_BUFFER, part[name]);
        gl.enableVertexAttribArray(loc[name]);
        gl.vertexAttribPointer(loc[name], size, gl.FLOAT, false, 0, 0);
      }
      gl.bindTexture(gl.TEXTURE_2D, part.tex);
      gl.drawArrays(gl.TRIANGLES, 0, part.count);
    }

    function draw(now) {
      const seconds = (now === undefined ? performance.now() : now) / 1000;
      const cssWidth = canvas.clientWidth || 1, cssHeight = canvas.clientHeight || 1;
      const displayed = canvas.getBoundingClientRect();
      const appScale = displayed.width / cssWidth || 1;
      const pixelRatio = Math.min(2.5, Math.max(1, (window.devicePixelRatio || 1) * appScale));
      const w = Math.round(cssWidth * pixelRatio), h = Math.round(cssHeight * pixelRatio);
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.viewport(0, 0, w, h);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      const cy = Math.cos(view.yaw), sy = Math.sin(view.yaw), cx = Math.cos(view.pitch), sx = Math.sin(view.pitch);
      const r = [cy, sx * sy, -cx * sy, 0, cx, sx, sy, -sx * cy, cx * cy];
      const frame = view.anim === 'sentado' ? { scale: 1.78, center: 0.32 } :
        (view.anim === 'saludar' || view.anim === 'militar' || view.anim === 'aplaudir') ? { scale: 1.68, center: 0.49 } : { scale: 1.82, center: 0.49 };
      /* astas y sombreros altos: se aleja lo justo para que quepan */
      const k = view.zoom * frame.scale * Math.min(1, 0.51 / Math.max(0.01, view.top - 0.49)), kx = k * h / w, c = frame.center;
      const ty = -(r[4] * c), tz = -(r[5] * c);
      gl.uniformMatrix3fv(ur, false, r);
      gl.uniformMatrix4fv(um, false, [
        r[0] * kx, r[1] * k, -r[2] * 0.4, 0,
        r[3] * kx, r[4] * k, -r[5] * 0.4, 0,
        r[6] * kx, r[7] * k, -r[8] * 0.4, 0,
        view.panX * kx, ty * k + view.panY * k, -tz * 0.4, 1]);
      if (view.dissolveStart) {
        var t = Math.min(1, (seconds - view.dissolveStart) / 1.6);
        view.dissolve = t * t * (3 - 2 * t);
        if (t >= 1) { view.dissolve = 1; view.dissolveStart = 0; }
      }
      gl.uniform1f(ud, view.dissolve);
      gl.uniform1f(uf, 1);
      if (view.floorLogo) {
        var fg = floorCanvas.getContext('2d'), fc = 256, fr = 220;
        fg.clearRect(0, 0, 512, 512);
        fg.drawImage(view.floorLogo, fc - fr, fc - fr, fr * 2, fr * 2);
        var fvig = fg.createRadialGradient(fc, fc, 0, fc, fc, fr);
        fvig.addColorStop(0, 'rgba(0,0,0,0)');
        fvig.addColorStop(0.5, 'rgba(0,0,0,0)');
        fvig.addColorStop(0.8, 'rgba(0,0,0,0.3)');
        fvig.addColorStop(1, 'rgba(0,0,0,0.7)');
        fg.fillStyle = fvig; fg.fillRect(0, 0, 512, 512);
        /* mascara radial suave: borde difuminado en vez de corte duro */
        fg.globalCompositeOperation = 'destination-in';
        var mask = fg.createRadialGradient(fc, fc, fr * 0.85, fc, fc, fr);
        mask.addColorStop(0, 'rgba(255,255,255,1)');
        mask.addColorStop(1, 'rgba(255,255,255,0)');
        fg.fillStyle = mask; fg.fillRect(0, 0, 512, 512);
        fg.globalCompositeOperation = 'source-over';
        var hue1 = (seconds * 45) % 360, hue2 = (hue1 + 160) % 360;
        var ang = seconds * 0.6;
        fg.save(); fg.translate(fc, fc); fg.rotate(ang);
        fg.lineWidth = 2.5; fg.shadowBlur = 14;
        fg.strokeStyle = 'hsl(' + hue1 + ',100%,65%)';
        fg.shadowColor = 'hsl(' + hue1 + ',100%,50%)';
        fg.beginPath(); fg.arc(0, 0, fr * 0.92, -0.1, 1.1); fg.stroke();
        fg.strokeStyle = 'hsl(' + hue2 + ',100%,65%)';
        fg.shadowColor = 'hsl(' + hue2 + ',100%,50%)';
        fg.beginPath(); fg.arc(0, 0, fr * 0.92, Math.PI - 0.15, Math.PI + 0.9); fg.stroke();
        fg.restore();
        gl.bindTexture(gl.TEXTURE_2D, floorTop.tex);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, floorCanvas);
      }
      /* moneda 3D: sin escribir profundidad para no tapar botas/pies */
      gl.depthMask(false);
      paint(floorSide); paint(floorBot);
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      paint(floorTop);
      gl.disable(gl.BLEND); gl.depthMask(true);
      gl.uniform1f(uf, 0);
      const m = matrices(seconds);
      for (const part of view.parts) { if (m) skin(part, m); paint(part); }
      if (m && !view.top) for (const part of view.parts) for (let i = 1; i < part.outPos.length; i += 3) if (part.outPos[i] > view.top) view.top = part.outPos[i];
    }

    let lastFrame = 0, lastTick = 0;
    function tick(now) {
      if (!canvas.isConnected || (!view.parts.length && !view.floorLogo)) { view.running = false; return; }
      if (view.auto && lastTick) view.yaw += Math.min(50, now - lastTick) * 0.00016;
      lastTick = now;
      if (now - lastFrame >= 33) { lastFrame = now; draw(now); }
      requestAnimationFrame(tick);
    }
    function start() { if (!view.running) { view.running = true; requestAnimationFrame(tick); } }
    function play(name) { if (view.anims[name]) { view.anim = name; view.start = performance.now() / 1000; if (view.onPose) view.onPose(name); start(); } }
    function setAuto(enabled) { view.auto = !!enabled; start(); }
    function setBack(enabled) { view.back = !!enabled; view.yaw = HOME.yaw + (view.back ? Math.PI : 0); draw(); }

    async function load(scene) {
      const token = ++view.token;
      const parts = [];
      for (const src of scene.parts) {
        const img = await composed(src.layers, src.erase);
        const pos = new Float32Array(src.pos), nor = new Float32Array(src.nor);
        parts.push({
          pos, nor, bi: src.bi, bw: src.bw, outPos: new Float32Array(pos.length), outNor: new Float32Array(nor.length),
          p: buffer(pos), n: buffer(nor), t: buffer(new Float32Array(src.uv)), tex: texture(img), count: pos.length / 3,
        });
      }
      if (token !== view.token) return;
      view.parts = parts;
      view.top = 0;
      view.anims = scene.anims || {};
      view.anim = 'quieto';
      view.start = performance.now() / 1000;
      view.dissolve = 0;
      view.dissolveStart = view.start;
      sfxDerez();
      draw();
      start();
    }

    const clamp = (v, [a, b]) => Math.max(a, Math.min(b, v));
    let last = null, dragBtn = -1;
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    canvas.addEventListener('pointerdown', (e) => { last = [e.clientX, e.clientY]; dragBtn = e.button; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointerup', () => { last = null; dragBtn = -1; });
    canvas.addEventListener('pointermove', (e) => {
      if (!last) return;
      var dx = e.clientX - last[0], dy = e.clientY - last[1];
      if (dragBtn === 2) {
        view.panX += dx / 200;
        view.panY -= dy / 200;
      } else {
        view.yaw += dx / 90;
        view.pitch = clamp(view.pitch + dy / 260, LIMITS.pitch);
      }
      last = [e.clientX, e.clientY];
      draw();
    });
    canvas.addEventListener('wheel', (e) => { e.preventDefault(); view.zoom = clamp(view.zoom * (e.deltaY < 0 ? 1.08 : 0.93), LIMITS.zoom); draw(); }, { passive: false });
    canvas.addEventListener('dblclick', () => { Object.assign(view, HOME); view.panX = 0; view.panY = 0; draw(); });

    return { load, draw, play, start, setAuto, setBack, view };
  }

  window.Avatar = { mount };
})();
