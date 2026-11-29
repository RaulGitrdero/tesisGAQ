# Pipeline ETL — Grupo Avícola Quiñones (GAQ)

Pipeline en Python que automatiza la extracción, limpieza e integración de
los reportes Excel que GAQ actualiza periódicamente, hacia un modelo
dimensional único (SQLite) con exportación a CSV.

Corresponde a la fase **Data Preparation** de CRISP-DM en el protocolo de
tesis, y es la base técnica sobre la que se construirán el EDA (Semestre 2)
y el tablero de control (Semestre 3).

## Por qué existe

GAQ actualiza siempre el **mismo tipo** de reporte (KPIs de crianza,
mortalidad de reproductoras, presupuesto de incubación...), pero:

- el nombre del archivo cambia cada semana (`..._SEM_34.xlsx` → `..._SEM_35.xlsx`)
- la estructura interna de cada hoja se mantiene estable
- hoy el único proceso es abrir cada Excel a mano

Este pipeline resuelve exactamente eso: se corre un comando, y automáticamente
encuentra la versión más reciente de cada reporte, detecta si cambió desde
la última vez, y si cambió, lo integra al modelo de datos.

## Instalación

```bash
cd gaq_etl
pip install -r requirements.txt
```

## Uso

1. Copia los archivos `.xlsx` de GAQ (los que sean, con el nombre que traigan)
   a `data/raw/`. No hace falta renombrarlos ni borrar los anteriores.

2. Corre el pipeline:

   ```bash
   python run_etl.py
   ```

   En Windows, si `python` no responde, usa el lanzador: `py run_etl.py`.

3. Revisa el resultado:
   - `gaq.db` — base de datos SQLite con las 23 tablas y 2 vistas del modelo
     (21 de negocio + 2 de metadatos; ver encabezado de `schema.sql`)
   - `data/processed/*.csv` — un CSV por tabla, listo para Excel/Power BI/pandas
   - `etl_run.log` — bitácora legible de la corrida
   - tabla `etl_run_log` dentro de `gaq.db` — histórico completo de corridas

### Actualizar la información cada semana

Exactamente el mismo paso 1 y 2 de arriba. El pipeline detecta solo qué
archivo cambió (por hash de contenido) y solo reprocesa eso — si un archivo
no cambió desde la corrida anterior, lo omite y te lo dice en el log.

```bash
python run_etl.py --force     # si por algún motivo quieres forzar el reproceso de todo
python run_etl.py --no-csv    # si solo te interesa la base de datos, sin exportar CSV
```

## Cómo está organizado

```
gaq_etl/
├── config.py            # patrones de nombre de archivo, rutas
├── utils.py             # búsqueda de archivos, hash, limpieza de valores
├── extractors.py        # un extractor por tipo de reporte (la parte que
│                        #   hay que tocar si GAQ cambia el formato de un reporte)
├── llaves.py            # llaves del catálogo (granja_clave, parvada_codigo, caseta_codigo)
├── catalogo_loader.py   # lectura y carga del catálogo maestro (CSV)
├── loaders.py           # crea/migra el esquema, resuelve llaves y carga cada tabla;
│                        #   reporte de cobertura de llaves
├── pipeline.py          # orquesta todo el ciclo catálogo -> extract -> load -> log
├── run_etl.py           # el comando que se ejecuta
├── schema.sql           # DDL: 23 tablas + 2 vistas
├── tools/
│   └── build_catalogo.py  # genera los CSV del catálogo desde el Excel (usa pandas)
├── tests/               # pruebas unittest (sin Excel ni pandas)
└── data/
    ├── raw/             # aquí van los .xlsx de GAQ
    ├── catalogo/        # CSV del catálogo maestro
    └── processed/       # aquí salen los .csv ya limpios
```

Ver también `filemap.md` (una línea por archivo: qué contiene y cuándo tocarlo).

## Catálogo maestro

**Qué es.** Un conjunto de 5 CSV que normaliza las entidades de crianza que
en los reportes de GAQ vienen como texto libre, y les asigna llaves estables:

| CSV | Tabla en `gaq.db` | Grano | Ejemplo de llave |
|---|---|---|---|
| `cat_granja.csv` (31) | `granja` | granja física | `TEHUANTEPEC` |
| `cat_parvada.csv` (81) | `parvada_ciclo` | granja + ciclo + año | `TEHUANTEPEC-C1-26` |
| `cat_caseta_parvada.csv` (465) | `parvada` | caseta-sexo de Encasetado | `TEHUANTEPEC-C1-26-K1` |
| `cat_lote.csv` (61) | `lote_catalogo` | lote de reproductoras / proveedor | `38B`, `325`, `NERIA` |
| `puente_caseta_lote.csv` (1,027) | `puente_caseta_lote` | caseta ↔ lote (N:M) | — |

