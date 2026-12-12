"""Lanzador directo para levantar FastAPI (terminal o F5 en Spyder) y abrir /docs."""

from __future__ import annotations

import argparse
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent


def _resolve_python_executable() -> str:
    """Prioriza el interprete del .venv local si existe."""
    candidates = [
        PROJECT_ROOT / ".venv" / "Scripts" / "python.exe",
        PROJECT_ROOT / ".venv" / "bin" / "python",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def _is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.4)
        return sock.connect_ex((host, port)) == 0


def build_uvicorn_command(
    host: str = "127.0.0.1",
    port: int = 8000,
    reload: bool = False,
) -> list[str]:
    """Construye el comando uvicorn reproducible apuntando a src/."""
    cmd = [
        _resolve_python_executable(),
        "-m",
        "uvicorn",
        "olist_dwh.api.main:app",
        "--app-dir",
        str(PROJECT_ROOT / "src"),
        "--host",
        host,
        "--port",
        str(port),
    ]
    if reload:
        cmd.append("--reload")
    return cmd


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Levanta Olist Commerce BI + API REST FastAPI y abre el navegador."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Host de escucha.")
    parser.add_argument("--port", type=int, default=8000, help="Puerto de escucha.")
    parser.add_argument(
        "--reload",
        action="store_true",
        help="Activa recarga automatica para desarrollo.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="No abrir automaticamente el navegador en /docs.",
    )
    args = parser.parse_args()

    dashboard_url = f"http://{args.host}:{args.port}/"
    docs_url = f"http://{args.host}:{args.port}/docs"
    if _is_port_open(args.host, args.port):
        print(
            f"Olist Commerce BI ya esta escuchando en {dashboard_url} (Swagger: {docs_url})"
        )
        if not args.no_browser:
            webbrowser.open(dashboard_url)
        return

    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    cmd = build_uvicorn_command(host=args.host, port=args.port, reload=args.reload)
    print(
        f"Iniciando Olist Commerce BI en {dashboard_url} (Swagger: {docs_url}) — Ctrl + C para detener..."
    )

    proc = subprocess.Popen(cmd, cwd=str(PROJECT_ROOT), env=env)
    try:
        for _ in range(40):
            if proc.poll() is not None:
                sys.exit(proc.returncode or 1)
            if _is_port_open(args.host, args.port):
                if not args.no_browser:
                    webbrowser.open(dashboard_url)
                break
            time.sleep(0.25)
        proc.wait()
    except KeyboardInterrupt:
        proc.terminate()
        proc.wait(timeout=5)


if __name__ == "__main__":
    main()
