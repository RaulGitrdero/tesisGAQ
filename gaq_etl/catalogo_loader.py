"""
catalogo_loader.py
Lectura y carga del catálogo maestro de GAQ (CSV generados por
tools/build_catalogo.py) a la base SQLite.

Flujo:
    build_catalogo.py (Excel BD_POLLO + CSV de incubación)
        -> data/catalogo/*.csv
        -> leer_catalogo()   (en memoria, módulo csv, sin pandas)
        -> cargar_catalogo() (granja, parvada_ciclo, lote_catalogo, puente)

Orden de carga (con PRAGMA foreign_keys=ON y FK diferidas dentro de una sola
transacción, para que la integridad se valide al hacer COMMIT):
    1. granja        : normalización de filas previas + UPSERT por id_granja
                       del catálogo (nunca DELETE masivo).
    2. puente_caseta_lote se vacía (se reconstruye al final).
    3. parvada_ciclo : full refresh con id explícito del catálogo.
    4. parvada       : se re-enlazan las casetas ya cargadas (por
                       caseta_codigo) al nuevo parvada_ciclo / granja.
    5. lote_catalogo : full refresh con id explícito del catálogo.
    6. puente_caseta_lote: se reconstruye contra las casetas de `parvada`
                       que existan (si bd_pollo aún no se cargó, queda vacío
                       y se llena cuando corre load_bd_pollo).

Normalización de granjas previas (gaq.db creado antes del catálogo, cuando
load_bd_pollo hacía get_or_create con el texto crudo "Tehuantepec- 1 / 26"):
    - Cada fila de `granja` que no sea ya la fila correcta del catálogo
      (mismo id y misma granja_clave) se intenta asociar a una granja del
      catálogo por granja_clave, o por el nombre separado del ciclo.
    - Si se asocia: todas las referencias (parvada.id_granja,
      consumo_diario.id_granja y cualquier otra FK hacia granja) se
      reasignan al id del catálogo y la fila vieja se elimina.
    - Si no se asocia y nadie la referencia: se elimina.
    - Si no se asocia pero está referenciada: se conserva; si su id choca
      con un id del catálogo, se mueve a un id libre (mayor que todos) y se
      reasignan sus referencias.
    La alternativa simple es borrar gaq.db y correr de nuevo el pipeline.
"""

import csv
import hashlib
import re
from pathlib import Path

import llaves


# ─────────────────────────── definición de columnas ───────────────────────────
# Por cada CSV: lista de (columna_csv, tipo). Tipos:
#   "id"   entero obligatorio       "num"  número (int si es entero, si no float)
#   "text" texto                    "bool" "True"/"False" -> 1/0
#   "date" fecha ISO como texto 'YYYY-MM-DD'
# Los encabezados se validan: si falta una columna se lanza un error claro.

COLUMNAS = {
    "cat_granja.csv": [
        ("id_granja", "id"), ("nombre", "text"), ("granja_clave", "text"),
        ("orden", "num"), ("num_casetas_catalogo", "num"), ("cap_frio", "num"),
        ("cap_templado", "num"), ("cap_calor", "num"),
        ("en_orden_granjas", "bool"), ("en_operacion_2026", "bool"),
    ],
    "cat_parvada.csv": [
        ("id_parvada", "id"), ("parvada_codigo", "text"), ("id_granja", "num"),
        ("granja", "text"), ("ciclo", "num"), ("anio", "num"),
        ("fecha_primer_encasetado", "date"), ("fecha_ultimo_encasetado", "date"),
        ("num_casetas", "num"), ("aves_encasetadas", "num"), ("aves_plan", "num"),
        ("aves_recibidas", "num"), ("diferencia", "num"),
        ("fecha_primer_registro", "date"), ("fecha_ultimo_registro", "date"),
        ("registros_bd", "num"), ("estatus", "text"),
    ],
    "cat_caseta_parvada.csv": [
        ("id_caseta_parvada", "id"), ("caseta_codigo", "text"), ("id_parvada", "num"),
        ("parvada_codigo", "text"), ("caseta", "text"), ("sexo", "text"),
        ("estirpe", "text"), ("fecha_encasetado", "date"), ("peso_inicial_g", "num"),
        ("aves_encasetadas", "num"), ("origen_huevo", "text"), ("lote_raw", "text"),
        ("estatus", "text"), ("mort_acum_pct", "num"), ("existencia", "num"),
        ("fecha_primer_registro", "date"), ("fecha_ultimo_registro", "date"),
        ("registros_bd", "num"),
    ],
    "cat_lote.csv": [
        ("id_lote", "id"), ("lote_codigo", "text"), ("columna_recepcion", "text"),
        ("huevos_recibidos", "num"), ("primera_recepcion", "date"),
        ("ultima_recepcion", "date"), ("tipo", "text"), ("huevos_cargados", "num"),
        ("primera_carga", "date"), ("ultima_carga", "date"), ("casetas", "num"),
        ("aves_exactas", "num"), ("origen_huevo", "text"), ("estado_validacion", "text"),
    ],
    "puente_caseta_lote.csv": [
        ("id_puente", "id"), ("id_caseta_parvada", "num"), ("caseta_codigo", "text"),
        ("id_lote", "num"), ("lote_codigo", "text"), ("aves_lote", "num"),
        ("origen_huevo", "text"), ("fuente", "text"), ("ponderacion", "text"),
        ("lote_conocido", "bool"),
    ],
}

