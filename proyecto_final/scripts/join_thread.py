#!/usr/bin/env python3
"""Join C and S to the BR dataset without displaying the dataset on screen."""

import ipaddress
import os
import re
import subprocess
import sys
import termios
import time
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path

import serial
import yaml

ROOT = Path(__file__).resolve().parents[1]
ROLES = ("br", "c", "s")
ATTACHED = {"child", "router", "leader"}
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
ERROR = re.compile(r"Error \d+:\s*[A-Za-z]+")
PING_STATS = re.compile(r"(\d+) packets? transmitted, (\d+) packets? received", re.I)


def command(port, action, *, value=None, seconds=3, completion=None):
    text = f"{action} {value}" if value else action
    port.reset_input_buffer()
    port.write((text + "\r").encode())
    port.flush()
    deadline = time.monotonic() + seconds
    data = bytearray()
    while time.monotonic() < deadline:
        data.extend(port.read(max(1, min(port.in_waiting, 4096))))
        cleaned = ANSI.sub("", data.decode(errors="replace")).replace("uart:~$", "")
        lines = [line.strip() for line in cleaned.splitlines()]
        if completion is not None and completion.search(cleaned):
            return lines
        for index, line in enumerate(lines):
            if line == "Done" and completion is None:
                return [entry for entry in lines[:index] if entry and entry != text]
            if ERROR.fullmatch(line):
                raise RuntimeError(f"{port.port}: {action} devolvió {line}.")
    raise RuntimeError(f"{port.port}: la consola no confirmó {action}.")


def dataset(port):
    entries = command(port, "ot dataset active -x")
    for entry in entries:
        if len(entry) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]{32,508}", entry):
            return entry.lower()
    raise RuntimeError(f"{port.port}: no se pudo obtener el dataset activo.")


def state(port):
    for line in command(port, "ot state"):
        if line in ATTACHED or line in {"disabled", "detached"}:
            return line
    raise RuntimeError(f"{port.port}: falta el estado de Thread.")


def open_ports(stack):
    inventory = yaml.safe_load((ROOT / "config/ports.local.yaml").read_text())
    devices = {role: inventory[role]["console_port"] for role in ROLES}
    if len(set(devices.values())) != len(ROLES):
        raise RuntimeError("Los tres puertos de consola deben ser distintos.")
    for role, device in devices.items():
        if not device or not device.startswith("/dev/cu.") or not Path(device).exists():
            raise RuntimeError(f"No está disponible la consola de {role.upper()}.")
        tty = device.replace("/dev/cu.", "/dev/tty.")
        if subprocess.run(["lsof", "-t", device, tty], stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL).returncode == 0:
            raise RuntimeError(f"Cierra el monitor serial de {role.upper()}.")
    ports = {}
    for role, device in devices.items():
        port = serial.Serial(baudrate=115200, timeout=0.15, write_timeout=1, exclusive=True)
        port.port = device
        port.rts = False
        port.dtr = False
        stack.enter_context(port)
        settings = termios.tcgetattr(port.fileno())
        settings[2] &= ~termios.HUPCL
        termios.tcsetattr(port.fileno(), termios.TCSANOW, settings)
        ports[role] = port
    time.sleep(2)
    for port in ports.values():
        port.write(b"\r")
    time.sleep(0.2)
    return ports


def backup(datasets):
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder = ROOT / ".host-data" / "thread" / stamp
    folder.mkdir(parents=True, mode=0o700)
    for role, value in datasets.items():
        path = folder / f"{role}-dataset.hex"
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as stream:
            stream.write(value + "\n")
    print(f"Respaldos privados guardados en {folder.relative_to(ROOT)}.", flush=True)


def start(port):
    if state(port) == "disabled":
        command(port, "ot ifconfig up")
        command(port, "ot thread start")


def wait_for_mesh(ports):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        states = {role: state(port) for role, port in ports.items()}
        if set(states.values()) <= ATTACHED:
            partitions = {}
            for role, port in ports.items():
                lines = command(port, "ot leaderdata")
                for line in lines:
                    if match := re.fullmatch(r"Partition ID:\s*(\d+)", line):
                        partitions[role] = match.group(1)
            if len(partitions) == len(ports) and len(set(partitions.values())) == 1:
                for role in ROLES:
                    print(f"{role.upper()} · {states[role]} · Partition ID {partitions[role]}")
                return
        time.sleep(1)
    raise RuntimeError(f"No se observó una partición común en 120 s. Roles finales: {states}.")


def run():
    if not sys.stdin.isatty():
        raise RuntimeError("Ejecuta este programa en tu Terminal interactiva.")
    with ExitStack() as stack:
        ports = open_ports(stack)
        if "SoilSense-L4F" not in command(ports["br"], "ot networkname"):
            raise RuntimeError("El BR no presenta la red SoilSense-L4F. Se conservan los datasets.")
        originals = {role: dataset(port) for role, port in ports.items()}
        backup(originals)
        reference = originals["br"]
        start(ports["br"])
        for role in ("c", "s"):
            port = ports[role]
            if originals[role] != reference:
                if state(port) != "disabled":
                    command(port, "ot thread stop")
                command(port, "ot ifconfig down")
                command(port, "ot dataset set active", value=reference)
                if dataset(port) != reference:
                    raise RuntimeError(f"No se pudo verificar el dataset aplicado a {role.upper()}.")
            start(port)
        print("Esperando un mismo Partition ID en BR, C y S.", flush=True)
        wait_for_mesh(ports)

        address = next(line for line in command(ports["s"], "ot ipaddr mleid") if ":" in line)
        address = str(ipaddress.IPv6Address(address))
        print(f"ML-EID de S: {address}")
        results = command(ports["c"], f"ot ping async {address} 8 3 1 64 3",
                          seconds=16, completion=PING_STATS)
        for line in results:
            if match := PING_STATS.search(line):
                print(f"C → S · {line}")
                if int(match.group(2)) == 0:
                    raise RuntimeError("C y S comparten partición, pero el ping no recibió respuestas.")
                return
        raise RuntimeError("No se encontró el resultado del ping C → S.")


if __name__ == "__main__":
    try:
        run()
    except (KeyError, OSError, RuntimeError, StopIteration, ValueError) as exc:
        if isinstance(exc, RuntimeError):
            print(str(exc), file=sys.stderr)
        else:
            print(f"Fallo local: {type(exc).__name__}. Revisa el inventario y los puertos.", file=sys.stderr)
        raise SystemExit(1) from None
