# Neon Requiem Launcher Implementation Plan

**Goal:** Entregar la interfaz completa del launcher SpanishWorld v2, operativa con pywebview y con un simulador realista al abrir `index.html` directamente.

**Architecture:** SPA sin dependencias con un shell fijo y vistas renderizadas desde un estado central. Un adaptador selecciona `window.pywebview.api` o el mock; módulos ligeros en JavaScript gestionan polling, audio Web Audio, Matrix canvas, parallax e internacionalización.

**Tech Stack:** HTML5, CSS moderno, JavaScript ES2020, Canvas 2D, Web Audio API, Node para pruebas estáticas y de contrato.

---

### Task 1: Contrato y pruebas

**Files:** Create `ui/tests/contract.test.js`; modify `ui/mock_api.js`.

- [ ] Escribir pruebas que validen las claves del estado, los ocho pasos en orden, el ciclo de suscripción, error simulado, reparación y soporte.
- [ ] Ejecutarlas y comprobar que fallan contra el mock antiguo.
- [ ] Implementar el contrato exacto en el mock con retardos realistas y controles de demo.
- [ ] Ejecutar las pruebas hasta que pasen.

### Task 2: Shell e identidad visual

**Files:** Modify `ui/index.html`, `ui/style.css`; create `ui/fonts/*`, `ui/assets/social/*`.

- [ ] Crear el shell 1100×700, barra arrastrable, navegación HUD SVG y capas ambientales.
- [ ] Incorporar fuentes OFL locales, iconos sociales existentes y TikTok original coherente.
- [ ] Implementar paleta mediante variables, cristal recortado, grano, brillo y responsive de seguridad.
- [ ] Validar que no haya scroll en la vista principal ni recursos remotos.

### Task 3: Estado, vistas y API

**Files:** Modify `ui/app.js`, `ui/i18n/es.json`, `ui/i18n/en.json`, `ui/i18n/catalogs.js`.

- [ ] Crear estado central, arranque pywebview/mock e idioma de primera ejecución.
- [ ] Implementar Inicio, Cuenta, Instalación/Colección, Reparar y Soporte.
- [ ] Añadir polling cada 700 ms, CTA según estado, errores recuperables y enlaces sociales.
- [ ] Añadir todos los textos ES/EN y comprobar paridad de catálogos.

### Task 4: Ambientación y audio

**Files:** Modify `ui/app.js`, `ui/style.css`.

- [ ] Añadir parallax con `requestAnimationFrame` y Matrix sutil pausado al ocultarse.
- [ ] Componer un bucle procedural largo con bajo, arpegio, pads y caja 8-bit mediante Web Audio.
- [ ] Arrancar tras interacción, persistir mute y unificar sonidos UI.
- [ ] Respetar `prefers-reduced-motion` en JS y CSS.

### Task 5: Documentación y verificación

**Files:** Modify `ui/README.md`; create `design/CODEX_REPORT.md` como excepción explícita de entrega.

- [ ] Documentar concepto, fuentes/licencias, audio, estructura y uso del mock.
- [ ] Ejecutar pruebas, validación de sintaxis y servidor/captura local.
- [ ] Revisar visualmente 1100×700, consola, flujos y estados.
- [ ] Escribir el informe final con ficheros, resultado, pendientes y dudas.
