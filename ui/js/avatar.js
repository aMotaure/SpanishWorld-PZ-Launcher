/* Visor 3D del personaje: WebGL propio. Arrastrar gira en cualquier direccion, rueda acerca. */
(function () {
  'use strict';

  const VS = 'attribute vec3 p; attribute vec3 n; attribute vec2 t; uniform mat4 m; uniform mat3 r; varying vec3 vn; varying vec2 vt;' +
    'void main(){ vn = r * n; vt = t; gl_Position = m * vec4(p, 1.0); }';
  const FS = 'precision mediump float; uniform sampler2D s; varying vec3 vn; varying vec2 vt;' +
    'void main(){ vec4 c = texture2D(s, vt); if (c.a < 0.35) discard; vec3 n = normalize(vn);' +
    'float key = abs(dot(n, normalize(vec3(0.35, 0.5, 0.8)))); float rim = pow(1.0 - abs(n.z), 3.0);' +
    'gl_FragColor = vec4(c.rgb * (0.55 + 0.6 * key) + vec3(0.05, 0.35, 0.45) * rim, 1.0); }';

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

  async function composed(layers) {
    const imgs = [];
    for (const layer of layers) imgs.push(typeof layer === 'string' ? await image(layer) : tinted(await image(layer.src), layer.tint));
    const size = imgs.reduce((m, i) => Math.max(m, i.width), 4);
    const side = Math.min(1024, 2 ** Math.ceil(Math.log2(size)));
    const cv = document.createElement('canvas');
    cv.width = side; cv.height = side;
    const g = cv.getContext('2d');
    if (!imgs.length) { g.fillStyle = '#8a8a8a'; g.fillRect(0, 0, side, side); }
    imgs.forEach((i) => g.drawImage(i, 0, 0, side, side));
    return cv;
  }

  function mount(canvas) {
    const gl = canvas.getContext('webgl', { alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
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
    const view = { yaw: 0.35, pitch: 0, zoom: 0.9, y: 0.52, parts: [], token: 0 };

    function draw() {
      const w = canvas.clientWidth || canvas.width, h = canvas.clientHeight || canvas.height;
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.viewport(0, 0, w, h);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      const cy = Math.cos(view.yaw), sy = Math.sin(view.yaw), cx = Math.cos(view.pitch), sx = Math.sin(view.pitch);
      /* r = Rx(pitch) * Ry(yaw), por columnas */
      const r = [cy, sx * sy, -cx * sy, 0, cx, sx, sy, -sx * cy, cx * cy];
      const k = view.zoom * 1.8, kx = k * h / w, c = view.y;
      const ty = -(r[4] * c), tz = -(r[5] * c);
      gl.uniformMatrix3fv(ur, false, r);
      gl.uniformMatrix4fv(um, false, [
        r[0] * kx, r[1] * k, -r[2] * 0.4, 0,
        r[3] * kx, r[4] * k, -r[5] * 0.4, 0,
        r[6] * kx, r[7] * k, -r[8] * 0.4, 0,
        0, ty * k, -tz * 0.4, 1]);
      for (const part of view.parts) {
        for (const [name, size] of [['p', 3], ['n', 3], ['t', 2]]) {
          gl.bindBuffer(gl.ARRAY_BUFFER, part[name]);
          gl.enableVertexAttribArray(loc[name]);
          gl.vertexAttribPointer(loc[name], size, gl.FLOAT, false, 0, 0);
        }
        gl.bindTexture(gl.TEXTURE_2D, part.tex);
        gl.drawArrays(gl.TRIANGLES, 0, part.count);
      }
    }

    async function load(scene) {
      const token = ++view.token;
      const parts = [];
      for (const src of scene.parts) {
        const buffer = (values) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(values), gl.STATIC_DRAW); return b; };
        const img = await composed(src.layers);
        const tex = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, tex);
        gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
        gl.generateMipmap(gl.TEXTURE_2D);
        parts.push({ p: buffer(src.pos), n: buffer(src.nor), t: buffer(src.uv), tex, count: src.pos.length / 3 });
      }
      if (token !== view.token) return;
      view.parts = parts;
      draw();
    }

    let last = null;
    canvas.addEventListener('pointerdown', (e) => { last = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointerup', () => { last = null; });
    canvas.addEventListener('pointermove', (e) => {
      if (!last) return;
      const dx = e.clientX - last[0], dy = e.clientY - last[1];
      last = [e.clientX, e.clientY];
      if (e.shiftKey) view.y += dy / 300 / view.zoom;
      else { view.yaw += dx / 90; view.pitch = Math.max(-1.45, Math.min(1.45, view.pitch + dy / 120)); }
      draw();
    });
    canvas.addEventListener('wheel', (e) => {
      e.preventDefault();
      const before = view.zoom;
      view.zoom = Math.max(0.7, Math.min(5, view.zoom * (e.deltaY < 0 ? 1.15 : 0.87)));
      /* al acercar, el punto que se mira sube hacia la cara o baja con la rueda sobre los pies */
      const rect = canvas.getBoundingClientRect();
      const offset = 0.5 - (e.clientY - rect.top) / rect.height;
      view.y = view.zoom <= 1 ? 0.52 : Math.max(0, Math.min(1, view.y + offset * (2 / 1.8) * (1 / before - 1 / view.zoom)));
      draw();
    }, { passive: false });
    canvas.addEventListener('dblclick', () => { Object.assign(view, { yaw: 0, pitch: 0, zoom: 0.9, y: 0.52 }); draw(); });

    return { load, draw, view };
  }

  window.Avatar = { mount };
})();
