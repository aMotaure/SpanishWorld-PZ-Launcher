# Seguridad del SpanishWorld PZ Launcher

## Cómo comprobar que tu launcher es el auténtico

1. **Descárgalo solo de aquí:** https://github.com/aMotaure/SpanishWorld-PZ-Launcher/releases. Nunca de un enlace que te pase alguien por privado.
2. **Comprueba su huella** (PowerShell):
   ```powershell
   Get-FileHash .\SpanishWorldLauncher.exe -Algorithm SHA256
   ```
   Tiene que coincidir con el `SHA256.txt` de la release.
3. **Comprueba que se compiló en GitHub a partir de este código** (certificación de procedencia SLSA, firmada con Sigstore):
   ```
   gh attestation verify SpanishWorldLauncher.exe --repo aMotaure/SpanishWorld-PZ-Launcher
   ```
   Si un `.exe` no pasa esta comprobación, no lo ejecutes.

## Qué protege y cómo

El riesgo principal es este: el launcher aprueba mods Java en ZombieBuddy, y un mod Java es código que se ejecuta en tu PC. Quien controle lo que el launcher instala o aprueba podría ejecutar código en el ordenador de todos los jugadores. Por eso:

| Amenaza | Defensa |
|---|---|
| Alguien modifica la configuración en GitHub (cuenta robada, PR malicioso) para cambiar la colección, el servidor o los mods aprobados | La configuración solo se acepta **firmada con Ed25519**. La clave privada no está en GitHub ni en el repositorio: vive cifrada (DPAPI) en el PC del mantenedor. La clave pública va dentro del `.exe`. Sin la clave, cualquier cambio se rechaza y el launcher sigue con la configuración que trae dentro. |
| Reenviar una configuración antigua firmada (por ejemplo, con un jar que después se retiró) | **Anti-rollback**: cada configuración firmada lleva un número de secuencia. El launcher recuerda el mayor que ha aceptado y rechaza cualquiera más antigua. |
| El autor de un mod de la colección sube una actualización con un jar malicioso | Solo se preaprueban los jar cuyo **SHA-256 está en la lista blanca firmada** (`approved_jars`), que el mantenedor revisa con `tools/firma.py jars`. Un jar nuevo o cambiado NO se aprueba solo: ZombieBuddy pregunta, y «Reparar» avisa de qué mods Java no están verificados. |
| Secuestro del DNS (`spanishworld.ddns.net`) para llevarte a un servidor falso que robe tu contraseña | Antes de JUGAR, el launcher pregunta al servidor su **identidad Steam (A2S)** y la compara con la de la configuración firmada. Si no coincide, no conecta. Es una barrera, no una garantía: A2S va por UDP sin autenticar. Protege también la cuenta de No-IP con 2FA. |
| Robo de la contraseña desde el PC o desde un paquete de soporte | La contraseña nunca se guarda en claro. El launcher guarda el hash del juego **cifrado con DPAPI**, que solo descifra tu usuario de Windows en tu PC. El paquete de soporte no incluye ni `settings.json` ni la base de datos de cuentas del juego, pero sí el volcado de memoria del juego (`.hprof`) cuando existe, que puede contener datos de la sesión y de la cuenta: solo debe enviarse al staff. Ojo: el propio juego guarda ese hash en su base `ServerListSteam.db`, igual que si lo escribieras a mano. |
| Un nombre de mod del Workshop con código (XSS) que use las funciones del launcher | La interfaz escapa todo texto externo (`esc()`, nada de `innerHTML` con datos). Tiene una **CSP estricta**: sin scripts externos ni inline, `connect-src 'none'`. El backend vuelve a sanear los textos. Las pruebas automáticas fallan si se cuela un `innerHTML` sin escapar. |
| La interfaz (o un XSS) pide abrir URLs o carpetas arbitrarias, o instalar en otra carpeta | `open_url` solo acepta las URLs **exactas** de la configuración firmada. `open_folder` solo abre la carpeta de soporte. La ruta del juego NO se acepta desde la interfaz: o se detecta en Steam, o la eliges en el diálogo nativo de Windows. |
| Dependencias o acciones de compilación comprometidas (cadena de suministro) | Las dependencias de Python van **fijadas por versión y hash** (`pip --require-hashes`) y las acciones de GitHub, **por SHA de commit**. El `.exe` se compila en GitHub Actions con certificación de procedencia. |
| Alguien con acceso a GitHub publica un `.exe` falso para que los launchers se actualicen a él | El launcher solo instala una versión nueva si trae `SpanishWorldLauncher.exe.sig`: una **firma Ed25519 del mantenedor** sobre la versión y el SHA-256 exacto del fichero, con un dominio distinto al de la configuración. Sin esa firma, o si la versión no es mayor que la actual, no se instala nada. Solo descarga de `api.github.com` y de los servidores de descargas de GitHub. |
| Cambios que rompen el juego | Antes de tocar cualquier fichero se hace una copia en `%LOCALAPPDATA%\SpanishWorldLauncher\backups\`. Si un paso falla, se restaura todo. |

## Qué NO puede proteger (y por qué)

- **Malware que ya está en tu PC con tu usuario** puede leer lo que tú puedes leer (también lo protegido con DPAPI). Ningún launcher lo evita.
- **Project Zomboid manda al servidor el hash de la contraseña, no la contraseña.** Quien obtenga ese hash puede entrar con tu cuenta. Usa en Spanish World una contraseña que no uses en ningún otro sitio.
- **Comprobación de cuenta y pestaña Comunidad:** el launcher envía el usuario y ese mismo hash por HTTPS a un servicio nuestro en la máquina del servidor, a través de un túnel de Cloudflare (que, como intermediario, termina el cifrado). El servicio no guarda el hash y limita los intentos. La dirección del túnel llega en el estado firmado por la clave del servidor: quien controlase esa clave podría desviarla.
- **El `.exe` no está firmado con Authenticode** (cuesta dinero), por eso Windows SmartScreen avisa. La comprobación de verdad es la del punto 3 de arriba.
- El servidor tiene que protegerse en el propio servidor (lista blanca, contraseñas, límites). El launcher no amplía lo que puede hacer un cliente normal.

## Para el mantenedor

### Modelo de claves

- **Clave maestra:** firma la configuración del launcher y las actualizaciones del `.exe`. Su clave privada permanece cifrada con DPAPI en el PC del mantenedor y no se usa en el servidor. Autoriza, entre otras cosas, qué claves públicas de estado acepta el launcher.
- **Clave de estado:** firma únicamente los datos efímeros del servidor (`pz-status.json`). Su clave privada vive en el servidor recolector y su clave pública se distribuye dentro de `launcher_config.json`, protegida por la firma de la clave maestra.

Separarlas limita el daño: si se comprometiera la clave de estado, se podría falsificar temporalmente el panel del servidor, pero no cambiar la configuración, aprobar jars ni firmar una actualización del launcher. Para revocarla se elimina su clave pública de la configuración, se añade una nueva y se firma la siguiente secuencia con la clave maestra.

- **La clave de firma:**
  - Se crea con `python tools/firma.py clave` y queda cifrada en `%APPDATA%\SpanishWorldLauncher-firma\`.
  - **Copia de seguridad:** `python tools/firma.py copia <USB>`, cifrada con frase. Si se pierde, habrá que publicar un `.exe` nuevo con otra clave pública.
  - **Nunca** se sube al repositorio, a GitHub Actions ni a un chat.
- **Cambio de temporada o de mods:**
  1. Edita `launcher_config.json`.
  2. Ejecuta `python tools/firma.py jars` y revisa los NUEVO/CAMBIA.
  3. Ejecuta `python tools/firma.py firmar`.
  4. Sube `launcher_config.json` y `launcher_config.json.sig`.
- **Publicar una versión nueva del launcher (actualización automática):**
  1. Sube la versión en `swl/__init__.py` y escribe **`notas/vX.Y.Z.md`** con lo nuevo de esa versión (sin notas, GitHub Actions no publica). Haz commit y crea la etiqueta `vX.Y.Z`. GitHub Actions compila el `.exe` y publica el release con el título «SpanishWorld PZ Launcher X.Y.Z» y esas notas.
  2. Cuando termine, ejecuta `python tools/firma.py exe vX.Y.Z`: baja el `.exe`, comprueba que lo compiló GitHub Actions, lo firma y sube `SpanishWorldLauncher.exe.sig`.
  3. Desde ese momento, cada launcher que se abra lo descarga, comprueba la firma y avisa con «Actualizar ahora»; si no se pulsa, se aplica la próxima vez que se abra.
  4. **Siempre:** comprueba que el botón «DESCARGA AQUÍ» del README lleva a la versión nueva (el enlace es `releases/latest/download/...`; no se pone nunca un número de versión fijo). Si el release sale como borrador o prerelease, `latest` no cambia.
- **Recomendado en GitHub:**
  - 2FA en la cuenta;
  - protección de la rama `main` (sin push forzado, con revisión);
  - commits firmados;
  - y Dependabot para avisos de seguridad.

## Informar de un fallo de seguridad

Por privado al staff en [Discord](https://discord.gg/XVmdp2uetP). No lo publiques antes de que esté arreglado.

---

**English (short):**
- Verify the download with `gh attestation verify SpanishWorldLauncher.exe --repo aMotaure/SpanishWorld-PZ-Launcher`.
- The remote config is Ed25519-signed with an offline key and has anti-rollback. ZombieBuddy pre-approval only covers jar SHA-256 hashes in the signed allowlist.
- Credentials are DPAPI-encrypted. The server identity is checked through A2S before joining.
- The UI uses a strict CSP and escapes all external data.
- Builds run in CI with hash-pinned dependencies, SHA-pinned actions and SLSA provenance.