`bd_con_llaves.csv` (24,606 registros de la hoja BD con sus llaves) también
vive en `data/catalogo/`, pero es material de QA: lo usan las pruebas y NO se
carga a la base.

**Equivalencia de nombres (importante).** Por compatibilidad con el resto del
modelo no se renombró ninguna tabla:

- la tabla `parvada` (una fila por caseta-sexo) = **caseta-parvada** del
  catálogo (`cat_caseta_parvada`);
- la tabla nueva `parvada_ciclo` = **parvada** del catálogo (`cat_parvada`).

**Llaves.** Las calcula `llaves.py` (port sin pandas de `build_catalogo.py`)
a partir del texto crudo: granja `"Tehuantepec- 1 / 26"` y caseta `"Kz 1"`
→ `parvada_codigo = TEHUANTEPEC-C1-26`, `caseta_codigo = TEHUANTEPEC-C1-26-K1`.
Las pruebas verifican 100 % de coincidencia contra `bd_con_llaves.csv`.
El alias `LOS_MOCHIS → MOCHIS` se aplica en `granja_clave` (identidad de la
granja), pero no en `parvada_codigo`/`caseta_codigo`, igual que en
`build_catalogo.py`.

**Flujo.**

```
Excel BD_POLLO + CSV de incubación
   └─ tools/build_catalogo.py ─▶ data/catalogo/*.csv ─▶ run_etl.py
                                                          ├─ 1. catálogo (granja, parvada_ciclo, lote_catalogo)
                                                          └─ 2. bd_pollo (parvada, puente, bsc_semanal, ...)
```

1. El catálogo se carga **antes** que `bd_pollo`. Su cambio se detecta con un
   MD5 combinado de los 5 CSV (en `etl_run_log` aparece como
   `catalogo_maestro`); si no cambió, se omite la carga, pero se sigue leyendo
   en memoria para resolver llaves.
2. `granja` se actualiza por UPSERT con el `id_granja` del catálogo (nunca se
   borra completa, porque otras tablas la referencian). `parvada_ciclo` y
   `lote_catalogo` se recargan completas con los ids del catálogo.
3. Si el catálogo cambió (o con `--force`), `bd_pollo` se reprocesa aunque su
   Excel no haya cambiado, porque las llaves foráneas se resuelven al cargar.
4. En `bd_pollo`, cada caseta de Encasetado se busca por `caseta_codigo` en el
   catálogo para fijar `id_granja`, `id_parvada_ciclo`, estatus, etc.;
   `bsc_semanal.id_parvada` y `mortalidad_diaria_caseta.id_parvada` se
   resuelven por `caseta_codigo`; `puente_caseta_lote` se carga tras
   `parvada`. Una caseta que no está en el catálogo se carga igual (sin
   `id_parvada_ciclo`) y se cuenta como "sin match".
5. Si no existen los CSV del catálogo, el pipeline lo advierte y sigue: las
   llaves se calculan igual y las granjas se crean con el nombre ya separado
   del ciclo.

**Bases `gaq.db` anteriores al catálogo.** `loaders.create_schema` agrega las
columnas nuevas con `ALTER TABLE ADD COLUMN` (idempotente). Al cargar el
catálogo, las granjas creadas antes con nombres crudos (`"Tehuantepec- 1 / 26"`)
se reasignan a la granja del catálogo (se actualizan sus referencias y se
elimina la fila vieja); las que no se pueden asociar se eliminan si nadie las
referencia, o se conservan (con un id libre si su id choca con el catálogo).
La opción más simple, si no hay nada que conservar: borrar `gaq.db` y correr
`py run_etl.py --force`.

**Tablas y vistas nuevas.** `parvada_ciclo`, `lote_catalogo`,
`puente_caseta_lote`, `etl_cobertura_llaves`; columnas nuevas en `granja`
(`granja_clave`, `orden`, capacidades, ...) y en `parvada` (`caseta_codigo`,
`id_parvada_ciclo`, `lote_raw`, `estatus`, `mort_acum_pct`, `existencia`);
vistas `v_trazabilidad` (caseta → parvada_ciclo → granja → lote) y
`v_cobertura_llaves`.

