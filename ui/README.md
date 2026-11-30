# SpanishWorld PZ Launcher · Neon Requiem

Interfaz final del launcher oficial de Spanish World para Project Zomboid. Está concebida para que una persona sin conocimientos técnicos pueda instalar, reparar y entrar al servidor con una sola acción principal.

## Concepto visual

**Neon Requiem** mezcla una ciudad muerta synthwave con una señal digital violeta que atraviesa la interfaz. El letrero JUGAR/INSTALAR es el objeto memorable: se enciende como un tubo de neón, recibe un barrido de luz y proyecta un halo sobre la calle. Los paneles son cristal oscuro recortado, con bordes cian→violeta, grano fino y una lluvia Matrix deliberadamente tenue.

La interfaz está diseñada a 1100×700, sin scroll en las vistas principales. El fondo tiene parallax ligero; Matrix se pausa al ocultar la ventana y `prefers-reduced-motion` desactiva el movimiento ambiental.

## Fuentes y licencias

Todas las fuentes están incluidas en `fonts/`, sin CDN:

- **Tektur Medium**: display retrofuturista, logo tipográfico y titulares.
- **Outfit Regular/Bold**: texto y controles.
- **Red Hat Mono Regular**: señal, estados y registro técnico.

Las tres familias se distribuyen bajo la **SIL Open Font License 1.1**. Sus textos completos están en `fonts/Tektur-OFL.txt`, `fonts/Outfit-OFL.txt` y `fonts/RedHatMono-OFL.txt`.

## Música

No hay pistas grabadas ni melodías de terceros. `app.js` compone en vivo un bucle synthwave 8-bit de 64 segundos con Web Audio API: bajo sawtooth, arpegio square, bombo sine y caja tonal. El master arranca a volumen bajo tras la primera interacción, conforme a la política de autoplay. El botón de altavoz detiene/crea el contexto y guarda `sw-muted` en `localStorage`.

## Estructura

- `index.html`: shell, barra de título pywebview, capas y puntos de montaje.
- `style.css`: sistema visual, layouts 1100×700, motion y accesibilidad.
- `app.js`: estado, vistas, polling de 700 ms, audio, parallax y Matrix.
- `mock_api.js`: contrato completo, con instalación, espera de suscripción, reparación, soporte y control de error de demo (`launcherMock.__demo.errorNext()`).
- `i18n/`: JSON ES/EN y espejo `catalogs.js` necesario al abrir por `file://`.
- `assets/social/`: botones normal/glow de Discord, YouTube, Instagram y TikTok.
- `tests/contract.test.js`: prueba ejecutable del contrato del mock.
- `tests/e2e.py`: recorrido Playwright opcional si está instalado.

## Uso y pruebas

Abre `index.html` con doble clic para usar el mock. En pywebview se espera al evento `pywebviewready` y se usa exclusivamente la API del host.

```powershell
node ui\tests\contract.test.js
node --check ui\app.js
node --check ui\mock_api.js
node --check ui\i18n\catalogs.js
```

Para servirlo localmente:

```powershell
python -m http.server 8765
# abrir http://127.0.0.1:8765/ui/
```