ESTADO_SOLO_CRIANZA = "solo crianza: validar con GAQ"

_FECHA_ISO = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:[ T]00:00:00(?:\.0+)?)?$")


class ErrorCatalogo(Exception):
    """Error de formato en los CSV del catálogo."""


def _convertir(valor, tipo, archivo, columna):
    if valor is None:
        return None
    v = valor.strip()
    if v == "" or v.lower() == "nan":
        return None
    if tipo == "text":
        return v
    if tipo == "date":
        m = _FECHA_ISO.match(v)
        return m.group(1) if m else v
    if tipo == "bool":
        if v.lower() in ("true", "1"):
            return 1
        if v.lower() in ("false", "0"):
            return 0
        raise ErrorCatalogo(f"{archivo}: valor booleano inválido en '{columna}': {v!r}")
    try:
        f = float(v)
    except ValueError:
        raise ErrorCatalogo(f"{archivo}: valor numérico inválido en '{columna}': {v!r}")
    n = int(f) if f.is_integer() else f
    if tipo == "id" and not isinstance(n, int):
        raise ErrorCatalogo(f"{archivo}: id no entero en '{columna}': {v!r}")
    return n


def leer_csv(path, columnas):
    """Lee un CSV del catálogo y devuelve una lista de dicts ya tipados."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        lector = csv.DictReader(f)
        encabezados = set(lector.fieldnames or [])
        faltan = [c for c, _ in columnas if c not in encabezados]
        if faltan:
            raise ErrorCatalogo(f"{Path(path).name}: faltan columnas {faltan}")
        filas = []
        for fila in lector:
            filas.append({c: _convertir(fila.get(c), t, Path(path).name, c) for c, t in columnas})
    return filas


def hash_catalogo(directorio, archivos):
    """MD5 combinado de los CSV del catálogo (nombre + contenido, en orden)."""
    h = hashlib.md5()
    for nombre in sorted(archivos):
        h.update(nombre.encode("utf-8"))
        with open(Path(directorio) / nombre, "rb") as f:
            for bloque in iter(lambda: f.read(8192), b""):
                h.update(bloque)
    return h.hexdigest()


class Catalogo:
    """Catálogo maestro en memoria."""

    def __init__(self, directorio, file_hash, granjas, parvadas, casetas, lotes, puente):
        self.directorio = Path(directorio)
        self.file_hash = file_hash
        self.granjas = granjas      # lista de dicts (cat_granja)
        self.parvadas = parvadas    # lista de dicts (cat_parvada)
        self.casetas = casetas      # dict caseta_codigo -> dict (cat_caseta_parvada)
        self.lotes = lotes          # lista de dicts (cat_lote)
        self.puente = puente        # lista de dicts (puente_caseta_lote)
        # id_parvada (catálogo) -> id_granja
        self.granja_de_parvada = {p["id_parvada"]: p["id_granja"] for p in parvadas}


def archivos_faltantes(directorio, archivos):
    d = Path(directorio)
    return [a for a in archivos if not (d / a).is_file()]


def leer_catalogo(directorio, archivos=None):
    """Lee los 5 CSV del catálogo. Devuelve un Catalogo, o None si falta
    alguno de los archivos (el pipeline sigue sin catálogo)."""
    archivos = archivos or list(COLUMNAS.keys())
    if archivos_faltantes(directorio, archivos):
        return None
    d = Path(directorio)
    datos = {a: leer_csv(d / a, COLUMNAS[a]) for a in archivos}
    casetas = {}
    for c in datos["cat_caseta_parvada.csv"]:
        if c["caseta_codigo"] in casetas:
            raise ErrorCatalogo(f"cat_caseta_parvada.csv: caseta_codigo duplicado {c['caseta_codigo']}")
        casetas[c["caseta_codigo"]] = c
    return Catalogo(
        d, hash_catalogo(d, archivos),
        datos["cat_granja.csv"], datos["cat_parvada.csv"], casetas,
        datos["cat_lote.csv"], datos["puente_caseta_lote.csv"],
    )


# ─────────────────────────── utilidades de BD ───────────────────────────

def _iniciar_transaccion_diferida(conn):
    """Abre una transacción con FK diferidas (se validan en el COMMIT)."""
    if conn.in_transaction:
        conn.commit()
    conn.execute("BEGIN")
    conn.execute("PRAGMA defer_foreign_keys = ON")


def referencias_a(conn, tabla_padre):
    """Lista de (tabla, columna) que tienen FK hacia `tabla_padre`."""
    refs = []
    tablas = [r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    for t in tablas:
        for fk in conn.execute(f"PRAGMA foreign_key_list({t})"):
            # (id, seq, table, from, to, on_update, on_delete, match)
            if fk[2] == tabla_padre:
                refs.append((t, fk[3]))
    return refs


def _reasignar(conn, refs, mapa):
    """Aplica mapa {id_viejo: id_nuevo} a todas las columnas de `refs` en una
    sola sentencia por columna (así no hay encadenamientos A->B->C)."""
    if not mapa:
        return
    conn.execute("DROP TABLE IF EXISTS temp._mapa_ids")
    conn.execute("CREATE TEMP TABLE _mapa_ids (viejo INTEGER PRIMARY KEY, nuevo INTEGER)")
    conn.executemany("INSERT INTO temp._mapa_ids VALUES (?,?)", list(mapa.items()))
    for t, col in refs:
        conn.execute(
            f"UPDATE {t} SET {col} = (SELECT nuevo FROM temp._mapa_ids WHERE viejo = {t}.{col}) "
            f"WHERE {col} IN (SELECT viejo FROM temp._mapa_ids)"
        )
    conn.execute("DROP TABLE temp._mapa_ids")


def _clave_de_fila_granja(nombre, clave_guardada):
    if clave_guardada:
        return clave_guardada
    return llaves.granja_clave_flexible(nombre)


def normalizar_granjas_previas(conn, cat, logger=None):
    """Limpia filas de `granja` creadas antes del catálogo (ver docstring del
    módulo). Debe llamarse dentro de una transacción con FK diferidas.
    Devuelve un dict con los conteos de lo que hizo."""
    cat_por_id = {g["id_granja"]: g for g in cat.granjas}
    cat_por_clave = {g["granja_clave"]: g["id_granja"] for g in cat.granjas}
    refs = referencias_a(conn, "granja")

    existentes = conn.execute("SELECT id_granja, nombre, granja_clave FROM granja").fetchall()
    usados = set()
    for t, col in refs:
        usados.update(r[0] for r in conn.execute(f"SELECT DISTINCT {col} FROM {t} WHERE {col} IS NOT NULL"))

    mapa = {}           # id viejo -> id destino (catálogo o reubicado)
    a_borrar = []       # ids a eliminar de granja
    a_reubicar = []     # filas (id_viejo, nombre) que se conservan con id nuevo
    stats = {"reasignadas": 0, "eliminadas_sin_ref": 0, "reubicadas": 0, "conservadas_sin_match": 0}
    for gid, nombre, gclave in existentes:
        cg = cat_por_id.get(gid)
        if cg is not None and gclave == cg["granja_clave"]:
            continue    # ya es la fila del catálogo; el UPSERT la actualiza
        destino = cat_por_clave.get(_clave_de_fila_granja(nombre, gclave))
        if destino is None and gclave:
            destino = cat_por_clave.get(llaves.granja_clave_flexible(nombre))
        if destino is not None:
            if destino != gid:
                mapa[gid] = destino
            a_borrar.append(gid)
            stats["reasignadas"] += 1
        elif gid not in usados:
            a_borrar.append(gid)
            stats["eliminadas_sin_ref"] += 1
        elif gid in cat_por_id:
            a_reubicar.append((gid, nombre))
            a_borrar.append(gid)
            stats["reubicadas"] += 1
        else:
            stats["conservadas_sin_match"] += 1

    if a_reubicar:
        siguiente = max([g["id_granja"] for g in cat.granjas] + [e[0] for e in existentes]) + 1
        for gid, _ in a_reubicar:
            mapa[gid] = siguiente
            siguiente += 1

    reubicadas_datos = []
    for gid, _ in a_reubicar:
        reubicadas_datos.append(conn.execute(
            "SELECT nombre, municipio, estado, capacidad_aves FROM granja WHERE id_granja=?",
            (gid,)).fetchone())

    _reasignar(conn, refs, mapa)
    if a_borrar:
        conn.executemany("DELETE FROM granja WHERE id_granja=?", [(i,) for i in a_borrar])
    for (gid, _), datos in zip(a_reubicar, reubicadas_datos):
        conn.execute(
            "INSERT INTO granja (id_granja, nombre, municipio, estado, capacidad_aves) VALUES (?,?,?,?,?)",
            (mapa[gid],) + tuple(datos))

    if logger and any(stats.values()):
        logger.info(
            f"  granja: normalización de filas previas -> reasignadas al catálogo: "
            f"{stats['reasignadas']}, eliminadas (sin referencias): {stats['eliminadas_sin_ref']}, "
            f"reubicadas a id nuevo: {stats['reubicadas']}, conservadas sin match: "
            f"{stats['conservadas_sin_match']}")
    return stats


def _upsert_granjas(conn, cat):
    cols = ["id_granja", "nombre", "granja_clave", "orden", "num_casetas_catalogo",
            "cap_frio", "cap_templado", "cap_calor", "en_orden_granjas", "en_operacion_2026"]
    set_cols = ", ".join(f"{c} = excluded.{c}" for c in cols[1:])
    conn.executemany(
        f"INSERT INTO granja ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)}) "
        f"ON CONFLICT(id_granja) DO UPDATE SET {set_cols}",
        [tuple(g[c] for c in cols) for g in cat.granjas],
    )
    return len(cat.granjas)


def _cargar_parvada_ciclo(conn, cat):
    conn.execute("UPDATE parvada SET id_parvada_ciclo = NULL WHERE id_parvada_ciclo IS NOT NULL")
    conn.execute("DELETE FROM parvada_ciclo")
    cols_db = ["id_parvada_ciclo", "parvada_codigo", "id_granja", "ciclo", "anio",
               "fecha_primer_encasetado", "fecha_ultimo_encasetado", "num_casetas",
               "aves_encasetadas", "aves_plan", "aves_recibidas", "diferencia",
               "fecha_primer_registro", "fecha_ultimo_registro", "registros_bd", "estatus"]
    cols_csv = ["id_parvada"] + cols_db[1:]
    conn.executemany(
        f"INSERT INTO parvada_ciclo ({','.join(cols_db)}) VALUES ({','.join('?' for _ in cols_db)})",
        [tuple(p[c] for c in cols_csv) for p in cat.parvadas],
    )
    return len(cat.parvadas)


def _cargar_lote_catalogo(conn, cat):
    conn.execute("DELETE FROM lote_catalogo")
    cols_db = ["id_lote_cat", "lote_codigo", "columna_recepcion", "huevos_recibidos",
               "primera_recepcion", "ultima_recepcion", "tipo", "huevos_cargados",
               "primera_carga", "ultima_carga", "casetas", "aves_exactas",
               "origen_huevo", "estado_validacion"]
    cols_csv = ["id_lote"] + cols_db[1:]
    conn.executemany(
        f"INSERT INTO lote_catalogo ({','.join(cols_db)}) VALUES ({','.join('?' for _ in cols_db)})",
        [tuple(l[c] for c in cols_csv) for l in cat.lotes],
    )
    return len(cat.lotes)


def completar_caseta_codigo_previo(conn):
    """En una base vieja, `parvada` no tenía caseta_codigo. Se reconstruye a
    partir del nombre crudo de la granja (get_or_create guardaba
    "Tehuantepec- 1 / 26") y la caseta. Debe llamarse ANTES de normalizar
    las granjas (después ya no queda el texto crudo). Si un código saldría
    repetido, se deja NULL. Devuelve cuántas filas se completaron."""
    filas = conn.execute(
        "SELECT p.id_parvada, g.nombre, p.caseta FROM parvada p "
        "LEFT JOIN granja g ON g.id_granja = p.id_granja WHERE p.caseta_codigo IS NULL"
    ).fetchall()
    if not filas:
        return 0
    ocupados = {r[0] for r in conn.execute(
        "SELECT caseta_codigo FROM parvada WHERE caseta_codigo IS NOT NULL")}
    cambios = []
    for pid, nombre, caseta in filas:
        cc = llaves.caseta_codigo(nombre, caseta) if nombre else None
        if cc and cc not in ocupados:
            ocupados.add(cc)
            cambios.append((cc, pid))
    conn.executemany("UPDATE parvada SET caseta_codigo=? WHERE id_parvada=?", cambios)
    return len(cambios)


def reenlazar_parvada(conn, cat):
    """Actualiza id_parvada_ciclo, id_granja y atributos del catálogo en las
    casetas de `parvada` que ya tienen caseta_codigo. Devuelve cuántas casetas
    quedaron enlazadas."""
    filas = conn.execute(
        "SELECT id_parvada, caseta_codigo FROM parvada WHERE caseta_codigo IS NOT NULL").fetchall()
    cambios = []
    for pid, cc in filas:
        c = cat.casetas.get(cc)
        if c is None:
            continue
        cambios.append((c["id_parvada"], cat.granja_de_parvada.get(c["id_parvada"]),
                        c["estatus"], c["mort_acum_pct"], c["existencia"], pid))
    conn.executemany(
        "UPDATE parvada SET id_parvada_ciclo=?, id_granja=?, estatus=?, mort_acum_pct=?, "
        "existencia=? WHERE id_parvada=?", cambios)
    return len(cambios)


def cargar_puente(conn, cat, logger=None):
    """Full refresh de puente_caseta_lote desde el CSV, resolviendo id_parvada
    por caseta_codigo (tabla parvada) e id_lote_cat por lote_codigo
    (tabla lote_catalogo). No hace COMMIT. Devuelve (cargadas, omitidas)."""
    conn.execute("DELETE FROM puente_caseta_lote")
    parvada_por_cc = dict(conn.execute(
        "SELECT caseta_codigo, id_parvada FROM parvada WHERE caseta_codigo IS NOT NULL"))
    lote_por_cod = dict(conn.execute("SELECT lote_codigo, id_lote_cat FROM lote_catalogo"))
    filas, sin_caseta, sin_lote = [], 0, 0
    for b in cat.puente:
        pid = parvada_por_cc.get(b["caseta_codigo"])
        lid = lote_por_cod.get(b["lote_codigo"])
        if pid is None:
            sin_caseta += 1
            continue
        if lid is None:
            sin_lote += 1
            continue
        filas.append((b["id_puente"], pid, lid, b["aves_lote"], b["origen_huevo"],
                      b["fuente"], b["ponderacion"], b["lote_conocido"]))
    conn.executemany(
        "INSERT INTO puente_caseta_lote (id_puente, id_parvada, id_lote_cat, aves_lote, "
        "origen_huevo, fuente, ponderacion, lote_conocido) VALUES (?,?,?,?,?,?,?,?)", filas)
    if logger:
        extra = ""
        if sin_caseta or sin_lote:
            extra = (f" (omitidas: {sin_caseta} sin caseta en `parvada`"
                     f"{' — se llenarán al cargar bd_pollo' if sin_caseta == len(cat.puente) else ''}, "
                     f"{sin_lote} sin lote en lote_catalogo)")
        logger.info(f"  puente_caseta_lote: {len(filas)} filas{extra}")
    return len(filas), sin_caseta + sin_lote


def cargar_catalogo(conn, cat, logger):
    """Carga completa del catálogo en una transacción. Devuelve filas cargadas."""
    _iniciar_transaccion_diferida(conn)
    try:
        completadas = completar_caseta_codigo_previo(conn)
        if completadas:
            logger.info(f"  parvada: caseta_codigo reconstruido en {completadas} casetas previas")
        normalizar_granjas_previas(conn, cat, logger)
        n_g = _upsert_granjas(conn, cat)
        logger.info(f"  granja: {n_g} filas (UPSERT por id del catálogo)")
        conn.execute("DELETE FROM puente_caseta_lote")
        n_pc = _cargar_parvada_ciclo(conn, cat)
        logger.info(f"  parvada_ciclo: {n_pc} filas")
        n_re = reenlazar_parvada(conn, cat)
        if n_re:
            logger.info(f"  parvada: {n_re} casetas re-enlazadas al catálogo")
        n_l = _cargar_lote_catalogo(conn, cat)
        logger.info(f"  lote_catalogo: {n_l} filas")
        n_p, _ = cargar_puente(conn, cat, logger)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    violaciones = conn.execute("PRAGMA foreign_key_check").fetchall()
    if violaciones:
        logger.warning(f"  ATENCIÓN: {len(violaciones)} violaciones de FK tras cargar el catálogo")
    return n_g + n_pc + n_l + n_p