**Cobertura.** Al final de cada corrida se calcula y se imprime la cobertura
de llaves, y se guarda en `etl_cobertura_llaves`: % de `bsc_semanal` con
`id_parvada`, casetas con y sin match de catálogo, % de casetas enlazadas a
al menos un lote y a su origen de huevo (meta de la tesis ≥ 95 %) y número de
lotes en estado "solo crianza: validar con GAQ". Con los datos de prueba
(construidos desde los CSV del catálogo) se obtiene 100 % en `bsc_semanal` y
en casetas con lote; 30 de 61 lotes quedan por validar con GAQ.

**Cómo actualizar el catálogo.**

```bash
py tools/build_catalogo.py BD_POLLO.xlsx catalogo_maestro.xlsx <carpeta_csv_incubacion> [data/catalogo]
py run_etl.py          # detecta el cambio por hash y reprocesa bd_pollo
py -m unittest discover -s tests -v   # verifica llaves y cargas
```

`build_catalogo.py` necesita pandas y numpy (no son dependencias del ETL);
`<carpeta_csv_incubacion>` debe contener `RECEPCION_HUEVO.csv` y
`CARGAS_INCUBACION.csv`. El cuarto argumento es opcional (por defecto
`data/catalogo`).

## Fuentes de datos reconocidas (patrones)

| Fuente lógica | Patrón de nombre | Ejemplo |
|---|---|---|
| `bd_pollo` | `BD_POLLO*.xlsx` o `DATOS_POLLO*.xlsx` | BD_POLLO_2026.xlsx |
| `incubacion` | `INCUBACIÓN*.xlsx` | INCUBACIÓN_JUNIO.xlsx |
| `mortalidades_repros` | `MORTALIDADES*REPROS*.xlsx` | MORTALIDADES_REPROS.xlsx |
| `produccion_por_lote` | `PRODUCCIÓN*LOTE*.xlsx` | PRODUCCION_POR_LOTE.xlsx |
| `bsc_presentacion` | `BSC*PRESENTACION*.xlsx` o `BSC*SEM*.xlsx` | BSC_PARA_PRESENTACION_INC_SEM_34.xlsx |

Si GAQ empieza a mandar un reporte que no encaja en ningún patrón, solo hay
que agregar una línea nueva en `config.py` (`FILE_PATTERNS`) y su extractor
correspondiente en `extractors.py`.

## Alcance actual y próximos pasos (transparencia para el comité de tesis)

Este pipeline es el entregable de la fase **Data Understanding + Data
Preparation** del Semestre 1. Cubre:

- ✅ Extracción automatizada de los 5 archivos fuente principales
- ✅ Limpieza de valores nulos, errores `#REF!` y normalización de fechas
- ✅ Modelo dimensional de 21 tablas de negocio en 3 módulos (Reproductoras,
  Incubación, Crianza) + 2 de metadatos + 2 vistas
- ✅ Detección de cambios por hash (no reprocesa lo que no cambió)
- ✅ Bitácora auditable de cada corrida
- ✅ Catálogo maestro de granjas, parvadas (granja-ciclo), casetas y lotes de
  reproductoras/proveedores, con llaves estables y trazabilidad
  caseta → parvada_ciclo → granja → lote (`v_trazabilidad`)
- ✅ Reporte de cobertura de llaves en cada corrida

Queda pendiente para Semestre 2 (y está documentado también dentro del
código, en `loaders.py`):

- ⏳ Relación lote → granja reproductora (`lote_catalogo` →
  `lote_reproductoras`), para cerrar la trazabilidad hasta reproductoras.
- ⏳ Validar con GAQ los 30 lotes en estado "solo crianza: validar con GAQ"
  (aparecen en crianza pero no en la recepción de huevo).
- ⏳ Cargar `consumo_diario` desde la hoja BD (hoy viene del pivote CONSUMOS).
- ⏳ `lote_incubacion`: poblarlo y enlazarlo con `parvada.id_lote` (sigue en
  `NULL`) y con `mortalidad_embrionaria_lote` / `inventario_semanal_cajas`.
- ⏳ Migración de SQLite a PostgreSQL para el despliegue final del tablero
  (las notas de conversión ya están al final de `schema.sql`).
- ⏳ Integración de `REPORTE_SEMANA_NN_AVES.xlsx` (por ahora se reconoce
  el patrón pero no tiene loader propio, porque su contenido se solapa
  con `bd_pollo` — se decidirá en Semestre 2 si se fusiona o se separa).

## Requisitos

- Python 3.9+
- `openpyxl` (ver `requirements.txt`)
- No requiere servidor de base de datos: usa SQLite, incluido en Python
- Pruebas: `py -m unittest discover -s tests -v` (biblioteca estándar; no
  requieren los Excel de GAQ)
