"""Traduccion al ingles de los mensajes del motor, en la frontera con la interfaz.

El motor escribe en espanol. Si el jugador eligio ingles, app.py pasa cada texto por
to_en(). Los patrones con grupos conservan numeros, nombres y rutas.
"""

from __future__ import annotations

import re

_EXACT: dict[str, str] = {
    "El servidor está en mantenimiento.": "The server is under maintenance.",
    "El servidor se reiniciará pronto.": "The server will restart soon.",
    "El servidor aún no ha cargado la versión nueva de los mods.":
        "The server has not loaded the new mod version yet.",
    "Juego": "Game", "Juego cerrado": "Game closed", "Mods de la colección": "Collection mods",
    "ZombieBuddy": "ZombieBuddy", "Memoria RAM": "RAM", "Opciones de lanzamiento de Steam": "Steam launch options",
    "Mods Java": "Java mods",
    "Orden de mods": "Mod order", "Cuenta": "Account", "Espacio en disco": "Disk space",
    "Última partida": "Last session",
    "Cierra Project Zomboid y vuelve a pulsar Reparar.": "Close Project Zomboid and press Repair again.",
    "Sin conflictos.": "No conflicts.",
    "Igual que el servidor.": "Same as the server.",
    "Mods del servidor puestos en su orden (tus mods extra se conservan).":
        "Server mods set in their order (your extra mods are kept).",
    "Aún no has puesto tu usuario y contraseña en la pestaña Cuenta.":
        "You have not entered your username and password in the Account tab yet.",
    "La última partida se quedó sin memoria (OutOfMemoryError).": "Your last session ran out of memory (OutOfMemoryError).",
    "El servidor rechazó la conexión por mods Java.": "The server rejected the connection because of Java mods.",
    "No encuentro Project Zomboid. Instálalo desde Steam.": "Project Zomboid was not found. Install it from Steam.",
    "No encuentro Project Zomboid. Instálalo desde Steam o elige su carpeta.":
        "Project Zomboid was not found. Install it from Steam or choose its folder.",
    "Cierra Project Zomboid antes de continuar.": "Close Project Zomboid before continuing.",
    "Abre Steam e inicia sesión antes de continuar.": "Open Steam and sign in before continuing.",
    "Instalación cancelada.": "Installation cancelled.",
    "ZombieBuddy no ha quedado bien instalado.": "ZombieBuddy was not installed correctly.",
    "La memoria del juego no ha quedado como se pidió.": "The game memory was not set as requested.",
    "Ya hay una instalación en marcha.": "An installation is already running.",
    "Valores de memoria no válidos.": "Invalid memory values.",
    "Error inesperado": "Unexpected error",
    "Datos no válidos.": "Invalid data.",
    "Se aplicará la próxima vez que abras el juego desde el launcher.":
        "It will apply the next time you open the game from the launcher.",
    "El juego ya está abierto.": "The game is already open.",
    "1 problema arreglado.": "1 problem fixed.",
    "1 cosa que tienes que revisar.": "1 thing you need to check.",
    "Todo está bien.": "Everything is fine.",
    "En esa carpeta no está Project Zomboid.": "Project Zomboid is not in that folder.",
    "El mínimo no puede ser mayor que el máximo.": "The minimum cannot be higher than the maximum.",
    "El mínimo tiene que ser de al menos 1 GB.": "The minimum must be at least 1 GB.",
    "Escribe un nombre de usuario.": "Enter a username.",
    "El nombre de usuario es demasiado largo.": "The username is too long.",
    "Escribe una contraseña.": "Enter a password.",
    "No se encuentra ZombieBuddy en el Workshop. Suscribete a la coleccion y espera a que Steam lo descargue.":
        "ZombieBuddy was not found in the Workshop. Subscribe to the collection and wait for Steam to download it.",
    "El usuario solo puede tener letras, números, espacios, '_', '-' y '.', hasta 32 caracteres.":
        "The username can only contain letters, numbers, spaces, '_', '-' and '.', up to 32 characters.",
    "El servidor que responde en esa dirección NO es Spanish World (identidad distinta). Por seguridad no se "
    "conecta. Avisa en Discord.":
        "The server answering at that address is NOT Spanish World (different identity). For your safety the "
        "launcher will not connect. Please tell us on Discord.",
    "Comprobaciones previas": "Checks", "Cuenta del servidor": "Server account", "Verificacion final": "Final check",
    "En el orden correcto.": "In the right order.",
    "Compatibilidad de mods": "Mod compatibility", "Versión de los mods": "Mod versions",
    "Mods sin descargar": "Mods not downloaded", "Choques entre mods": "Mod overlaps",
    "Sin dependencias que falten ni mods incompatibles activados a la vez.":
        "No missing dependencies and no incompatible mods enabled together.",
    "Ningún mod pisa ficheros de otro.": "No mod overwrites another mod's files.",
    "Mods incompatibles": "Incompatible mods",
}

