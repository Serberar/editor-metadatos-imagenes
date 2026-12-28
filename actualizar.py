"""Actualizaciones en Linux: al abrir la app mira la última release de GitHub y, si es más nueva y se
acepta, descarga su .deb, comprueba la huella SHA-256 que publica GitHub y lo instala con apt.

Solo actúa en la copia instalada con el paquete .deb. Si el repositorio es privado, la consulta se hace
con la sesión de GitHub CLI (gh auth login); sin ella no se comprueba nada.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

from version import PAQUETE, REPO, TITULO, VERSION

API = f"https://api.github.com/repos/{REPO}/releases/latest"


def instalada_con_deb():
    return sys.platform.startswith("linux") and Path(__file__).resolve().parent == Path("/usr/share") / PAQUETE


def numeros(version):
    return tuple(int(n) for n in re.findall(r"\d+", version)[:3])


def _gh(*args):
    gh = shutil.which("gh")
    if not gh:
        return None
    r = subprocess.run([gh, "api", *args], capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
    return r.stdout if r.returncode == 0 else None


def ultima_release():
    """La última release, o None si no hay o no se puede ver."""
    pedido = urllib.request.Request(API, headers={"User-Agent": PAQUETE})
    try:
        with urllib.request.urlopen(pedido, timeout=15) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
    datos = _gh(f"repos/{REPO}/releases/latest")
    return json.loads(datos) if datos else None


def paquete_nuevo(release):
    """El .deb de una release más nueva que esta versión, solo si GitHub da su huella; si no, None."""
    if not release or numeros(release.get("tag_name", "")) <= numeros(VERSION):
        return None
    for archivo in release.get("assets", []):
        if re.fullmatch(re.escape(PAQUETE) + r"_[0-9.]+_(all|amd64)\.deb", archivo.get("name", "")) \
                and re.fullmatch(r"sha256:[0-9a-f]{64}", archivo.get("digest") or ""):
            return archivo
    return None


def descargar(archivo):
    pedido = urllib.request.Request(archivo["browser_download_url"], headers={"User-Agent": PAQUETE})
    try:
        with urllib.request.urlopen(pedido, timeout=300) as resp:
            datos = resp.read()
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        datos = _gh("-H", "Accept: application/octet-stream", f"repos/{REPO}/releases/assets/{archivo['id']}")
    if not datos or hashlib.sha256(datos).hexdigest() != archivo["digest"].removeprefix("sha256:"):
        raise RuntimeError("La descarga no coincide con la publicada. No se instala.")
    return datos


def instalar(archivo):
    """Descarga e instala; pkexec pide la contraseña en una ventana del escritorio."""
    datos = descargar(archivo)
    carpeta = Path(tempfile.mkdtemp(prefix=f"{PAQUETE}-"))  # solo la puede tocar este usuario
    try:
        deb = carpeta / f"{PAQUETE}.deb"
        deb.write_bytes(datos)
        r = subprocess.run(["pkexec", "apt-get", "install", "-y", "-o", "DPkg::Lock::Timeout=60", str(deb)],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
    finally:
        shutil.rmtree(carpeta, ignore_errors=True)
    if r.returncode in (126, 127):
        raise RuntimeError("Hace falta tu contraseña para instalar la actualización.")
    if r.returncode:
        raise RuntimeError("No se pudo instalar: " + (r.stderr.strip().splitlines() or ["error de apt"])[-1])


def buscar():
    """El paquete nuevo, o None. Sin conexión no se molesta."""
    try:
        return paquete_nuevo(ultima_release())
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def reabrir():
    os.execv(f"/usr/bin/{PAQUETE}", [f"/usr/bin/{PAQUETE}"])


def comprobar_al_abrir(ventana):
    """Para las apps con ventana de Tk: busca sin bloquear y pregunta antes de instalar."""
    if not instalada_con_deb():
        return
    from tkinter import messagebox
    resultado = {}

    def en_segundo_plano(clave, trabajo, luego):
        def hilo():
            try:
                resultado[clave] = (trabajo(), None)
            except Exception as e:
                resultado[clave] = (None, e)

        def mirar():
            if clave in resultado:
                luego(*resultado.pop(clave))
            else:
                ventana.after(300, mirar)
        threading.Thread(target=hilo, daemon=True).start()
        ventana.after(300, mirar)

    def encontrado(archivo, _error):
        if archivo and messagebox.askyesno(TITULO, "Hay una versión nueva. ¿Instalarla ahora?\n\n"
                                           "La app se cerrará y volverá a abrirse.", parent=ventana):
            en_segundo_plano("instalar", lambda: instalar(archivo), instalado)

    def instalado(_nada, error):
        if error:
            messagebox.showerror(TITULO, str(error), parent=ventana)
        elif messagebox.askokcancel(TITULO, "Actualización instalada. Se vuelve a abrir la app.\n"
                                    "Si tienes algo sin guardar, pulsa Cancelar: se usará la próxima vez.", parent=ventana):
            ventana.destroy()
            reabrir()
    en_segundo_plano("buscar", buscar, encontrado)
