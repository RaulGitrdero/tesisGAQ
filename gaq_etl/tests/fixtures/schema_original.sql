-- ============================================================================
-- ESQUEMA DE BASE DE DATOS — Grupo Avícola Quiñones (GAQ)
-- Modelo dimensional de 3 módulos: Reproductoras, Incubación, Crianza
-- Compatible con SQLite (usado por el pipeline) y portable a PostgreSQL
-- (ver notas al final para los cambios de tipos necesarios en PostgreSQL)
-- ============================================================================

PRAGMA foreign_keys = ON;

-- ───────────────────────── MÓDULO 1: REPRODUCTORAS ─────────────────────────

CREATE TABLE IF NOT EXISTS granja_reproductora (
    id_granja_repro     INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre              TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS lote_reproductoras (
    id_lote_repro                  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_granja_repro                INTEGER NOT NULL REFERENCES granja_reproductora(id_granja_repro),
    -- Valores observados en los reportes de GAQ: HEMBRA, MACHO, SELECCIÓN
    -- (lote de selección genética). Se deja abierto en vez de un CHECK
    -- rígido porque GAQ podría introducir nuevas categorías sin previo aviso.
    sexo                            TEXT NOT NULL,
    aves_encasetadas_iniciales      INTEGER,
    std_mortalidad_referencia       REAL,
    UNIQUE (id_granja_repro, sexo)
);

CREATE TABLE IF NOT EXISTS repro_mortalidad_diaria (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_lote_repro       INTEGER NOT NULL REFERENCES lote_reproductoras(id_lote_repro),
    fecha               DATE NOT NULL,
    edad_semanas        REAL,
    total_mort          INTEGER,
    pct_mort_real_dia   REAL,
    mort_std_dia        REAL
);
CREATE INDEX IF NOT EXISTS idx_repro_mort_lote_fecha ON repro_mortalidad_diaria(id_lote_repro, fecha);

CREATE TABLE IF NOT EXISTS repro_produccion_diaria (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    -- NULL cuando el nombre de la hoja de origen no calza exactamente con
    -- ningún nombre de granja_reproductora conocido (ver loaders.py) — el
    -- dato de producción no se pierde, solo queda sin vincular por ahora.
    id_lote_repro       INTEGER REFERENCES lote_reproductoras(id_lote_repro),
    fecha               DATE NOT NULL,
    pct_produccion      REAL,
    pct_incubable       REAL,
    huevo_incubable     INTEGER,
    huevo_comercial     INTEGER,
    huevo_desecho       INTEGER,
    gramos_hembra       REAL,
    gramos_macho        REAL,
    mortalidad_hembra   INTEGER,
    mortalidad_macho    INTEGER,
    pct_apareamiento    REAL
);
CREATE INDEX IF NOT EXISTS idx_repro_prod_lote_fecha ON repro_produccion_diaria(id_lote_repro, fecha);

-- ───────────────────────── MÓDULO 2: INCUBACIÓN ─────────────────────────

CREATE TABLE IF NOT EXISTS linea_incubadora (
    id_linea            INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo              TEXT NOT NULL UNIQUE,
    capacidad_huevos    INTEGER
);

CREATE TABLE IF NOT EXISTS proveedor_huevo (
    id_proveedor        INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre              TEXT NOT NULL UNIQUE,
    origen              TEXT
);

CREATE TABLE IF NOT EXISTS lote_incubacion (
    id_lote             INTEGER PRIMARY KEY AUTOINCREMENT,
    id_linea            INTEGER REFERENCES linea_incubadora(id_linea),
    id_proveedor        INTEGER REFERENCES proveedor_huevo(id_proveedor),
    id_lote_repro       INTEGER REFERENCES lote_reproductoras(id_lote_repro),
    fecha_carga         DATE,
    huevos_cargados     INTEGER,
    nacimientos         INTEGER,
    pct_eclosion        REAL,
    merma               REAL
);
CREATE INDEX IF NOT EXISTS idx_lote_incub_fecha ON lote_incubacion(fecha_carga);

CREATE TABLE IF NOT EXISTS mortalidad_embrionaria_lote (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_lote             INTEGER REFERENCES lote_incubacion(id_lote),
    semana              INTEGER,
    infertil_real       REAL,
    infertil_ppto       REAL,
    mort_0_7_real       REAL,
    mort_8_14_real      REAL,
    mort_15_21_real     REAL,
    picado_real         REAL,
    contaminado_real    REAL,
    volteado_real       REAL,
    roto_real           REAL,
    fertilidad_real     REAL,
    fertilidad_ppto     REAL
);

CREATE TABLE IF NOT EXISTS inventario_semanal_cajas (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_lote             INTEGER REFERENCES lote_incubacion(id_lote),
    semana              INTEGER,
    cajas_real          REAL,
    cajas_ppto          REAL,
    desviacion          REAL
);

CREATE TABLE IF NOT EXISTS presupuesto_repro_incub (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    semana                  INTEGER,
    pct_produccion          REAL,
    huevo_total_semanal     INTEGER,
    huevo_total_acumulado   INTEGER,
    pct_utilizacion         REAL,
    pct_nacimiento          REAL,
    pollito_nacido          INTEGER,
    fertilidad              REAL
);

-- ───────────────────────── MÓDULO 3: CRIANZA ─────────────────────────

CREATE TABLE IF NOT EXISTS granja (
    id_granja           INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre              TEXT NOT NULL UNIQUE,
    municipio           TEXT,
    estado              TEXT,
    capacidad_aves      INTEGER
);

CREATE TABLE IF NOT EXISTS parvada (
    id_parvada          INTEGER PRIMARY KEY AUTOINCREMENT,
    id_granja           INTEGER REFERENCES granja(id_granja),
    id_lote             INTEGER REFERENCES lote_incubacion(id_lote),
    caseta              TEXT,
    fecha_inicio        DATE,
    aves_iniciales      INTEGER,
    sexo                TEXT,
    estirpe             TEXT,
    peso_inicial_g      REAL,
    origen_huevo        TEXT
);
CREATE INDEX IF NOT EXISTS idx_parvada_granja ON parvada(id_granja);

CREATE TABLE IF NOT EXISTS kpi_diario_std (
    id_kpi                  INTEGER PRIMARY KEY AUTOINCREMENT,
    dia_vida                INTEGER NOT NULL UNIQUE,
    mortalidad_diaria_pct   REAL,
    mortalidad_acum_pct     REAL,
    peso_real_g             REAL,
    ganancia_diaria_g       REAL,
    ganancia_acum_g         REAL,
    consumo_diario_g        REAL,
    consumo_acum_g          REAL,
    conversion_acum         REAL,
    tipo_alimento           TEXT
);

CREATE TABLE IF NOT EXISTS bsc_semanal (
    id_bsc              INTEGER PRIMARY KEY AUTOINCREMENT,
    id_parvada          INTEGER REFERENCES parvada(id_parvada),
    fecha               DATE,
    edad_dias           INTEGER,
    mort_cantidad       INTEGER,
    mort_pct_dia        REAL,
    mort_pct_std        REAL,
    consumo_acum        REAL,
    consumo_diario      REAL,
    consumo_std         REAL
);
CREATE INDEX IF NOT EXISTS idx_bsc_parvada ON bsc_semanal(id_parvada);

CREATE TABLE IF NOT EXISTS mortalidad_diaria_caseta (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_parvada          INTEGER REFERENCES parvada(id_parvada),
    fecha               DATE,
    edad_dias           INTEGER,
    mortalidad_cantidad INTEGER
);

CREATE TABLE IF NOT EXISTS consumo_diario (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    id_granja           INTEGER REFERENCES granja(id_granja),
    fecha               DATE,
    consumo_acumulado   REAL
);

CREATE TABLE IF NOT EXISTS semaforo_mortalidad (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    granja              TEXT,
    caseta              TEXT,
    edad_dias           INTEGER,
    mort_pct_dia        REAL,
    mort_pct_std        REAL,
    mort_pct_acum       REAL,
    existencia_aves     INTEGER,
    diferencia_std      REAL
);

CREATE TABLE IF NOT EXISTS origen_huevo_caseta (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    granja                  TEXT,
    caseta_id               TEXT,
    fecha_encasetado        DATE,
    lote                    TEXT,
    sexo                    TEXT,
    estirpe                 TEXT,
    peso_inicial_g          REAL,
    aves_encasetadas        INTEGER,
    origen_huevo            TEXT,
    total_recibido_granja   INTEGER,
    pct_por_lote            REAL
);

-- ───────────────────────── METADATOS DEL PIPELINE ─────────────────────────
-- Bitácora de ejecuciones: qué archivo se procesó, cuándo, y con qué resultado.
-- Es la base del mecanismo de "solo reprocesar si cambió" del pipeline.

CREATE TABLE IF NOT EXISTS etl_run_log (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp       TEXT NOT NULL,
    source_file         TEXT NOT NULL,
    file_hash           TEXT NOT NULL,
    status              TEXT NOT NULL,   -- OK / ERROR / SIN_CAMBIOS
    tables_affected     TEXT,
    rows_loaded         INTEGER,
    detail              TEXT
);

-- ============================================================================
-- NOTAS PARA MIGRAR A POSTGRESQL (Semestre 3, cuando se despliegue el tablero):
--   1. INTEGER PRIMARY KEY AUTOINCREMENT  ->  SERIAL PRIMARY KEY (o GENERATED
--      ALWAYS AS IDENTITY)
--   2. TEXT  ->  VARCHAR(n) o TEXT (Postgres no distingue, se puede dejar igual)
--   3. DATE almacenado como TEXT ISO-8601 en SQLite -> usar tipo nativo DATE
--   4. Los CHECK e índices son sintácticamente compatibles sin cambios
-- ============================================================================
