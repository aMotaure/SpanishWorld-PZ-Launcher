<p align="center">
  <img src="docs/img/logo.png" width="130" alt="Spanish World">
</p>

<h1 align="center">SpanishWorld PZ Launcher</h1>

<p align="center">
  <b>El launcher oficial del servidor Spanish World de Project Zomboid (Build 42).</b><br>
  Un botón para dejarlo todo listo y otro para entrar a jugar.
</p>

<h2 align="center">⬇️ <a href="https://github.com/aMotaure/SpanishWorld-PZ-Launcher/releases/latest/download/SpanishWorldLauncher.exe">DESCARGA AQUÍ</a> ⬇️</h2>

<p align="center">
  <a href="../../releases/latest"><img alt="Descargar" src="https://img.shields.io/badge/DESCARGAR-SpanishWorldLauncher.exe-7A12E0?style=for-the-badge"></a>
  <a href="https://discord.gg/XVmdp2uetP"><img alt="Discord" src="https://img.shields.io/badge/Discord-Spanish%20World-02C2E4?style=for-the-badge&logo=discord&logoColor=white"></a>
</p>

<p align="center"><img src="docs/img/inicio_listo.png" width="860" alt="Pantalla de inicio"></p>

---

## Qué hace por ti

| | |
|---|---|
| ▶️ **JUGAR** | Abre el juego y **entra directamente** al servidor con tu cuenta, sin escribir nada. |
| 🧟 **ZombieBuddy** | Lo instala igual que su instalador oficial, a partir de la copia del Workshop, que Steam mantiene siempre al día. |
| 🧠 **Memoria RAM** | Mira tu equipo y recomienda la memoria justa. Puedes elegir la tuya y dejarla guardada con **Fijar RAM**. |
| 📦 **Mods del servidor** | Abre la colección de Steam, espera a que se descargue todo y deja los mods en el orden del servidor, sin borrar los tuyos. |
| ✅ **Mods Java** | Antes de abrir el juego te enseña cada mod Java nuevo y tú decides: **Permitir y recordar** o **No permitir**. Ninguno se aprueba solo. En **Reparar** puedes volver a decidir. |
| 🛠️ **Reparar** | Revisa tu instalación, arregla lo que falle y te dice qué pasaba. |
| 📨 **Soporte** | Prepara con un clic los archivos que nos tienes que pasar por Discord si algo falla. |
| 🌍 **Servidor** | Estado en directo, quién está conectado, próximos reinicios y avisos. Si está reiniciando, **Entrar en cuanto vuelva**. |
| 👥 **Comunidad** | Mapa del servidor, clasificación, fichas de los jugadores y **personajes en 3D**. |
| 📺 **Novedades** | Los últimos vídeos y avisos, en la franja inferior. |
| 🎵 **Música** | Banda sonora synthwave pixel original, con botón para silenciarla. |

