"""
config.py
Configuración central del pipeline: rutas y patrones de nombre de archivo.

GAQ actualiza siempre el MISMO conjunto de reportes, pero el nombre exacto
cambia ligeramente cada semana (ej. 'REPORTE_SEMANA_24_AVES.xlsx' se vuelve
'REPORTE_SEMANA_25_AVES.xlsx', o 'BSC_..._SEM_34.xlsx' pasa a '..._SEM_35.xlsx').

En vez de pedirle a Raúl que renombre archivos, el pipeline busca por PATRÓN
(regex) dentro de data/raw/ y toma automáticamente el archivo más reciente
que haga match. Así, actualizar la información es tan simple como:

    1. Copiar los nuevos .xlsx a data/raw/ (con cualquier nombre que respete
       el patrón — no hace falta borrar los anteriores, aunque se puede).
    2. Correr `python run_etl.py`.
"""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
DB_PATH = BASE_DIR / "gaq.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"
LOG_PATH = BASE_DIR / "etl_run.log"

# Catálogo maestro (CSV generados por tools/build_catalogo.py). Se carga
# antes que bd_pollo; ver catalogo_loader.py y la sección "Catálogo maestro"
# del README.
CATALOGO_DIR = BASE_DIR / "data" / "catalogo"
# Nombre lógico en etl_run_log.source_file para el hash combinado del catálogo.
CATALOGO_SOURCE_NAME = "catalogo_maestro"
# Los 5 CSV que forman el catálogo (bd_con_llaves.csv también vive en esa
# carpeta, pero es material de QA/pruebas y NO se carga a la base).
CATALOGO_ARCHIVOS = [
    "cat_granja.csv",
    "cat_parvada.csv",
    "cat_caseta_parvada.csv",
    "cat_lote.csv",
    "puente_caseta_lote.csv",
]

# Cada entrada: nombre_lógico -> patrón regex (case-insensitive) para ubicar
# el archivo en data/raw/. Si aparecen varios archivos que hacen match,
# se usa el de fecha de modificación más reciente.
FILE_PATTERNS = {
    "bd_pollo":            r"^(BD|DATOS)[_ ]?POLLO.*\.xlsx$",
    "incubacion":          r"^INCUBACI[OÓ]N.*\.xlsx$",
    "reporte_semana":      r"^REPORTE[_ ]?SEMANA.*AVES.*\.xlsx$",
    "mortalidades_repros": r"^MORTALIDADES.*REPROS?.*\.xlsx$",
    "produccion_por_lote": r"^PRODUCCI[OÓ]N.*LOTE.*\.xlsx$",
    "bsc_presentacion":    r"^BSC.*(PRESENTACION|SEM).*\.xlsx$",
}

# Tablas que carga cada fuente (para el reporte de ejecución y para saber
# qué borrar/recargar en un full-refresh de esa fuente).
TABLES_BY_SOURCE = {
    "catalogo": [
        "granja", "parvada_ciclo", "lote_catalogo", "puente_caseta_lote",
    ],
    "bd_pollo": [
        "parvada", "kpi_diario_std", "bsc_semanal", "semaforo_mortalidad",
        "origen_huevo_caseta", "consumo_diario", "mortalidad_diaria_caseta",
        "puente_caseta_lote",
    ],
    "incubacion": [
        "linea_incubadora", "proveedor_huevo", "lote_incubacion",
    ],
    "reporte_semana": [
        # se fusiona con bsc_semanal / semaforo si aplica; reservado para
        # el detalle semanal BSC de granjas cuando el formato lo permite
    ],
    "mortalidades_repros": [
        "granja_reproductora", "lote_reproductoras",
        "repro_mortalidad_diaria",
    ],
    "produccion_por_lote": [
        "repro_produccion_diaria",
    ],
    "bsc_presentacion": [
        "mortalidad_embrionaria_lote", "inventario_semanal_cajas",
        "presupuesto_repro_incub",
    ],
    "metadatos": [
        "etl_cobertura_llaves",
    ],
}