# Frases de los avisos de compatibilidad (llevan ids de mods en medio).
_PHRASES: list[tuple[str, str]] = [
    (" necesita ", " needs "), ("descargado pero no activado", "downloaded but not enabled"),
    ("sin descargar", "not downloaded"), (" es incompatible con ", " is incompatible with "),
    (" es para el juego hasta ", " is for game versions up to "), (" o más nuevo", " or newer"),
    (" y ", " and "), (" más)", " more)"),
    ("Reglas de orden contradictorias en: ", "Contradictory order rules in: "), ("Avisa en Discord.", "Tell us on Discord."),
    (" mods del servidor no están en tu PC ", " server mods are not on your PC "),
    ("el juego los descarga al entrar al servidor.", "the game downloads them when joining the server."),
    (" ficheros que traen varios mods; el orden decide cuál gana. Los mayores: ",
     " files shipped by several mods; the load order decides which one wins. Biggest: "),
    (" ficheros, gana ", " files, winner "), (" funciones Lua definidas en varios mods.", " Lua functions defined by several mods."),
]
_PHRASE_HINTS = ("necesita ", "incompatible con", "es para el juego", "Reglas de orden", "no están en tu PC", "ficheros que traen")

_PATTERNS: list[tuple[re.Pattern[str], str]] = [(re.compile(p), r) for p, r in [
    (r"^Has denegado (\d+) mods Java \((.*)\)\. Pulsa 'Revisar permisos Java' para volver a decidir\.$",
     r"You denied \1 Java mods (\2). Press 'Review Java permissions' to decide again."),
    (r"^(\d+) mods Java por decidir: te preguntamos al pulsar Jugar\.$", r"\1 Java mods to decide: we will ask when you press Play."),
    (r"^(\d+) mods Java permitidos\.$", r"\1 Java mods allowed."),
    (r"^Faltan o se están actualizando (\d+) mods\. Se ha abierto la colección: pulsa 'Suscribirse a todo' y "
     r"espera a que Steam termine\.$",
     r"\1 mods are missing or updating. The collection has been opened: press 'Subscribe to all' and wait for "
     r"Steam to finish."),
    (r"^(\d+) mods descargados y al día\.$", r"\1 mods downloaded and up to date."),
    (r"^No se pudo consultar Steam: (.*)$", r"Could not query Steam: \1"),
    (r"^Versión (.*) bien instalada\.$", r"Version \1 installed correctly."),
    (r"^Ajustada a (.*)\.$", r"Set to \1."),
    (r"^Tienes memoria puesta en las opciones de lanzamiento de Steam.*$",
     "You have memory set in Steam's launch options and it overrides the launcher. In Steam: Project Zomboid > "
     "Properties > Launch options, and delete anything with -Xms or -Xmx."),
    (r"^(\d+) aprobadas y (\d+) que habías denegado, corregidas\.$", r"\1 approved and \2 you had denied, fixed."),
    (r"^(\d+) mods Java han cambiado y aún no los ha validado el equipo de Spanish World \((.*)\)\. .*$",
     r"\1 Java mods have changed and the Spanish World team has not validated them yet (\2). They are not "
     r"approved automatically: ZombieBuddy will ask you when the game starts. If in doubt, ask on Discord first."),
    (r"^Usuario (.*) guardado\.$", r"User \1 saved."),
    (r"^Usuario (.*) guardado otra vez en el juego\.$", r"User \1 saved again in the game."),
    (r"^Solo quedan (.*) GB libres en el disco del juego\. Libera espacio\.$",
     r"Only \1 GB free on the game drive. Free up some space."),
    (r"^(\d+) GB libres\.$", r"\1 GB free."),
    (r"^(.*) Si vuelve a pasar, usa 'Archivos para soporte'\.$", r"\1 If it happens again, use 'Support files'."),
    (r"^Steam no ha terminado de descargar (\d+) mods\.$", r"Steam has not finished downloading \1 mods."),
    (r"^(\d+) problemas arreglados\.$", r"\1 problems fixed."),
    (r"^(\d+) cosas que tienes que revisar\.$", r"\1 things you need to check."),
    (r"^Error al reparar: (.*)$", r"Repair error: \1"),
    (r"^No se pudo guardar en el juego: (.*)$", r"Could not save it in the game: \1"),
    (r"^El máximo no puede pasar de (\d+) GB en este equipo\.$", r"The maximum cannot exceed \1 GB on this PC."),
    (r"^La copia del Workshop no trae (.*)$", r"The Workshop copy does not include \1"),
    (r"^Desactivados porque chocan con mods del servidor: (.*)$", r"Disabled because they clash with server mods: \1"),
]]


def to_en(text: str) -> str:
    if not isinstance(text, str) or not text:
        return text
    if text in _EXACT:
        return _EXACT[text]
    if any(h in text for h in _PHRASE_HINTS):
        for es, en in _PHRASES:
            text = text.replace(es, en)
        return text
    # resumen compuesto: "1 problema arreglado. 2 cosas que..."
    parts = re.split(r"(?<=\.) (?=\d)", text)
    if len(parts) > 1:
        return " ".join(to_en(p) for p in parts)
    for pat, rep in _PATTERNS:
        if pat.match(text):
            return pat.sub(rep, text)
    return text
