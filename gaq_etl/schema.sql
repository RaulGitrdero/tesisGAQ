-- ============================================================================
-- ESQUEMA DE BASE DE DATOS — Grupo Avícola Quiñones (GAQ)
-- Modelo dimensional de 3 módulos: Reproductoras, Incubación, Crianza,
-- más el catálogo maestro (granja / parvada_ciclo / lote_catalogo / puente).
-- Compatible con SQLite (usado por el pipeline) y portable a PostgreSQL
-- (ver notas al final para los cambios de tipos necesarios en PostgreSQL)
--
-- Contenido: 23 tablas + 2 vistas
--   Reproductoras (4): granja_reproductora, lote_reproductoras,
--                      repro_mortalidad_diaria, repro_produccion_diaria
--   Incubación    (6): linea_incubadora, proveedor_huevo, lote_incubacion,
--                      mortalidad_embrionaria_lote, inventario_semanal_cajas,
--                      presupuesto_repro_incub
--   Crianza      (11): granja, parvada_ciclo, parvada, lote_catalogo,
--                      puente_caseta_lote, kpi_diario_std, bsc_semanal,
--                      mortalidad_diaria_caseta, consumo_diario,
--                      semaforo_mortalidad, origen_huevo_caseta
--   Metadatos     (2): etl_run_log, etl_cobertura_llaves
--   Vistas        (2): v_trazabilidad, v_cobertura_llaves
--
-- Terminología (importante):
--   * tabla `parvada`       = una fila por caseta-sexo de la hoja Encasetado
--                             = `cat_caseta_parvada` del catálogo
--                             (ej. TEHUANTEPEC-C1-26-K1).
--   * tabla `parvada_ciclo` = granja + ciclo + año = `cat_parvada` del
--                             catálogo (ej. TEHUANTEPEC-C1-26).
--
-- Bases de datos creadas con una versión anterior de este archivo: las
-- columnas nuevas de `granja` y `parvada` las agrega loaders.create_schema
-- (migración idempotente con ALTER TABLE ADD COLUMN) ANTES de ejecutar este
-- script, porque CREATE TABLE IF NOT EXISTS no modifica tablas existentes.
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

