/* Visor 3D del personaje: WebGL propio con esqueleto, suelo y camara contenida. */
(function () {
  'use strict';

  const VS = 'attribute vec3 p; attribute vec3 n; attribute vec2 t; uniform mat4 m; uniform mat3 r; varying vec3 vn; varying vec2 vt;' +
    'void main(){ vn = r * n; vt = t; gl_Position = m * vec4(p, 1.0); }';
  const FS = 'precision mediump float; uniform sampler2D s; uniform float flat_; varying vec3 vn; varying vec2 vt;' +
    'void main(){ vec4 c = texture2D(s, vt); if (flat_ > 0.5) { gl_FragColor = c; return; } if (c.a < 0.35) discard;' +
    'vec3 nn=normalize(vn); float key=max(0.0,dot(nn,normalize(vec3(0.35,0.65,0.7))));' +
    'float fill=max(0.0,dot(nn,normalize(vec3(-0.7,0.2,0.45)))); float rim=pow(1.0-abs(nn.z),2.5);' +
    'vec3 lit=c.rgb*(0.62+0.38*key+0.12*fill)+vec3(0.05,0.16,0.2)*rim; gl_FragColor=vec4(lit,c.a); }';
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
    cv.width = 256; cv.height = 256;
    const g = cv.getContext('2d');
    const glow = g.createRadialGradient(128, 128, 10, 128, 128, 126);
    glow.addColorStop(0, 'rgba(2, 2, 7, 0.96)'); glow.addColorStop(0.2, 'rgba(10, 35, 48, 0.9)'); glow.addColorStop(0.28, 'rgba(34, 110, 150, 0.85)');
    glow.addColorStop(0.75, 'rgba(57, 214, 255, 0.42)'); glow.addColorStop(1, 'rgba(36, 190, 235, 0)');
    g.fillStyle = glow; g.fillRect(0, 0, 256, 256);
    g.strokeStyle = 'rgba(120, 235, 255, 0.95)'; g.lineWidth = 3;
    for (const radius of [96, 118]) { g.beginPath(); g.arc(128, 128, radius, 0, 7); g.stroke(); }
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
    const view = Object.assign({ parts: [], anims: {}, anim: 'quieto', start: 0, token: 0, running: false }, HOME);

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
    const F = 0.46;
    const floor = {
      p: buffer(new Float32Array([-F, 0, -F, F, 0, -F, F, 0, F, -F, 0, -F, F, 0, F, -F, 0, F])),
      n: buffer(new Float32Array(18)),
      t: buffer(new Float32Array([0, 1, 1, 1, 1, 0, 0, 1, 1, 0, 0, 0])),
      tex: texture(floorImage()), count: 6,
    };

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
      const k = view.zoom * frame.scale, kx = k * h / w, c = frame.center;
      const ty = -(r[4] * c), tz = -(r[5] * c);
      gl.uniformMatrix3fv(ur, false, r);
      gl.uniformMatrix4fv(um, false, [
        r[0] * kx, r[1] * k, -r[2] * 0.4, 0,
        r[3] * kx, r[4] * k, -r[5] * 0.4, 0,
        r[6] * kx, r[7] * k, -r[8] * 0.4, 0,
        0, ty * k, -tz * 0.4, 1]);
      gl.uniform1f(uf, 1);
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      paint(floor);
      gl.disable(gl.BLEND); gl.depthMask(true);
      gl.uniform1f(uf, 0);
      const m = matrices(seconds);
      for (const part of view.parts) { if (m) skin(part, m); paint(part); }
    }

    let lastFrame = 0, lastTick = 0;
    function tick(now) {
      if (!canvas.isConnected || !view.parts.length) { view.running = false; return; }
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
      view.anims = scene.anims || {};
      view.anim = 'quieto';
      view.start = performance.now() / 1000;
      draw();
      start();
    }

    const clamp = (v, [a, b]) => Math.max(a, Math.min(b, v));
    let last = null;
    canvas.addEventListener('pointerdown', (e) => { last = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointerup', () => { last = null; });
    canvas.addEventListener('pointermove', (e) => {
      if (!last) return;
      view.yaw += (e.clientX - last[0]) / 90;
      view.pitch = clamp(view.pitch + (e.clientY - last[1]) / 260, LIMITS.pitch);
      last = [e.clientX, e.clientY];
      draw();
    });
    canvas.addEventListener('wheel', (e) => { e.preventDefault(); view.zoom = clamp(view.zoom * (e.deltaY < 0 ? 1.08 : 0.93), LIMITS.zoom); draw(); }, { passive: false });
    canvas.addEventListener('dblclick', () => { Object.assign(view, HOME); draw(); });

    return { load, draw, play, start, setAuto, setBack, view };
  }

  window.Avatar = { mount };
})();
