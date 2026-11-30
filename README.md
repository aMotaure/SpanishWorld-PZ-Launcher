<p align="center">
  <img src="docs/img/logo.png" width="140" alt="Spanish World">
</p>

<h1 align="center">SpanishWorld PZ Launcher</h1>

<p align="center">
  <b>El launcher oficial del servidor Spanish World de Project Zomboid (Build 42).</b><br>
  Un botón para dejarlo todo listo y otro para entrar a jugar.
</p>

<p align="center">
  <a href="../../releases/latest"><img alt="Descargar" src="https://img.shields.io/badge/DESCARGAR-SpanishWorldLauncher.exe-7A12E0?style=for-the-badge"></a>
  <a href="https://discord.gg/XVmdp2uetP"><img alt="Discord" src="https://img.shields.io/badge/Discord-Spanish%20World-02C2E4?style=for-the-badge&logo=discord&logoColor=white"></a>
</p>

<p align="center"><img src="docs/img/inicio_listo.png" width="820" alt="Pantalla de inicio"></p>

<p align="center">
  <img src="docs/img/instalacion.png" width="404" alt="Instalación">
  <img src="docs/img/servidor.png" width="404" alt="Servidor">
  <br><i>Mientras instala, nuestro zombi obrero trabaja… y en «Servidor» tienes la historia de Spanish World.</i>
</p>

---

## Qué hace por ti

| | |
|---|---|
| 🧟 **ZombieBuddy** | Lo instala igual que su instalador oficial, a partir de la copia del Workshop, que Steam mantiene siempre al día. |
| 🧠 **Memoria RAM** | Mira tu equipo (procesador, gráfica, RAM) y le da al juego la memoria justa. |
| 📦 **Mods del servidor** | Abre la colección de Steam, espera a que se descargue todo y deja los mods en el orden del servidor. |
| ✅ **Mods Java** | Aprueba en ZombieBuddy los mods Java de la colección, para que no te pregunte nada al entrar. |
| 🎵 **Música** | Banda sonora synthwave pixel original, con botón para silenciarla. |
| 🌍 **Servidor** | Estado en directo (en línea y jugadores) y la historia de Spanish World con sus imágenes. |
| ▶️ **JUGAR** | Abre el juego y **entra directamente** al servidor con tu cuenta, sin escribir nada. |
| 🛠️ **Reparar** | Revisa tu instalación, arregla lo que falle y te dice qué pasaba. |
| 📨 **Soporte** | Con un clic prepara los archivos que nos tienes que pasar por Discord si algo falla. |

