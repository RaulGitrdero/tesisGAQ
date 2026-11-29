"""
loaders.py
Crea el esquema y carga los datos extraídos a SQLite.

Estrategia de carga: "full refresh" por tabla — cada corrida borra e inserta
de nuevo las tablas que dependen de un archivo fuente. Es la estrategia más
simple y segura para reportes que GAQ sobrescribe por completo cada semana
(no hay updates parciales que preservar).

Resolución de llaves foráneas:
  * Crianza (granja, parvada_ciclo, parvada, bsc_semanal,
    mortalidad_diaria_caseta): se resuelve con las llaves del catálogo
    maestro (llaves.py + catalogo_loader.py). `granja` ya NO se llena con el
    texto crudo de Encasetado ("Tehuantepec- 1 / 26"); cada caseta se
    identifica por `caseta_codigo` (ej. TEHUANTEPEC-C1-26-K1) y de ahí se
    obtienen id_granja e id_parvada_ciclo. Si falta el catálogo, las llaves
    se calculan igual y las granjas se crean con el nombre ya separado del
    ciclo.
  * Las demás dimensiones (granja_reproductora, linea_incubadora,
    proveedor_huevo, lote_reproductoras) se resuelven por nombre con
    get_or_create(), así que nunca se duplican aunque el nombre aparezca en
    varios archivos.

LIMITACIÓN CONOCIDA (documentada también en el README): el cruce
lote_incubacion <-> parvada y lote_incubacion <-> mortalidad_embrionaria_lote
/ inventario_semanal_cajas sigue pendiente (parvada.id_lote queda NULL). La
trazabilidad caseta -> lote de reproductoras/proveedor ya existe vía
`puente_caseta_lote` -> `lote_catalogo`, que es un catálogo distinto de
`lote_incubacion`.
"""

import sqlite3
from datetime import datetime
from pathlib import Path

import catalogo_loader
import llaves


# Columnas agregadas al esquema después de la versión original. Una base
# gaq.db vieja ya tiene estas tablas, y CREATE TABLE IF NOT EXISTS no las
# altera, así que create_schema las agrega con ALTER TABLE ADD COLUMN.
COLUMNAS_MIGRACION = {
    "granja": [
        ("granja_clave", "TEXT"),
        ("orden", "INTEGER"),
        ("num_casetas_catalogo", "INTEGER"),
        ("cap_frio", "REAL"),
        ("cap_templado", "REAL"),
        ("cap_calor", "REAL"),
        ("en_orden_granjas", "INTEGER"),
        ("en_operacion_2026", "INTEGER"),
    ],
    "parvada": [
        ("caseta_codigo", "TEXT"),
        ("id_parvada_ciclo", "INTEGER REFERENCES parvada_ciclo(id_parvada_ciclo)"),
        ("lote_raw", "TEXT"),
        ("estatus", "TEXT"),
        ("mort_acum_pct", "REAL"),
        ("existencia", "INTEGER"),
    ],
}


def migrar_columnas(conn):
    """Migración idempotente: agrega las columnas de COLUMNAS_MIGRACION que
    falten en tablas ya existentes. Devuelve la lista de 'tabla.columna'
    agregadas (vacía si no había nada que hacer o la base es nueva)."""
    agregadas = []
    for tabla, columnas in COLUMNAS_MIGRACION.items():
        existe = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tabla,)).fetchone()
        if not existe:
            continue    # base nueva: la crea schema.sql con todas las columnas
        actuales = {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})")}
        for col, tipo in columnas:
            if col not in actuales:
                conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {tipo}")
                agregadas.append(f"{tabla}.{col}")
    conn.commit()
    return agregadas


def create_schema(conn, schema_path: Path):
    """Migra columnas de una base vieja (si aplica) y ejecuta schema.sql.
    La migración va primero porque schema.sql crea índices UNIQUE sobre
    columnas nuevas (granja.granja_clave, parvada.caseta_codigo)."""
    conn.execute("PRAGMA foreign_keys = ON")
    agregadas = migrar_columnas(conn)
    with open(schema_path, encoding="utf-8") as f:
        conn.executescript(f.read())
    conn.execute("PRAGMA foreign_keys = ON")
    conn.commit()
    return agregadas


