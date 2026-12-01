"""Consulta A2S_INFO al servidor (estado en linea, jugadores y SteamID del servidor).

El SteamID esperado va en la configuracion firmada. Antes de JUGAR se comprueba que el
host responde con ese SteamID: si alguien secuestra el DNS (spanishworld.ddns.net) y
monta un servidor falso para robar el hash de la contrasena, el launcher no conecta.
Es una barrera, no una garantia: A2S va por UDP sin autenticar.
"""

from __future__ import annotations

import socket
import struct
from dataclasses import dataclass

_REQ = b"\xff\xff\xff\xffTSource Engine Query\x00"
_RULES_REQ = b"\xff\xff\xff\xffV"


def persistent_id(steam_id: int | None) -> bool:
    """Solo un SteamID de servidor persistente (tipo 3, con token GSLT) sirve para fijar identidad.
    Los anonimos (tipo 4) cambian en cada reinicio del servidor."""
    return steam_id is not None and ((steam_id >> 52) & 0xF) == 3


@dataclass
class ServerInfo:
    name: str
    players: int
    max_players: int
    steam_id: int | None


def query(host: str, port: int, timeout: float = 2.5) -> ServerInfo | None:
    try:
        ip = socket.gethostbyname(host)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(timeout)
        try:
            s.sendto(_REQ, (ip, port))
            d, _ = s.recvfrom(4096)
            if d[4:5] == b"A" and len(d) >= 9:
                s.sendto(_REQ + d[5:9], (ip, port))
                d, _ = s.recvfrom(4096)
        finally:
            s.close()
        if d[:4] != b"\xff\xff\xff\xff" or d[4:5] != b"I":
            return None
        p = 6

        def cstr() -> str:
            nonlocal p
            e = d.index(b"\x00", p)
            v = d[p:e].decode("utf-8", "replace")
            p = e + 1
            return v

        name = cstr()
        cstr()
        cstr()
        cstr()
        p += 2
        players, max_players = d[p], d[p + 1]
        p += 3 + 4
        cstr()
        steam_id = None
        if p < len(d):
            edf = d[p]
            p += 1
            if edf & 0x80:
                p += 2
            if edf & 0x10 and p + 8 <= len(d):
                steam_id = struct.unpack("<Q", d[p:p + 8])[0]
        return ServerInfo(name[:80], players, max_players, steam_id)
    except (OSError, ValueError, IndexError, struct.error):
        return None


def _parse_rules(data: bytes) -> dict[str, str]:
    if data[:5] != b"\xff\xff\xff\xffE" or len(data) < 7:
        raise ValueError("respuesta A2S_RULES invalida")
    count = struct.unpack_from("<H", data, 5)[0]
    pos = 7
    out: dict[str, str] = {}
    for _ in range(count):
        end = data.index(b"\x00", pos)
        key = data[pos:end].decode("utf-8", "replace")
        pos = end + 1
        end = data.index(b"\x00", pos)
        out[key] = data[pos:end].decode("utf-8", "replace")
        pos = end + 1
    return out


def _receive_rules(sock: socket.socket) -> bytes:
    first, _ = sock.recvfrom(65535)
    if first[:4] != b"\xfe\xff\xff\xff":
        return first
    packets: dict[int, bytes] = {}
    packet_id = first[4:8]
    current = first
    total = 0
    while True:
        if current[:8] != b"\xfe\xff\xff\xff" + packet_id or len(current) < 12:
            raise ValueError("paquete A2S dividido invalido")
        total = current[8]
        number = current[9]
        packets[number] = current[12:]
        if len(packets) >= total:
            return b"".join(packets[i] for i in range(total))
        current, _ = sock.recvfrom(65535)


def rules(host: str, port: int, timeout: float = 2.5) -> dict[str, str] | None:
    try:
        ip = socket.gethostbyname(host)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        try:
            sock.sendto(_RULES_REQ + b"\xff\xff\xff\xff", (ip, port))
            challenge, _ = sock.recvfrom(4096)
            if challenge[:5] != b"\xff\xff\xff\xffA" or len(challenge) < 9:
                return None
            sock.sendto(_RULES_REQ + challenge[5:9], (ip, port))
            return _parse_rules(_receive_rules(sock))
        finally:
            sock.close()
    except (OSError, ValueError, IndexError, struct.error):
        return None