Antes de cambiar cualquier fichero, el launcher guarda una copia de seguridad en `%LOCALAPPDATA%\SpanishWorldLauncher\backups\`. **Nunca te pide tu cuenta de Steam.**

## Requisitos

- Windows 10 u 11 (64 bits).
- Steam con **Project Zomboid** instalado (Build 42).
- **16 GB de RAM o más** recomendados. Con menos puede funcionar, pero irá justo.
- Conexión a internet.

## Cómo se usa (primera vez)

### 1. Descarga y abre el launcher
Descarga `SpanishWorldLauncher.exe` desde **[Releases](../../releases/latest)** y ábrelo con doble clic.

> 🔒 **Descárgalo solo de aquí.** Para comprobar que es el auténtico (huella SHA-256 y certificado de compilación en GitHub), mira **[SECURITY.md](SECURITY.md)**.

> **¿Windows te muestra «Windows protegió tu PC»?** Sale porque el programa no está firmado (la firma cuesta dinero). Pulsa **Más información → Ejecutar de todas formas**. El código completo está en este repositorio, para que cualquiera pueda revisarlo.
### 2. Elige tu idioma
Español o English. Puedes cambiarlo cuando quieras desde la barra de arriba.

<p align="center"><img src="docs/img/bienvenida.png" width="620" alt="Bienvenida"></p>

### 3. Pon tu cuenta del servidor
En la pestaña **Cuenta**, escribe el **usuario** y la **contraseña** con los que quieres jugar en Spanish World.
- **Si es tu primera vez**, la cuenta se crea sola al entrar.
- **Si ya tenías cuenta**, entras con ella.

La contraseña se guarda **solo en tu PC** y cifrada, igual que la guarda el propio juego.

<p align="center"><img src="docs/img/cuenta.png" width="720" alt="Pestaña Cuenta"></p>

### 4. Pulsa INSTALAR
El launcher va paso a paso y te enseña en qué está:

1. Comprobaciones: que el juego esté y esté cerrado, y que Steam esté abierto.
2. **Mods de la colección.** Se abre la colección en Steam:
   - pulsa **Suscribirse a todo**;
   - en la ventana que sale, elige **sobrescribir** tus suscripciones actuales;
   - espera a que Steam lo descargue todo (el launcher cuenta «X de Y»).
3. ZombieBuddy.
4. Memoria RAM.
5. Aprobaciones de ZombieBuddy.
6. Orden de mods.
7. Cuenta del servidor.
8. Verificación final.

<p align="center"><img src="docs/img/instalacion.png" width="720" alt="Instalación"></p>
<p align="center"><img src="docs/img/coleccion.png" width="720" alt="Suscribirse a la colección"></p>

### 5. Pulsa JUGAR
Se abre Project Zomboid y **entra solo** en **spanishworld.ddns.net** con tu cuenta (lo hace el mod `SW_AutologinLauncher` del pack Núcleo, solo cuando lo pide el launcher).

> ¿Te equivocaste de contraseña y ya entraste al servidor? Pide en Discord que te la cambien.

## Si algo no funciona

- **Reparar instalación:** analiza todo (juego, ZombieBuddy, RAM, mods, aprobaciones, cuenta y disco), arregla lo que pueda y te enseña un informe.
- **Archivos para soporte:** crea una carpeta (y un `.zip`) en `Documentos\SpanishWorld Launcher\Soporte\` con:
  - `console.txt`, el DebugLog y el `hs_err_pid` del último cierre;
  - tu `ProjectZomboid64.json` y tu `default.txt`;
  - un informe del launcher.

  Pásanos ese `.zip` por **[Discord](https://discord.gg/XVmdp2uetP)**.

<p align="center"><img src="docs/img/reparar.png" width="720" alt="Reparar instalación"></p>
<p align="center"><img src="docs/img/soporte.png" width="720" alt="Archivos para soporte"></p>

> **¿Has verificado los archivos del juego en Steam?** Steam deja el juego como de fábrica y quita ZombieBuddy y la RAM. Abre el launcher y pulsa **Reparar**.

## Preguntas frecuentes

**¿Toca mis partidas guardadas?** No. Solo toca `ProjectZomboid64.json`, `ProjectZomboid64.bat`, los ficheros de ZombieBuddy, tu `default.txt`, las aprobaciones de ZombieBuddy y la entrada del servidor en tu lista de favoritos. De todo hace copia antes.

**¿Puedo cambiar la RAM?** Sí, en **Opciones avanzadas**. Viene marcada la recomendada para tu equipo.

**¿Por qué me vuelve a preguntar ZombieBuddy por un mod?** Porque ese mod se ha actualizado (ZombieBuddy pregunta otra vez cuando cambia el fichero). Pulsa **Reparar** en el launcher y se aprueba solo.

**¿Mi juego está en otro disco?** El launcher lo encuentra en cualquier biblioteca de Steam. Si no lo encuentra, puedes elegir la carpeta a mano en Opciones avanzadas.

## Redes

[Discord](https://discord.gg/XVmdp2uetP) · [YouTube](https://www.youtube.com/@SpanishWorld2026) · [Instagram](https://www.instagram.com/spanishworldw/) · [TikTok](https://www.tiktok.com/@spanishworldserver)

---

## Seguridad

Configuración firmada (Ed25519) con anti-rollback, lista blanca firmada de mods Java, credenciales cifradas con DPAPI, verificación de la identidad del servidor, interfaz con CSP estricta y compilación certificada en GitHub Actions. Todos los detalles y qué NO puede proteger: **[SECURITY.md](SECURITY.md)**.

## Para desarrolladores

```
python -m venv .venv && .venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python app.py               # abre el launcher
.venv\Scripts\python -m swl status        # diagnóstico de solo lectura
.venv\Scripts\python -m unittest discover -s tests
build.bat                                 # genera dist\SpanishWorldLauncher.exe
python toolsirma.py jars|firmar|comprobar  # configuración firmada (solo el mantenedor)
```

- `app.py`: ventana pywebview y puente con la interfaz.
- `ui/`: interfaz en HTML, CSS y JS. Se abre también en el navegador, con `mock_api.js`.
- `swl/`: el motor.
  - `steam.py`, `zombiebuddy.py`, `ram.py`, `approvals.py`, `modorder.py`, `collection.py`;
  - `account.py`, `launch.py`, `repair.py`, `support.py`, `flow.py`.
- `launcher_config.json`: **lo único que se toca al cambiar de temporada**:
  - colección, servidor, mods del servidor en orden;
  - tramos de RAM, ids de ZombieBuddy y enlaces.

  El launcher también lee la versión publicada de este fichero en el repositorio. Así, los cambios llegan a los jugadores sin tener que generar otro `.exe`.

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
- sets the mod order and pre-approves the collection's Java mods in ZombieBuddy;
- saves your server account and joins the server with one click.

It also offers **Repair** and **Support files** (logs ready to send us on Discord). It never asks for your Steam account and backs up every file before changing it.

Download `SpanishWorldLauncher.exe` from [Releases](../../releases/latest). If Windows SmartScreen warns you, click **More info → Run anyway** (the app is unsigned; the full source is here).

</details>