def get_or_create(conn, table, id_col, name_col, name_value, extra=None):
    """Busca name_value en table.name_col; si no existe, lo inserta.
    Devuelve el id. `extra` es un dict opcional de columnas adicionales
    a llenar SOLO al insertar (no se actualizan en corridas futuras)."""
    if not name_value:
        return None
    cur = conn.execute(f"SELECT {id_col} FROM {table} WHERE {name_col} = ?", (name_value,))
    row = cur.fetchone()
    if row:
        return row[0]
    cols = [name_col] + list(extra.keys()) if extra else [name_col]
    vals = [name_value] + list(extra.values()) if extra else [name_value]
    placeholders = ",".join("?" for _ in cols)
    cur = conn.execute(f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})", vals)
    conn.commit()
    return cur.lastrowid


def full_refresh(conn, table, columns, rows):
    """Borra todo el contenido de `table` y lo vuelve a cargar con `rows`
    (lista de tuplas alineadas con `columns`)."""
    conn.execute(f"DELETE FROM {table}")
    if rows:
        placeholders = ",".join("?" for _ in columns)
        conn.executemany(
            f"INSERT INTO {table} ({','.join(columns)}) VALUES ({placeholders})",
            rows,
        )
    conn.commit()
    return len(rows)


# ─────────────────────────── loaders por fuente ───────────────────────────

def _id_granja_por_texto(conn, texto, granja_por_clave, crear):
    """Resuelve id_granja a partir de un nombre de granja (con o sin ciclo)
    usando granja.granja_clave en memoria. Si no existe y `crear`, la crea
    con el nombre ya separado del ciclo (nunca con el texto crudo)."""
    gk = llaves.granja_clave_flexible(texto) if texto is not None else None
    if gk is None:
        return None
    if gk in granja_por_clave:
        return granja_por_clave[gk]
    if not crear:
        return None
    nombre = llaves.parse_granja_ciclo(texto)[0] or llaves.clean(texto)
    gid = get_or_create(conn, "granja", "id_granja", "nombre", nombre, {"granja_clave": gk})
    granja_por_clave[gk] = gid
    return gid