-- Granja física (31 en el catálogo actual). Con catálogo, id_granja se toma
-- de cat_granja.csv (UPSERT, nunca DELETE masivo). Sin catálogo, el loader
-- crea filas con el nombre ya separado del ciclo ("Tehuantepec", no
-- "Tehuantepec- 1 / 26").
CREATE TABLE IF NOT EXISTS granja (
    id_granja               INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre                  TEXT NOT NULL UNIQUE,
    municipio               TEXT,
    estado                  TEXT,
    capacidad_aves          INTEGER,
    -- columnas del catálogo maestro (cat_granja.csv)
    granja_clave            TEXT,       -- única (ver índice ux_granja_clave)
    orden                   INTEGER,    -- orden en la hoja "Orden granjas"
    num_casetas_catalogo    INTEGER,
    cap_frio                REAL,       -- capacidad de aves por temporada
    cap_templado            REAL,
    cap_calor               REAL,
    en_orden_granjas        INTEGER,    -- booleano 0/1 (BOOLEAN en PostgreSQL)
    en_operacion_2026       INTEGER     -- booleano 0/1
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_granja_clave ON granja(granja_clave);

-- Parvada a nivel granja + ciclo + año (= cat_parvada del catálogo).
-- id_parvada_ciclo es explícito: se toma del catálogo (no autoincremental).
CREATE TABLE IF NOT EXISTS parvada_ciclo (
    id_parvada_ciclo            INTEGER PRIMARY KEY,
    parvada_codigo              TEXT NOT NULL UNIQUE,   -- ej. TEHUANTEPEC-C1-26
    id_granja                   INTEGER REFERENCES granja(id_granja),
    ciclo                       INTEGER,
    anio                        INTEGER,
    fecha_primer_encasetado     DATE,
    fecha_ultimo_encasetado     DATE,
    num_casetas                 INTEGER,
    aves_encasetadas            INTEGER,
    aves_plan                   INTEGER,
    aves_recibidas              INTEGER,
    diferencia                  INTEGER,
    fecha_primer_registro       DATE,
    fecha_ultimo_registro       DATE,
    registros_bd                INTEGER,
    estatus                     TEXT                    -- Activa / Finalizada
);
CREATE INDEX IF NOT EXISTS idx_parvada_ciclo_granja ON parvada_ciclo(id_granja);

-- Parvada a nivel caseta-sexo (= cat_caseta_parvada del catálogo). Se
-- conserva el nombre histórico `parvada` para no romper el resto del modelo.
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
    origen_huevo        TEXT,
    -- columnas del catálogo maestro
    caseta_codigo       TEXT,       -- única si no es NULL (ux_parvada_caseta_codigo)
    id_parvada_ciclo    INTEGER REFERENCES parvada_ciclo(id_parvada_ciclo),
    lote_raw            TEXT,       -- texto crudo de lotes de Encasetado (ej. "38B/39/40")
    estatus             TEXT,       -- Activa / Finalizada (hoja Mort Dia)
    mort_acum_pct       REAL,       -- % de mortalidad acumulada (hoja Mort Dia)
    existencia          INTEGER     -- existencia de aves (hoja Mort Dia)
);
CREATE INDEX IF NOT EXISTS idx_parvada_granja ON parvada(id_granja);
-- En SQLite y PostgreSQL un índice UNIQUE admite varios NULL, así que las
-- casetas sin llave (caseta_codigo NULL) no chocan entre sí.
CREATE UNIQUE INDEX IF NOT EXISTS ux_parvada_caseta_codigo ON parvada(caseta_codigo);
CREATE INDEX IF NOT EXISTS idx_parvada_ciclo ON parvada(id_parvada_ciclo);

-- Catálogo de lotes de reproductoras GAQ y de proveedores externos de huevo
-- (= cat_lote del catálogo). OJO: es distinto de `lote_incubacion` (carga de
-- incubadora); la relación lote_catalogo -> lote_incubacion queda pendiente.
CREATE TABLE IF NOT EXISTS lote_catalogo (
    id_lote_cat         INTEGER PRIMARY KEY,    -- explícito, tomado del catálogo
    lote_codigo         TEXT NOT NULL UNIQUE,   -- ej. 38B, 325, NERIA
    columna_recepcion   TEXT,
    huevos_recibidos    INTEGER,
    primera_recepcion   DATE,
    ultima_recepcion    DATE,
    tipo                TEXT,
    huevos_cargados     INTEGER,
    primera_carga       DATE,
    ultima_carga        DATE,
    casetas             INTEGER,
    aves_exactas        REAL,
    origen_huevo        TEXT,
    estado_validacion   TEXT
);

-- Relación N:M caseta (parvada) <-> lote del catálogo.
CREATE TABLE IF NOT EXISTS puente_caseta_lote (
    id_puente           INTEGER PRIMARY KEY,    -- explícito, tomado del catálogo
    id_parvada          INTEGER NOT NULL REFERENCES parvada(id_parvada),
    id_lote_cat         INTEGER NOT NULL REFERENCES lote_catalogo(id_lote_cat),
    aves_lote           REAL,       -- NULL cuando la fuente no trae ponderación
    origen_huevo        TEXT,
    fuente              TEXT,       -- "% Caseta" o "Encasetado.Lote (parseado)"
    ponderacion         TEXT,       -- exacta / dividida en partes iguales / sin ponderar
    lote_conocido       INTEGER     -- booleano 0/1: el lote aparece en recepción de huevo
);
CREATE INDEX IF NOT EXISTS idx_puente_parvada ON puente_caseta_lote(id_parvada);
CREATE INDEX IF NOT EXISTS idx_puente_lote ON puente_caseta_lote(id_lote_cat);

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

