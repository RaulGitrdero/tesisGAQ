"""
Utilidades compartidas por las pruebas (sin Excel y sin pandas).

Las pruebas se corren desde la raíz del proyecto con:
    py -m unittest discover -s tests -v
"""

import csv
import logging
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import loaders  # noqa: E402

CAT_DIR = ROOT / "data" / "catalogo"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def leer(nombre):
    """Lee un CSV de data/catalogo como lista de dicts de texto crudo."""
    with open(CAT_DIR / nombre, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def logger_silencioso():
    lg = logging.getLogger("gaq_etl_pruebas")
    lg.handlers.clear()
    lg.addHandler(logging.NullHandler())
    lg.setLevel(logging.INFO)
    lg.propagate = False
    return lg


def nueva_bd(path=":memory:"):
    conn = sqlite3.connect(path)
    loaders.create_schema(conn, config.SCHEMA_PATH)
    return conn


def _vacio(v):
    return None if v is None or v == "" else v


def granja_raw_por_parvada():
    """parvada_codigo -> texto crudo de granja ("Tehuantepec- 1 / 26").
    Se toma de bd_con_llaves.csv; si una parvada no tiene registros en BD,
    se reconstruye con el formato de Encasetado a partir de cat_parvada."""
    pv = {r["id_parvada"]: r for r in leer("cat_parvada.csv")}
    out = {}
    for r in leer("bd_con_llaves.csv"):
        pc = pv[r["id_parvada"]]["parvada_codigo"]
        out.setdefault(pc, r["granja_raw"])
    for p in pv.values():
        if p["parvada_codigo"] not in out:
            out[p["parvada_codigo"]] = f"{p['granja']}- {int(p['ciclo'])} / {int(p['anio']) % 100:02d}"
    return out


def datos_sinteticos_bd_pollo():
    """Diccionario con la misma forma que devolvería extractors.extract_bd_pollo,
    construido a partir de cat_caseta_parvada.csv y bd_con_llaves.csv.
      parvada                  : (granja_raw, kz_raw, fecha_encasetado, lote_raw,
                                  sexo, estirpe, peso, aves, origen)
      bsc_semanal              : 16 columnas; r[0]=fecha, r[1]=granja_raw,
                                  r[2]=kz_raw; r[9..15] = campos que usa el loader
                                  (las posiciones de negocio son ilustrativas)
      mortalidad_diaria_caseta : 10 columnas; r[0]=granja_raw, r[1]=kz_raw
    """
    graw = granja_raw_por_parvada()
    parvada, mort = [], []
    for c in leer("cat_caseta_parvada.csv"):
        g = graw[c["parvada_codigo"]]
        parvada.append((g, c["caseta"], _vacio(c["fecha_encasetado"]), _vacio(c["lote_raw"]),
                        _vacio(c["sexo"]), _vacio(c["estirpe"]), _vacio(c["peso_inicial_g"]),
                        _vacio(c["aves_encasetadas"]), _vacio(c["origen_huevo"])))
        mort.append((g, c["caseta"], _vacio(c["fecha_encasetado"]), _vacio(c["lote_raw"]),
                     _vacio(c["sexo"]), _vacio(c["estirpe"]), _vacio(c["peso_inicial_g"]),
                     _vacio(c["aves_encasetadas"]), None, None))
    bsc = []
    for r in leer("bd_con_llaves.csv"):
        bsc.append((r["Fecha"], r["granja_raw"], r["kz_raw"], _vacio(r["Sexo"]),
                    None, None, None, None, None,
                    None, _vacio(r["Cantidad"]), _vacio(r["% Mort día"]), None,
                    _vacio(r["Acumulado"]), _vacio(r["Diario"]), _vacio(r["Venta real"])))
    return {"parvada": parvada, "bsc_semanal": bsc, "mortalidad_diaria_caseta": mort}
