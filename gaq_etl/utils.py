"""
utils.py
Utilidades compartidas: descubrimiento de archivos por patrón, hash de
contenido (para detectar cambios), y conversión segura de valores de Excel.
"""

import hashlib
import re
import logging
from datetime import datetime, date
from pathlib import Path


def setup_logger(log_path):
    logger = logging.getLogger("gaq_etl")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(fh)

    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(ch)
    return logger


def find_latest_matching_file(folder: Path, pattern: str):
    """Busca en `folder` el archivo más reciente cuyo nombre haga match con
    `pattern` (regex, case-insensitive). Devuelve None si no hay ninguno."""
    rx = re.compile(pattern, re.IGNORECASE)
    candidates = [
        f for f in folder.glob("*.xlsx")
        if rx.match(f.name) and not f.name.startswith("~$")
    ]
    if not candidates:
        return None
    return max(candidates, key=lambda f: f.stat().st_mtime)


def file_md5(path: Path) -> str:
    """Hash MD5 del contenido del archivo, para detectar si cambió desde
    la última corrida (evita reprocesar archivos sin cambios)."""
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def safe(v):
    """Normaliza un valor de celda de Excel a algo listo para SQLite:
    - None se mantiene None
    - datetime/date se formatean como 'YYYY-MM-DD'
    - strings de error de Excel (#REF!, #N/A, etc.) se convierten a None
    - todo lo demás se deja tal cual
    """
    if v is None:
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    if isinstance(v, str):
        s = v.strip()
        if s.startswith("#") or s == "":
            return None
        return s
    return v


def g(row, i, default=None):
    """Acceso seguro a row[i] sin IndexError cuando las filas tienen
    distinto ancho (muy común en estos archivos)."""
    return row[i] if i < len(row) else default