-- Cobertura de llaves del catálogo, una fila por indicador y corrida
-- (la calcula loaders.cobertura_llaves al final de cada corrida).
CREATE TABLE IF NOT EXISTS etl_cobertura_llaves (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    run_timestamp       TEXT NOT NULL,
    indicador           TEXT NOT NULL,
    valor               REAL,
    total               REAL,
    pct                 REAL,
    detalle             TEXT
);

-- ───────────────────────── VISTAS ─────────────────────────
-- Se recrean en cada corrida (DROP + CREATE) para que una base vieja tome
-- siempre la definición vigente.

-- Trazabilidad: caseta -> parvada_ciclo -> granja -> lote(s) vía el puente.
-- Una fila por (caseta, lote); las casetas sin lote aparecen con lote NULL.
DROP VIEW IF EXISTS v_trazabilidad;
CREATE VIEW v_trazabilidad AS
SELECT
    p.id_parvada,
    p.caseta_codigo,
    p.caseta,
    p.sexo,
    p.fecha_inicio,
    p.aves_iniciales,
    p.estatus,
    pc.id_parvada_ciclo,
    pc.parvada_codigo,
    pc.ciclo,
    pc.anio,
    g.id_granja,
    g.nombre            AS granja,
    g.granja_clave,
    pu.id_puente,
    lc.id_lote_cat,
    lc.lote_codigo,
    lc.tipo             AS lote_tipo,
    lc.estado_validacion,
    pu.aves_lote,
    pu.origen_huevo     AS origen_huevo_lote,
    pu.fuente,
    pu.ponderacion
FROM parvada p
LEFT JOIN parvada_ciclo pc      ON pc.id_parvada_ciclo = p.id_parvada_ciclo
LEFT JOIN granja g              ON g.id_granja = p.id_granja
LEFT JOIN puente_caseta_lote pu ON pu.id_parvada = p.id_parvada
LEFT JOIN lote_catalogo lc      ON lc.id_lote_cat = pu.id_lote_cat;

-- Cobertura de llaves en vivo (sin depender de la bitácora).
DROP VIEW IF EXISTS v_cobertura_llaves;
CREATE VIEW v_cobertura_llaves AS
SELECT 'bsc_semanal.id_parvada' AS indicador,
       COUNT(id_parvada) AS con_llave, COUNT(*) AS total
FROM bsc_semanal
UNION ALL
SELECT 'mortalidad_diaria_caseta.id_parvada', COUNT(id_parvada), COUNT(*)
FROM mortalidad_diaria_caseta
UNION ALL
SELECT 'parvada.id_parvada_ciclo', COUNT(id_parvada_ciclo), COUNT(*)
FROM parvada
UNION ALL
SELECT 'parvada con lote en puente',
       COUNT(DISTINCT pu.id_parvada), (SELECT COUNT(*) FROM parvada)
FROM puente_caseta_lote pu;

-- ============================================================================
-- NOTAS PARA MIGRAR A POSTGRESQL (Semestre 3, cuando se despliegue el tablero):
--   1. INTEGER PRIMARY KEY AUTOINCREMENT  ->  SERIAL PRIMARY KEY (o GENERATED
--      ALWAYS AS IDENTITY)
--   2. TEXT  ->  VARCHAR(n) o TEXT (Postgres no distingue, se puede dejar igual)
--   3. DATE almacenado como TEXT ISO-8601 en SQLite -> usar tipo nativo DATE
--   4. Los CHECK e índices son sintácticamente compatibles sin cambios
--   5. Columnas booleanas guardadas como INTEGER 0/1 (en_orden_granjas,
--      en_operacion_2026, lote_conocido) -> BOOLEAN
--   6. Las PK explícitas del catálogo (id_parvada_ciclo, id_lote_cat,
--      id_puente) se quedan como INTEGER PRIMARY KEY sin secuencia
--   7. PRAGMA foreign_keys no existe en PostgreSQL (las FK siempre se validan)
-- ============================================================================
