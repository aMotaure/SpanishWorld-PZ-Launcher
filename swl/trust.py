"""Firma de la configuracion (Ed25519).

La configuracion remota decide que coleccion se instala, a que servidor se conecta el
jugador y que jar de ZombieBuddy se aprueban: quien la controle puede ejecutar codigo
en el PC de todos los jugadores. Por eso solo se acepta firmada con la clave privada
del mantenedor (que nunca esta en el repositorio ni en GitHub). La clave publica va
dentro del .exe.

La firma cubre los bytes exactos de launcher_config.json, precedidos de un dominio
para que no se pueda reutilizar otra firma de la misma clave para otra cosa.
"""

from __future__ import annotations

import base64

SIGNATURE_DOMAIN = b"SpanishWorldLauncher/config/v1\n"

# Clave publica del mantenedor (Ed25519, 32 bytes en base64). La genera tools/firma.py.
PUBLIC_KEYS: tuple[str, ...] = (
    "6FQtejRsfaPEhigDMh/SeeW/4E38wMlW2SHsIo7WqDo=",
)


def verify(data: bytes, signature_b64: str) -> bool:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    try:
        sig = base64.b64decode(signature_b64.strip().encode("ascii"), validate=True)
    except (ValueError, UnicodeEncodeError):
        return False
    if len(sig) != 64:
        return False
    for key in PUBLIC_KEYS:
        try:
            Ed25519PublicKey.from_public_bytes(base64.b64decode(key)).verify(sig, SIGNATURE_DOMAIN + data)
            return True
        except (InvalidSignature, ValueError):
            continue
    return False
