"""
pipeline.py
Orquesta el ciclo completo: cargar el catálogo maestro -> descubrir archivos
-> ver si cambiaron -> extraer -> cargar -> exportar CSV -> registrar en la
bitácora (etl_run_log) -> reporte de cobertura de llaves.

Es el módulo que llama run_etl.py.
"""

import csv
import sqlite3
from datetime import datetime

import catalogo_loader
import config
import extractors
import loaders
from utils import find_latest_matching_file, file_md5, setup_logger

# Fuentes que se resuelven contra el catálogo: si el catálogo se recargó, se
# reprocesan aunque su archivo no haya cambiado (las FK se calculan al cargar).
FUENTES_DEPENDIENTES_DEL_CATALOGO = {"bd_pollo"}


EXTRACTOR_MAP = {
    "bd_pollo": extractors.extract_bd_pollo,
    "incubacion": extractors.extract_incubacion,
    "mortalidades_repros": extractors.extract_mortalidades_repros,
    "produccion_por_lote": extractors.extract_produccion_por_lote,
    "bsc_presentacion": extractors.extract_bsc_presentacion,
    # "reporte_semana" se procesa como fuente complementaria; sin loader
    # dedicado por ahora (ver README, sección "Alcance actual").
}

LOADER_MAP = {
    "bd_pollo": loaders.load_bd_pollo,
    "incubacion": loaders.load_incubacion,
    "mortalidades_repros": loaders.load_mortalidades_repros,
    "produccion_por_lote": loaders.load_produccion_por_lote,
    "bsc_presentacion": loaders.load_bsc_presentacion,
}


def already_processed(conn, source_file_name, file_hash):
    cur = conn.execute(
        "SELECT 1 FROM etl_run_log WHERE source_file=? AND file_hash=? AND status='OK' "
        "ORDER BY id DESC LIMIT 1",
        (source_file_name, file_hash),
    )
    return cur.fetchone() is not None


def debe_procesar(source_name, force, ya_procesado, catalogo_recargado):
    """Decide si una fuente se procesa en esta corrida.
    - --force: siempre.
    - archivo nuevo o con hash distinto: sí.
    - archivo sin cambios: solo si depende del catálogo y el catálogo se
      recargó en esta corrida."""
    if force or not ya_procesado:
        return True
    return catalogo_recargado and source_name in FUENTES_DEPENDIENTES_DEL_CATALOGO


def procesar_catalogo(conn, logger, force=False, directorio=None):
    """Lee y, si cambió (o --force), carga el catálogo maestro.
    Devuelve (catalogo_en_memoria_o_None, recargado: bool, fila_resumen)."""
    directorio = directorio or config.CATALOGO_DIR
    nombre = config.CATALOGO_SOURCE_NAME
    faltan = catalogo_loader.archivos_faltantes(directorio, config.CATALOGO_ARCHIVOS)
    if faltan:
        logger.warning(
            f"[catalogo] ADVERTENCIA: no se encontró el catálogo maestro completo en {directorio} "
            f"(faltan: {', '.join(faltan)}). Se continúa SIN catálogo: las llaves se calculan, "
            f"pero no se cargan granja/parvada_ciclo/lote_catalogo/puente desde el catálogo.")
        return None, False, ("catalogo", "N/A", "sin archivo", 0)
    try:
        cat = catalogo_loader.leer_catalogo(directorio, config.CATALOGO_ARCHIVOS)
    except Exception as e:
        logger.exception(f"[catalogo] ERROR leyendo los CSV del catálogo: {e}")
        return None, False, ("catalogo", nombre, f"ERROR: {e}", 0)

    if not force and already_processed(conn, nombre, cat.file_hash):
        logger.info(f"[catalogo] {nombre} — sin cambios desde la última corrida, se omite la carga")
        return cat, False, ("catalogo", nombre, "sin cambios", 0)

    try:
        logger.info(f"[catalogo] cargando catálogo maestro desde {directorio} ...")
        n = catalogo_loader.cargar_catalogo(conn, cat, logger)
        tables = ",".join(config.TABLES_BY_SOURCE["catalogo"])
        log_run(conn, nombre, cat.file_hash, "OK", tables, n)
        return cat, True, ("catalogo", nombre, "OK", n)
    except Exception as e:
        logger.exception(f"[catalogo] ERROR cargando el catálogo: {e}")
        log_run(conn, nombre, cat.file_hash, "ERROR", "", 0, str(e))
        # Sin catálogo consistente en la base, bd_pollo se carga sin él.
        return None, False, ("catalogo", nombre, f"ERROR: {e}", 0)