Antes de cambiar cualquier fichero, el launcher guarda una copia de seguridad en `%LOCALAPPDATA%\SpanishWorldLauncher\backups\`. **Nunca te pide tu cuenta de Steam.**

## Requisitos

- Windows 10 u 11 (64 bits).
- Steam con **Project Zomboid** instalado (Build 42).
- **16 GB de RAM o más**. Con menos puede funcionar, pero irá justo.
- Archivo de paginación de Windows generoso. Ver [Si el juego se cierra solo](#si-el-juego-se-cierra-solo-falta-de-memoria).
- Conexión a internet.

---

## Guía paso a paso

### 1. Descárgalo y ábrelo
Descarga `SpanishWorldLauncher.exe` desde **[Releases](../../releases/latest)** y ábrelo con doble clic.

> **¿Windows dice «Windows protegió tu PC»?** Sale porque el programa no está firmado (la firma cuesta dinero). Pulsa **Más información → Ejecutar de todas formas**. Para comprobar que es el auténtico, mira [SECURITY.md](SECURITY.md).

### 2. Bienvenida
La primera vez eliges el idioma (español o English). Después, cada vez que abras el launcher verás la portada: pulsa **ENTRAR**. El idioma se puede cambiar cuando quieras desde **ES / EN**, arriba.

<p align="center">
  <img src="docs/img/bienvenida.png" width="420" alt="Primera vez: elegir idioma">
  <img src="docs/img/portada.png" width="420" alt="Portada de cada arranque">
</p>

### 3. Pon tu cuenta del servidor
En **Cuenta**, escribe el **usuario** y la **contraseña** con los que quieres jugar en Spanish World.
- **Si es tu primera vez**, la cuenta se crea sola al entrar al servidor. Repite la contraseña para no equivocarte.
- **Si ya tienes cuenta**, usa la misma.

La contraseña se guarda en tu PC cifrada, igual que la guarda el propio juego. Para decirte si es correcta y para la pestaña Comunidad, el launcher envía tu usuario y la huella de la contraseña (la misma que el juego manda al entrar) por HTTPS, a través de un túnel de Cloudflare, a un servicio nuestro en la máquina del servidor. Allí no se guarda.

<p align="center"><img src="docs/img/cuenta.png" width="760" alt="Cuenta"></p>

### 4. Pulsa INSTALAR
En **Inicio** verás tu equipo con el sello **LISTO** y el botón **INSTALAR**. Al pulsarlo, el launcher va paso a paso.

<p align="center"><img src="docs/img/inicio_instalar.png" width="760" alt="Inicio antes de instalar"></p>

Cuando llega a **Mods de la colección**, se abre la colección en Steam:
1. Pulsa **Suscribirse a todo**.
2. En la ventana que sale, elige **Sobrescribir**.
3. Espera: el launcher cuenta los mods descargados («X de Y») y sigue solo.

<p align="center"><img src="docs/img/instalacion.png" width="760" alt="Suscribirse a la colección"></p>

El resto (ZombieBuddy, RAM, aprobaciones, orden de mods, cuenta y verificación) lo hace solo, mientras el zombi obrero trabaja.

<p align="center"><img src="docs/img/instalacion_completa.png" width="760" alt="Instalación completada"></p>

### 5. Pulsa JUGAR
Se abre Project Zomboid. Cuando termina de cargar los mods, **entra solo** en **spanishworld.ddns.net** con tu cuenta, sin ventanas de usuario y contraseña. Lo hace el mod `SW_AutologinLauncher` del pack Núcleo, solo cuando lo pide el launcher.

> ¿Te equivocaste de contraseña y ya entraste al servidor? Pide en Discord que te la cambien.

---

## Comunidad y personajes en 3D

Guarda tu usuario y contraseña del servidor y entra en **Comunidad**.

- **Mapa** del servidor y **clasificación** de la temporada.
- **Fichas:** pulsa un nombre en la clasificación o búscalo. Verás sus datos y su personaje.
- **Personaje en 3D:** con la ropa y el equipo de cada jugador. Arrastra para girarlo, elige una animación, activa el giro automático o míralo de espaldas. Se monta en tu PC con los mods que ya tienes instalados.
- **Privacidad:** las fichas son visibles para todos. Desde **Mi ficha** puedes ocultar la tuya entera o solo tu ropa.

**Todavía en pruebas:** algunas estadísticas salen a cero o sin datos, las sugerencias de mods aún no funcionan bien, y en el personaje 3D alguna prenda puede verse mal o un arma quedar descolocada. Si un personaje sale sin pelo o sin armas, tiene que entrar al servidor y quedarse unos 10 minutos.

---

## Si algo no funciona

### Reparar instalación
Analiza todo (juego, mods, ZombieBuddy, RAM, opciones de Steam, mods Java, orden de mods, cuenta y disco), arregla lo que puede y te enseña un informe. Arriba aparecen los contadores: bien, arreglado y por revisar.

<p align="center"><img src="docs/img/reparar.png" width="760" alt="Reparar instalación"></p>

> **¿Has verificado los archivos del juego en Steam?** Steam deja el juego como de fábrica y quita ZombieBuddy y la RAM. Abre el launcher y pulsa **Reparar**.

### Archivos para soporte
Un clic crea en `C:\Users\<tu usuario>\SpanishWorld Launcher\Soporte\` una carpeta y un `.zip` con:
- `console.txt`, el DebugLog y el `hs_err_pid` del último cierre;
- tu configuración del juego;
- un informe del launcher.

Pásanos el `.zip` por **[Discord](https://discord.gg/XVmdp2uetP)**. Incluye registros, configuración, uso de memoria, una grabación de rendimiento y, si el juego se quedó sin memoria, un volcado de esa memoria. **El volcado puede contener datos de tu cuenta: envía el zip solo al staff.** Si pesa demasiado para Discord, súbelo a Drive y manda el enlace.

<p align="center"><img src="docs/img/soporte.png" width="760" alt="Archivos para soporte"></p>

### Si el juego se cierra solo (falta de memoria)
Con toda la colección, el juego puede ocupar **unos 20 GB** de memoria comprometida (RAM más archivo de paginación). Si además tienes el navegador y otros programas abiertos, Windows se queda sin memoria y el juego se cierra. El `hs_err_pid` dice «There is insufficient memory».
- **Cierra el navegador** y los programas pesados antes de jugar.
- **Agranda el archivo de paginación:** Windows+R → `sysdm.cpl` → Opciones avanzadas → Rendimiento → Configuración → Opciones avanzadas → Memoria virtual → Cambiar. Quita «Administrar automáticamente», elige el disco SSD, pon un tamaño personalizado de 16384 a 49152 MB y reinicia.

### Avisos de seguridad
Si el servidor que responde no fuera Spanish World, o tu PC tiene poca RAM, el launcher te avisa bien claro.

<p align="center"><img src="docs/img/aviso_seguridad.png" width="760" alt="Avisos"></p>

---

## Estado del servidor

El launcher muestra si Spanish World está en línea, arrancando, reiniciando, caído o en mantenimiento. También enseña los jugadores conectados, la cuenta atrás hasta el próximo reinicio, el último arranque, la versión del juego, el número de mods y los avisos activos.

Si hay una actualización de mods pendiente en el servidor, te dice cuándo se aplicará. Si vas a entrar justo antes de un reinicio o durante un mantenimiento, JUGAR te avisa y te deja decidir. Cuando el estado en directo no está disponible, usa temporalmente los últimos datos guardados o una consulta directa al servidor.

## Servidor
La historia de Spanish World con las imágenes del servidor. **Arrastra la imagen** para recorrerla y **haz clic** para verla entera.

<p align="center">
  <img src="docs/img/servidor.png" width="420" alt="Servidor">
  <img src="docs/img/servidor_imagen.png" width="420" alt="Imagen a pantalla completa">
</p>

## Preguntas frecuentes

**¿Toca mis partidas guardadas?** No. Solo toca `ProjectZomboid64.json`, `ProjectZomboid64.bat`, los ficheros de ZombieBuddy, tu `default.txt` (añade los del servidor y conserva los tuyos), las aprobaciones de ZombieBuddy y la entrada del servidor en tus favoritos. De todo hace copia antes.

**¿Tengo que descargar cada versión nueva?** No. Desde la 1.1.2 el launcher se actualiza solo: al abrirlo descarga la versión nueva, comprueba que es auténtica y te ofrece **Actualizar ahora**. Si no lo pulsas, se aplica la próxima vez que lo abras.

**¿Puedo cambiar la RAM?** Sí, en **Opciones avanzadas**. Viene marcada (★) la recomendada para tu equipo.

**¿Por qué me vuelve a preguntar por un mod Java?** Porque ese mod se ha actualizado. La ventana te dice si Spanish World ha revisado esa versión. Si denegaste uno sin querer: **Reparar** → **Revisar permisos Java**.

**¿Mi juego está en otro disco?** El launcher lo encuentra solo en cualquier biblioteca de Steam. Si no, lo eliges a mano en Opciones avanzadas.

## Redes

[Discord](https://discord.gg/XVmdp2uetP) · [YouTube](https://www.youtube.com/@SpanishWorld2026) · [Instagram](https://www.instagram.com/spanishworldw/) · [TikTok](https://www.tiktok.com/@spanishworldserver)

## Seguridad

Configuración firmada (Ed25519) con anti-rollback, lista blanca firmada de mods Java, credenciales cifradas con DPAPI, interfaz con CSP estricta y compilación certificada en GitHub Actions. Todos los detalles, y lo que NO puede proteger: **[SECURITY.md](SECURITY.md)**.

---

## Para desarrolladores

```
python -m venv .venv && .venv\Scripts\pip install --require-hashes --no-deps -r requirements.txt
.venv\Scripts\python app.py               # abre el launcher
.venv\Scripts\python -m swl status        # diagnóstico de solo lectura
.venv\Scripts\python -m unittest discover -s tests
node ui\tests\contract.test.js            # contrato y seguridad de la interfaz
build.bat                                 # genera dist\SpanishWorldLauncher.exe
python tools\firma.py jars|firmar|comprobar   # configuración firmada (solo el mantenedor)
python tools\firma.py exe vX.Y.Z          # firma el .exe de un release: los launchers se actualizan solos
python tools\orden.py --mods <fichero>    # orden de carga calculado para AMP (mismo motor que el launcher)
```

- `app.py`: ventana pywebview y puente con la interfaz.
- `ui/`: interfaz en HTML, CSS y JS sin dependencias. Se abre también en el navegador, con un simulador (`?screen=home|install|account|repair|support|server|collection`, `?ready=1`, `?first=1`).
- `swl/`: el motor (Steam, ZombieBuddy, RAM, aprobaciones, orden de mods, colección, cuenta, lanzamiento, reparación, soporte y configuración firmada).
- `launcher_config.json` y su `.sig`: **lo único que se toca al cambiar de temporada**. Se firma con `tools/firma.py`.

## Créditos

- [ZombieBuddy](https://github.com/zed-0xff/ZombieBuddy), de zed-0xff (licencia MIT).
- La recomendación de RAM se inspira en [PZMemoryTool](https://github.com/ComfyPlacebo/PZMemoryTool), de ComfyPlacebo.
- Project Zomboid es de The Indie Stone. Este launcher es un proyecto de la comunidad Spanish World y no está afiliado a The Indie Stone ni a Valve.

---

<details>
<summary><b>English</b></summary>

**SpanishWorld PZ Launcher** is the official launcher for the Spanish World Project Zomboid (Build 42) server. It:
- installs ZombieBuddy from its Workshop copy;
- tunes the game's RAM to your PC;
- opens the server collection and waits for Steam to download it;
- sets the server mod order (keeping your own mods) and asks you to allow or deny each Java mod (none is approved automatically);
- **joins the server directly** with your account when you press PLAY.

It also includes Repair, Support files and a Server tab with live status and the server's lore. It never asks for your Steam account and backs up every file before changing it.

Download `SpanishWorldLauncher.exe` from [Releases](../../releases/latest). If Windows SmartScreen warns you, click **More info → Run anyway** (the app is unsigned). Verify it with `gh attestation verify SpanishWorldLauncher.exe --repo aMotaure/SpanishWorld-PZ-Launcher`.

</details>
