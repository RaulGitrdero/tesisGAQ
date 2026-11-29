"""
llaves.py
Construcción de llaves del catálogo maestro (Python puro, sin pandas).

Es un port fiel de las funciones `clean`, `strip_acc`, `clave`, `parse_gc`,
`norm_kz`, `norm_sexo` y `add_keys` de `tools/build_catalogo.py`. Las llaves
que produce deben coincidir EXACTAMENTE con las columnas `parvada_codigo` y
`caseta_codigo` de los CSV del catálogo (lo verifica tests/test_llaves.py
sobre los 24,606 registros de `bd_con_llaves.csv`).

Formato de los textos crudos en las hojas BD / Encasetado de GAQ:
    granja cruda : "Nombre- ciclo / año"   ej. "Tehuantepec- 1 / 26"
    caseta cruda : "Kz 1"  (también aparece "Kz10" sin espacio)

Llaves:
    granja_clave   = clave(nombre)                    ej. TEHUANTEPEC
    parvada_codigo = {clave}-C{ciclo}-{aa}            ej. TEHUANTEPEC-C1-26
    caseta_codigo  = {parvada_codigo}-K{n}            ej. TEHUANTEPEC-C1-26-K1

Decisión sobre el alias LOS_MOCHIS -> MOCHIS:
    En build_catalogo.py el alias solo se aplica al construir cat_granja (la
    hoja "Orden granjas" dice "Los Mochis" y las hojas BD/Encasetado dicen
    "Mochis"); NO se aplica dentro de add_keys, así que `parvada_codigo` y
    `caseta_codigo` se construyen con la clave sin alias.
    Para conservar la equivalencia exacta con los CSV:
      - `granja_clave(nombre)` SÍ aplica el alias (identifica a la granja
        física y es la que se compara contra granja.granja_clave);
      - `parvada_codigo` / `caseta_codigo` usan `clave()` SIN alias, igual
        que build_catalogo.py.
    Con los datos actuales ambos caminos dan lo mismo (en BD no aparece
    ningún "Los Mochis"), por lo que la equivalencia es de 100 %.
"""

import re
import unicodedata
from functools import lru_cache

# Mismo sitio con distinto nombre entre hojas (ver build_catalogo.py).
ALIAS = {"LOS_MOCHIS": "MOCHIS"}

_GC = re.compile(r"^(.*?)\s*-\s*(\d+)\s*/\s*(\d{2})$")
_DIGITOS = re.compile(r"(\d+)")


def strip_acc(s):
    """Quita acentos/diacríticos (NFD y descarte de marcas combinantes)."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def clean(s):
    """Colapsa espacios en blanco y recorta extremos (como str(s) en pandas)."""
    return re.sub(r"\s+", " ", str(s)).strip()


def clave(s):
    """Clave canónica: sin acentos, mayúsculas, no alfanumérico -> '_'."""
    return re.sub(r"[^A-Z0-9]+", "_", strip_acc(clean(s)).upper()).strip("_")


def parse_granja_ciclo(granja_raw):
    """'Tehuantepec- 1 / 26' -> ('Tehuantepec', 1, 2026).
    Devuelve (None, None, None) si el texto no tiene el formato esperado."""
    if granja_raw is None:
        return (None, None, None)
    m = _GC.match(clean(granja_raw))
    if not m:
        return (None, None, None)
    return (clean(m.group(1)), int(m.group(2)), 2000 + int(m.group(3)))


def granja_clave(nombre):
    """Clave de la granja física (con alias LOS_MOCHIS -> MOCHIS).
    Recibe el nombre YA separado del ciclo (ej. 'Tehuantepec')."""
    if nombre is None:
        return None
    c = clave(nombre)
    if not c:
        return None
    return ALIAS.get(c, c)


def granja_clave_flexible(texto):
    """Clave de granja aceptando tanto 'Tehuantepec' como 'Tehuantepec- 1 / 26'.
    Útil para fuentes donde no se sabe si el nombre trae ciclo (CONSUMOS)."""
    nombre, _, _ = parse_granja_ciclo(texto)
    return granja_clave(nombre if nombre else texto)


@lru_cache(maxsize=4096)
def parvada_codigo(granja_raw):
    """'Tehuantepec- 1 / 26' -> 'TEHUANTEPEC-C1-26' (None si no parsea).
    Usa clave() sin alias para ser idéntico a build_catalogo.py."""
    nombre, ciclo, anio = parse_granja_ciclo(granja_raw)
    if not nombre:
        return None
    gk = clave(nombre)
    if not gk:
        return None
    return f"{gk}-C{ciclo}-{str(anio)[2:]}"


def norm_kz(k):
    """'Kz10' / 'Kz 10' / 10 -> 'Kz 10'; None si no hay dígitos."""
    if k is None:
        return None
    m = _DIGITOS.search(str(k))
    return f"Kz {int(m.group(1))}" if m else None


def norm_sexo(s):
    """Normaliza el sexo de Encasetado a Macho / Hembra / Mixto (o None)."""
    if s is None:
        return None
    s = clean(s).lower()
    if s == "macho":
        return "Macho"
    if s == "hembra":
        return "Hembra"
    if s.startswith("m /") or s == "mixto":
        return "Mixto"
    return None


@lru_cache(maxsize=8192)
def caseta_codigo(granja_raw, kz_raw):
    """('Tehuantepec- 1 / 26', 'Kz 1') -> 'TEHUANTEPEC-C1-26-K1' (None si no parsea)."""
    pc = parvada_codigo(granja_raw)
    kz = norm_kz(kz_raw)
    if pc is None or kz is None:
        return None
    n = _DIGITOS.search(kz).group(1)
    return f"{pc}-K{n}"