def load_bd_pollo(conn, data, logger, catalogo=None):
    """Carga las tablas de crianza. `catalogo` es el catalogo_loader.Catalogo
    en memoria (o None si no hay CSV de catálogo)."""
    total = 0
    granja_por_clave = dict(conn.execute(
        "SELECT granja_clave, id_granja FROM granja WHERE granja_clave IS NOT NULL"))
    ids_granja = {r[0] for r in conn.execute("SELECT id_granja FROM granja")}
    pc_por_codigo = {r[0]: (r[1], r[2]) for r in conn.execute(
        "SELECT parvada_codigo, id_parvada_ciclo, id_granja FROM parvada_ciclo")}
    ids_pc = {v[0] for v in pc_por_codigo.values()}

    if "parvada" in data:
        # Antes de recargar `parvada` se liberan las tablas que la referencian
        # (si no, el DELETE violaría las FK); se vuelven a enlazar abajo.
        conn.execute("DELETE FROM puente_caseta_lote")
        conn.execute("UPDATE bsc_semanal SET id_parvada = NULL WHERE id_parvada IS NOT NULL")
        conn.execute("UPDATE mortalidad_diaria_caseta SET id_parvada = NULL WHERE id_parvada IS NOT NULL")
        conn.commit()

        rows, vistos = [], set()
        con_match = sin_match = sin_llave = duplicadas = 0
        for (granja, caseta, fecha, lote, sexo, estirpe, peso, aves, origen) in data["parvada"]:
            cc = llaves.caseta_codigo(granja, caseta)
            if cc is None:
                sin_llave += 1
            elif cc in vistos:
                duplicadas += 1
                cc = None       # el índice UNIQUE no admite repetidos; la fila se conserva
            else:
                vistos.add(cc)

            id_granja = id_pc = estatus = mort_pct = existencia = None
            c = catalogo.casetas.get(cc) if (catalogo is not None and cc) else None
            if c is not None and c["id_parvada"] in ids_pc:
                con_match += 1
                id_pc = c["id_parvada"]
                id_granja = catalogo.granja_de_parvada.get(id_pc)
                estatus, mort_pct, existencia = c["estatus"], c["mort_acum_pct"], c["existencia"]
            else:
                sin_match += 1
                pc = pc_por_codigo.get(llaves.parvada_codigo(granja)) if catalogo is None else None
                if pc is not None:
                    id_pc, id_granja = pc
                else:
                    id_granja = _id_granja_por_texto(conn, granja, granja_por_clave,
                                                     crear=catalogo is None)
                    if id_granja is not None:
                        ids_granja.add(id_granja)
            if id_granja is not None and id_granja not in ids_granja:
                id_granja = None
            rows.append((id_granja, None, caseta, fecha, aves, sexo, estirpe, peso, origen,
                         cc, id_pc, lote, estatus, mort_pct, existencia))

        total += full_refresh(
            conn, "parvada",
            ["id_granja", "id_lote", "caseta", "fecha_inicio", "aves_iniciales",
             "sexo", "estirpe", "peso_inicial_g", "origen_huevo",
             "caseta_codigo", "id_parvada_ciclo", "lote_raw", "estatus",
             "mort_acum_pct", "existencia"],
            rows,
        )
        logger.info(f"  parvada: {len(rows)} filas | con match de catálogo: {con_match} | "
                    f"sin match: {sin_match} (sin llave: {sin_llave}, caseta_codigo repetido: {duplicadas})")
        if catalogo is None:
            logger.warning("  parvada: sin catálogo maestro — id_parvada_ciclo solo se resuelve "
                           "si parvada_ciclo ya estaba cargada en gaq.db")
        if duplicadas:
            logger.warning(f"  parvada: {duplicadas} casetas con caseta_codigo repetido quedaron "
                           f"con caseta_codigo NULL (revisar Encasetado)")

        if catalogo is not None:
            n_p, _ = catalogo_loader.cargar_puente(conn, catalogo, logger)
            conn.commit()
            total += n_p

    # Diccionario caseta_codigo -> id_parvada para resolver las tablas de hechos.
    parvada_por_cc = dict(conn.execute(
        "SELECT caseta_codigo, id_parvada FROM parvada WHERE caseta_codigo IS NOT NULL"))

    if "kpi_diario_std" in data:
        cols = ["dia_vida", "mortalidad_diaria_pct", "mortalidad_acum_pct", "peso_real_g",
                "ganancia_diaria_g", "ganancia_acum_g", "consumo_diario_g", "consumo_acum_g",
                "conversion_acum", "tipo_alimento"]
        total += full_refresh(conn, "kpi_diario_std", cols, data["kpi_diario_std"])
        logger.info(f"  kpi_diario_std: {len(data['kpi_diario_std'])} filas")

    if "bsc_semanal" in data:
        # La extracción trae 16 columnas crudas (fecha, granja, caseta, ...).
        # bsc_semanal en el esquema solo requiere el subconjunto de negocio;
        # id_parvada se resuelve por caseta_codigo(granja=r[1], caseta=r[2]).
        cols = ["id_parvada", "fecha", "edad_dias", "mort_cantidad", "mort_pct_dia",
                "mort_pct_std", "consumo_acum", "consumo_diario", "consumo_std"]
        rows = [
            (parvada_por_cc.get(llaves.caseta_codigo(r[1], r[2])),
             r[0], r[9], r[10], r[11], r[12], r[13], r[14], r[15])
            for r in data["bsc_semanal"]
        ]
        sin = sum(1 for r in rows if r[0] is None)
        total += full_refresh(conn, "bsc_semanal", cols, rows)
        logger.info(f"  bsc_semanal: {len(rows)} filas | sin id_parvada: {sin}")

    if "semaforo_mortalidad" in data:
        cols = ["granja", "caseta", "edad_dias", "mort_pct_dia", "mort_pct_std",
                "mort_pct_acum", "existencia_aves", "diferencia_std"]
        total += full_refresh(conn, "semaforo_mortalidad", cols, data["semaforo_mortalidad"])
        logger.info(f"  semaforo_mortalidad: {len(data['semaforo_mortalidad'])} filas")

    if "origen_huevo_caseta" in data:
        cols = ["granja", "caseta_id", "fecha_encasetado", "lote", "sexo", "estirpe",
                "peso_inicial_g", "aves_encasetadas", "origen_huevo",
                "total_recibido_granja", "pct_por_lote"]
        total += full_refresh(conn, "origen_huevo_caseta", cols, data["origen_huevo_caseta"])
        logger.info(f"  origen_huevo_caseta: {len(data['origen_huevo_caseta'])} filas")

    if "consumo_diario" in data:
        # La granja viene del pivote CONSUMOS: se resuelve por granja_clave
        # contra la tabla granja; solo si no existe se crea (get_or_create).
        rows = []
        for (granja, fecha, valor) in data["consumo_diario"]:
            id_granja = _id_granja_por_texto(conn, granja, granja_por_clave, crear=True)
            rows.append((id_granja, fecha, valor))
        total += full_refresh(conn, "consumo_diario", ["id_granja", "fecha", "consumo_acumulado"], rows)
        logger.info(f"  consumo_diario: {len(rows)} filas")

    if "mortalidad_diaria_caseta" in data:
        # Columnas crudas: granja, caseta, fecha_encasetado, lote, sexo, estirpe,
        # peso, aves_encasetadas, edad_dias, mortalidad_cantidad (10 columnas).
        # Se recorta a lo que exige el esquema: id_parvada, fecha, edad_dias, mortalidad.
        # id_parvada se resuelve por caseta_codigo(granja=r[0], caseta=r[1]).
        # OJO (pendiente de validar con el Excel real): build_catalogo.py lee la
        # hoja "Mort Dia" como un corte por caseta (Granja, Kz, % Mort,
        # Existencia, Estatus), no como una serie diaria; el mapeo r[2]/r[8]/r[9]
        # de abajo podría estar desalineado. No se cambia aquí.
        simplified = [
            (parvada_por_cc.get(llaves.caseta_codigo(r[0], r[1])), r[2], r[8], r[9])
            for r in data["mortalidad_diaria_caseta"]
        ]
        sin = sum(1 for r in simplified if r[0] is None)
        total += full_refresh(
            conn, "mortalidad_diaria_caseta",
            ["id_parvada", "fecha", "edad_dias", "mortalidad_cantidad"],
            simplified,
        )
        logger.info(f"  mortalidad_diaria_caseta: {len(simplified)} filas | sin id_parvada: {sin}")

    return total


