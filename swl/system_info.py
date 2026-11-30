"""Componentes del PC: RAM instalada, procesador, grafica y Windows."""

from __future__ import annotations

import ctypes
import platform
from dataclasses import dataclass, field


def installed_ram_gb() -> int:
    """RAM instalada en GB enteros (como PZMemoryTool: GetPhysicallyInstalledSystemMemory)."""
    try:
        kb = ctypes.c_ulonglong(0)
        if ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb)):
            return round(kb.value / 1024 / 1024)
    except (AttributeError, OSError):
        pass

    class MemStatus(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    m = MemStatus()
    m.dwLength = ctypes.sizeof(MemStatus)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return round(m.ullTotalPhys / 1024 ** 3)


def _reg(hive_name: str, key: str, value: str) -> object | None:
    try:
        import winreg

        hive = getattr(winreg, hive_name)
        with winreg.OpenKey(hive, key) as k:
            return winreg.QueryValueEx(k, value)[0]
    except (ImportError, OSError):
        return None


def cpu_name() -> str:
    v = _reg("HKEY_LOCAL_MACHINE", r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString")
    return str(v).strip() if v else platform.processor()


@dataclass
class Gpu:
    name: str
    vram_gb: float | None


def gpus() -> list[Gpu]:
    """Graficas del registro de la clase Display (qwMemorySize da la VRAM real > 4 GB)."""
    out: list[Gpu] = []
    try:
        import winreg
    except ImportError:
        return out
    base = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base) as root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                except OSError:
                    break
                i += 1
                if not sub.isdigit():
                    continue
                try:
                    with winreg.OpenKey(root, sub) as k:
                        name = str(winreg.QueryValueEx(k, "DriverDesc")[0])
                        vram: float | None = None
                        for val in ("HardwareInformation.qwMemorySize", "HardwareInformation.MemorySize"):
                            try:
                                raw = winreg.QueryValueEx(k, val)[0]
                                n = int.from_bytes(raw, "little") if isinstance(raw, bytes) else int(raw)
                                if n > 0:
                                    vram = round(n / 1024 ** 3, 1)
                                    break
                            except (OSError, ValueError, TypeError):
                                continue
                        if all(g.name != name for g in out):
                            out.append(Gpu(name, vram))
                except OSError:
                    continue
    except OSError:
        pass
    real = [g for g in out if g.vram_gb and "virtual" not in g.name.lower()]
    out = real or out
    out.sort(key=lambda g: g.vram_gb or 0, reverse=True)
    return out


def windows_version() -> str:
    build = _reg("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber")
    try:
        b = int(str(build))
    except (TypeError, ValueError):
        return platform.platform()
    return f"Windows {'11' if b >= 22000 else '10'} (build {b})"


@dataclass
class SystemInfo:
    ram_gb: int
    cpu: str
    gpus: list[Gpu] = field(default_factory=list)
    os: str = ""


def collect() -> SystemInfo:
    return SystemInfo(installed_ram_gb(), cpu_name(), gpus(), windows_version())
