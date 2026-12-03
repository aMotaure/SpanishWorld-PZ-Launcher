"""Matrices 4x4 (convenio de columna) y pose del esqueleto a partir de un .x con animacion."""

from __future__ import annotations

import math


def identity():
    return [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]


def mul(a, b):
    return [[a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c] + a[r][3] * b[3][c] for c in range(4)] for r in range(4)]


def apply(m, v):
    x, y, z = v
    return [m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
            m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
            m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3]]


def inverse(m):
    a = [list(m[r]) + identity()[r] for r in range(4)]
    for c in range(4):
        p = max(range(c, 4), key=lambda r: abs(a[r][c]))
        a[c], a[p] = a[p], a[c]
        d = a[c][c]
        a[c] = [v / d for v in a[c]]
        for r in range(4):
            if r != c:
                f = a[r][c]
                a[r] = [u - f * v for u, v in zip(a[r], a[c])]
    return [row[4:] for row in a]


def translation(t):
    m = identity()
    for i in range(3):
        m[i][3] = t[i]
    return m


def scaling(s):
    m = identity()
    for i in range(3):
        m[i][i] = s[i]
    return m


def euler(deg):
    """Orden XYZ de FBX: Rz * Ry * Rx."""
    out = identity()
    for axis, angle in enumerate(deg):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        m = identity()
        i, j = [(1, 2), (2, 0), (0, 1)][axis]
        m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
        out = mul(m, out)
    return out


def euler_xyz(deg):
    """JOML rotateXYZ usado por ModelAttachment: Rx * Ry * Rz."""
    out = identity()
    for axis, angle in enumerate(deg):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        m = identity()
        i, j = [(1, 2), (2, 0), (0, 1)][axis]
        m[i][i], m[i][j], m[j][i], m[j][j] = c, -s, s, c
        out = mul(out, m)
    return out


def quaternion(w, x, y, z):
    n = math.sqrt(w * w + x * x + y * y + z * z) or 1.0
    w, x, y, z = w / n, x / n, y / n, z / n
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 0.0],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w), 0.0],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y), 0.0],
            [0.0, 0.0, 0.0, 1.0]]


def duration(anim: dict) -> int:
    """Ultimo instante, en tics, de la primera animacion."""
    tracks = next(iter(anim["anims"].values()), {})
    return max((series[-1][0] for keys in tracks.values() for series in keys.values() if series), default=0)


def pose(anim: dict, time: float = 0) -> dict:
    """Matriz de mundo de cada hueso en el instante pedido (tics) de la primera animacion."""
    frames = anim["frames"]
    tracks = next(iter(anim["anims"].values()), {})
    locals_ = {}
    for name, f in frames.items():
        keys = tracks.get(name)
        if not keys:
            locals_[name] = f["local"]
            continue
        pick = lambda kind: next((v for t, v in reversed(keys[kind]) if t <= time), keys[kind][0][1]) if kind in keys else None
        if 4 in keys:
            v = pick(4)
            locals_[name] = [[v[c * 4 + r] for c in range(4)] for r in range(4)]
            continue
        rot, scale, pos = pick(0), pick(1), pick(2)
        m = quaternion(rot[0], -rot[1], -rot[2], -rot[3]) if rot else identity()
        if scale:
            m = mul(m, scaling(scale))
        if pos:
            for i in range(3):
                m[i][3] = pos[i]
        else:
            for i in range(3):
                m[i][3] = f["local"][i][3]
        locals_[name] = m
    world: dict = {}

    def solve(name):
        if name not in world:
            parent = frames[name]["parent"]
            world[name] = mul(solve(parent), locals_[name]) if parent else locals_[name]
        return world[name]

    for name in frames:
        solve(name)
    return world