# ─────────────────────────── cobertura de llaves ───────────────────────────

META_COBERTURA_LOTE_PCT = 95.0


def _pct(valor, total):
    return round(100.0 * valor / total, 2) if total else None


def cobertura_llaves(conn, logger=None, guardar=True):
    """Calcula los indicadores de cobertura de las llaves del catálogo.
    Devuelve una lista de dicts {indicador, valor, total, pct, detalle}; si
    `guardar`, los inserta en etl_cobertura_llaves; si hay `logger`, los
    registra en el log."""
    q = lambda sql: conn.execute(sql).fetchone()[0] or 0
    n_bsc = q("SELECT COUNT(*) FROM bsc_semanal")
    n_bsc_ok = q("SELECT COUNT(id_parvada) FROM bsc_semanal")
    n_mort = q("SELECT COUNT(*) FROM mortalidad_diaria_caseta")
    n_mort_ok = q("SELECT COUNT(id_parvada) FROM mortalidad_diaria_caseta")
    n_cas = q("SELECT COUNT(*) FROM parvada")
    n_cas_ok = q("SELECT COUNT(*) FROM parvada WHERE id_parvada_ciclo IS NOT NULL")
    n_cas_lote = q("SELECT COUNT(DISTINCT pu.id_parvada) FROM puente_caseta_lote pu")
    n_cas_lote_origen = q(
        "SELECT COUNT(DISTINCT pu.id_parvada) FROM puente_caseta_lote pu "
        "WHERE pu.origen_huevo IS NOT NULL AND TRIM(pu.origen_huevo) <> ''")
    n_cas_lote_conocido = q(
        "SELECT COUNT(DISTINCT pu.id_parvada) FROM puente_caseta_lote pu WHERE pu.lote_conocido = 1")
    n_lotes = q("SELECT COUNT(*) FROM lote_catalogo")
    n_solo_crianza = conn.execute(
        "SELECT COUNT(*) FROM lote_catalogo WHERE estado_validacion = ?",
        (catalogo_loader.ESTADO_SOLO_CRIANZA,)).fetchone()[0]

    def meta(v, t):
        p = _pct(v, t)
        if p is None:
            return "sin datos"
        return f"meta >= {META_COBERTURA_LOTE_PCT:.0f} %: {'cumple' if p >= META_COBERTURA_LOTE_PCT else 'no cumple'}"

    ind = [
        ("bsc_semanal con id_parvada", n_bsc_ok, n_bsc, ""),
        ("mortalidad_diaria_caseta con id_parvada", n_mort_ok, n_mort, ""),
        ("casetas (parvada) con match de catálogo", n_cas_ok, n_cas, ""),
        ("casetas (parvada) sin match de catálogo", n_cas - n_cas_ok, n_cas, ""),
        ("casetas con al menos un lote en el puente", n_cas_lote, n_cas, meta(n_cas_lote, n_cas)),
        ("casetas enlazadas a lote y origen de huevo", n_cas_lote_origen, n_cas,
         meta(n_cas_lote_origen, n_cas)),
        ("casetas con al menos un lote conocido en recepción", n_cas_lote_conocido, n_cas, ""),
        (f"lotes del catálogo '{catalogo_loader.ESTADO_SOLO_CRIANZA}'", n_solo_crianza, n_lotes, ""),
    ]
    res = [dict(indicador=i, valor=v, total=t, pct=_pct(v, t), detalle=d) for i, v, t, d in ind]

    if guardar:
        ts = datetime.now().isoformat(timespec="seconds")
        conn.executemany(
            "INSERT INTO etl_cobertura_llaves (run_timestamp, indicador, valor, total, pct, detalle) "
            "VALUES (?,?,?,?,?,?)",
            [(ts, r["indicador"], r["valor"], r["total"], r["pct"], r["detalle"]) for r in res])
        conn.commit()
    if logger:
        logger.info("Cobertura de llaves del catálogo:")
        for linea in formatear_cobertura(res):
            logger.info(f"  {linea}")
    return res