def log_run(conn, source_file, file_hash, status, tables_affected, rows_loaded, detail=""):
    conn.execute(
        "INSERT INTO etl_run_log (run_timestamp, source_file, file_hash, status, "
        "tables_affected, rows_loaded, detail) VALUES (?,?,?,?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), source_file, file_hash, status,
         tables_affected, rows_loaded, detail),
    )
    conn.commit()


def export_csv(conn, table_names, out_dir):
    for t in table_names:
        try:
            cur = conn.execute(f"SELECT * FROM {t}")
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
        except sqlite3.OperationalError:
            continue
        with open(out_dir / f"{t}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)


def run(force=False, export_csv_flag=True):
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    config.PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    logger = setup_logger(config.LOG_PATH)

    conn = sqlite3.connect(config.DB_PATH)
    loaders.create_schema(conn, config.SCHEMA_PATH)

    logger.info("=" * 70)
    logger.info(f"GAQ ETL — corrida iniciada {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info("=" * 70)

    summary = []

    # 1) Catálogo maestro: siempre antes de bd_pollo.
    catalogo, catalogo_recargado, fila = procesar_catalogo(conn, logger, force=force)
    summary.append(fila)

    for source_name, pattern in config.FILE_PATTERNS.items():
        path = find_latest_matching_file(config.RAW_DIR, pattern)
        if path is None:
            logger.info(f"[{source_name}] sin archivo en data/raw/ (patrón: {pattern}) — se omite")
            summary.append((source_name, "N/A", "sin archivo", 0))
            continue

        file_hash = file_md5(path)

        ya_procesado = already_processed(conn, path.name, file_hash)
        if not debe_procesar(source_name, force, ya_procesado, catalogo_recargado):
            logger.info(f"[{source_name}] {path.name} — sin cambios desde la última corrida, se omite")
            summary.append((source_name, path.name, "sin cambios", 0))
            continue
        if ya_procesado and not force:
            logger.info(f"[{source_name}] {path.name} — sin cambios, pero el catálogo cambió: "
                        f"se reprocesa para recalcular las llaves")

        extractor = EXTRACTOR_MAP.get(source_name)
        loader = LOADER_MAP.get(source_name)
        if extractor is None or loader is None:
            logger.info(f"[{source_name}] {path.name} — no hay extractor/loader definido aún, se omite")
            summary.append((source_name, path.name, "sin implementar", 0))
            continue

        try:
            logger.info(f"[{source_name}] procesando {path.name} ...")
            data = extractor(str(path))
            if source_name == "bd_pollo":
                rows_loaded = loader(conn, data, logger, catalogo=catalogo)
            else:
                rows_loaded = loader(conn, data, logger)
            tables = ",".join(config.TABLES_BY_SOURCE.get(source_name, []))
            log_run(conn, path.name, file_hash, "OK", tables, rows_loaded)
            summary.append((source_name, path.name, "OK", rows_loaded))
        except Exception as e:
            logger.exception(f"[{source_name}] ERROR procesando {path.name}: {e}")
            log_run(conn, path.name, file_hash, "ERROR", "", 0, str(e))
            summary.append((source_name, path.name, f"ERROR: {e}", 0))

    # 2) Cobertura de llaves (se guarda en etl_cobertura_llaves).
    cobertura = loaders.cobertura_llaves(conn, logger=None, guardar=True)

    if export_csv_flag:
        all_tables = list(dict.fromkeys(t for ts in config.TABLES_BY_SOURCE.values() for t in ts))
        export_csv(conn, all_tables, config.PROCESSED_DIR)
        logger.info(f"CSV exportados a {config.PROCESSED_DIR}")

    conn.close()
    logger.info("=" * 70)
    logger.info("Resumen de la corrida:")
    for source_name, fname, status, n in summary:
        logger.info(f"  {source_name:22s} {fname:45s} {status:15s} {n} filas")
    logger.info("-" * 70)
    logger.info("Cobertura de llaves del catálogo:")
    for linea in loaders.formatear_cobertura(cobertura):
        logger.info(f"  {linea}")
    logger.info("=" * 70)
    return summary, cobertura