def formatear_cobertura(res):
    """Líneas de texto legibles para el log / la consola."""
    lineas = []
    for r in res:
        pct = f"{r['pct']:.2f} %" if r["pct"] is not None else "N/A"
        det = f" — {r['detalle']}" if r["detalle"] else ""
        lineas.append(f"{r['indicador']:52s} {r['valor']:>7} / {r['total']:<7} ({pct}){det}")
    return lineas


def load_incubacion(conn, data, logger):
    total = 0
    for nombre, _ in data.get("linea_incubadora", []):
        get_or_create(conn, "linea_incubadora", "id_linea", "codigo", nombre)
    total += len(data.get("linea_incubadora", []))

    for nombre, origen in data.get("proveedor_huevo", []):
        get_or_create(conn, "proveedor_huevo", "id_proveedor", "nombre", nombre, {"origen": origen})
    total += len(data.get("proveedor_huevo", []))

    logger.info(f"  linea_incubadora / proveedor_huevo: {total} catálogos verificados")
    return total


def load_mortalidades_repros(conn, data, logger):
    total = 0
    granja_ids = {}
    for nombre in data.get("_granjas", []):
        granja_ids[nombre] = get_or_create(conn, "granja_reproductora", "id_granja_repro", "nombre", nombre)

    lote_ids = {}
    for (granja, sexo), (aves, std) in data.get("_lotes", {}).items():
        id_gr = granja_ids.get(granja)
        if id_gr is None:
            continue
        cur = conn.execute(
            "SELECT id_lote_repro FROM lote_reproductoras WHERE id_granja_repro=? AND sexo=?",
            (id_gr, sexo),
        )
        row = cur.fetchone()
        if row:
            lote_ids[(granja, sexo)] = row[0]
        else:
            cur = conn.execute(
                "INSERT INTO lote_reproductoras (id_granja_repro, sexo, aves_encasetadas_iniciales, "
                "std_mortalidad_referencia) VALUES (?,?,?,?)",
                (id_gr, sexo, aves, std),
            )
            conn.commit()
            lote_ids[(granja, sexo)] = cur.lastrowid
    total += len(lote_ids)

    mort_rows = []
    for (granja, sexo, fecha, edad, total_mort, pct, std) in data.get("_mort_diaria", []):
        id_lote_repro = lote_ids.get((granja, sexo))
        mort_rows.append((id_lote_repro, fecha, edad, total_mort, pct, std))
    total += full_refresh(
        conn, "repro_mortalidad_diaria",
        ["id_lote_repro", "fecha", "edad_semanas", "total_mort", "pct_mort_real_dia", "mort_std_dia"],
        mort_rows,
    )
    logger.info(f"  granjas reproductoras: {len(granja_ids)} | lotes: {len(lote_ids)} | "
                f"mortalidad diaria: {len(mort_rows)} filas")
    return total


def load_produccion_por_lote(conn, data, logger):
    rows_out = []
    for (granja_sheet, fecha, ex_h, ex_m, pprod, pinc, hinc, hcom, hdes, gh, gm, mh, mm, apar) in data.get("_produccion_diaria", []):
        # Se asocia a la granja normalizando el nombre de hoja (ej. "QUEROBABI 2 LOTE 30" -> "QUEROBABI 2")
        base_name = granja_sheet.split(" LOTE")[0].replace(" (2)", "").strip()
        cur = conn.execute(
            "SELECT id_lote_repro FROM lote_reproductoras lr "
            "JOIN granja_reproductora g ON g.id_granja_repro = lr.id_granja_repro "
            "WHERE g.nombre = ? AND lr.sexo = 'HEMBRA'",
            (base_name,),
        )
        row = cur.fetchone()
        id_lote_repro = row[0] if row else None
        rows_out.append((id_lote_repro, fecha, pprod, pinc, hinc, hcom, hdes, gh, gm, mh, mm, apar))

    total = full_refresh(
        conn, "repro_produccion_diaria",
        ["id_lote_repro", "fecha", "pct_produccion", "pct_incubable", "huevo_incubable",
         "huevo_comercial", "huevo_desecho", "gramos_hembra", "gramos_macho",
         "mortalidad_hembra", "mortalidad_macho", "pct_apareamiento"],
        rows_out,
    )
    logger.info(f"  repro_produccion_diaria: {total} filas")
    return total


def load_bsc_presentacion(conn, data, logger):
    total = 0
    if data.get("mortalidad_embrionaria_lote"):
        cols = ["id_lote", "semana", "infertil_real", "infertil_ppto", "mort_0_7_real",
                "mort_8_14_real", "mort_15_21_real", "picado_real", "contaminado_real",
                "volteado_real", "roto_real", "fertilidad_real", "fertilidad_ppto"]
        total += full_refresh(conn, "mortalidad_embrionaria_lote", cols, data["mortalidad_embrionaria_lote"])
        logger.info(f"  mortalidad_embrionaria_lote: {len(data['mortalidad_embrionaria_lote'])} filas")

    if data.get("inventario_semanal_cajas"):
        cols = ["id_lote", "semana", "cajas_real", "cajas_ppto", "desviacion"]
        total += full_refresh(conn, "inventario_semanal_cajas", cols, data["inventario_semanal_cajas"])
        logger.info(f"  inventario_semanal_cajas: {len(data['inventario_semanal_cajas'])} filas")

    if data.get("presupuesto_repro_incub"):
        cols = ["semana", "pct_produccion", "huevo_total_semanal", "huevo_total_acumulado",
                "pct_utilizacion", "pct_nacimiento", "pollito_nacido", "fertilidad"]
        total += full_refresh(conn, "presupuesto_repro_incub", cols, data["presupuesto_repro_incub"])
        logger.info(f"  presupuesto_repro_incub: {len(data['presupuesto_repro_incub'])} filas")

    return total
