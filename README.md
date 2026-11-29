# Tesis de maestría — Ciencia de los Datos (CUCEA, UdeG)

Modelo de ciencia de los datos para la crianza de pollo de engorda (caso de estudio: empresa avícola).

| Ruta | Contenido |
| --- | --- |
| `Tesis_Borrador_CUCEA.docx` / `.md` | Borrador de la tesis con la estructura de la plantilla CUCEA |
| `herramientas_borrador/` | Scripts que generan el borrador (`build_tesis.py`, `to_md.py`) y exportan conversaciones |
| `gaq_etl/` | ETL en Python + SQLite con catálogo maestro integrado (ver su README) |
| `docs/sesiones/` | Conversaciones de trabajo exportadas |
| `Contexto_Tesis_GAQ.md` | Documento de contexto y traspaso entre sesiones |

**Datos:** los archivos de la empresa (Excel, CSV, zips, `gaq.db`) no se versionan por confidencialidad (ver `.gitignore`). Para correr las pruebas del ETL hay que copiar los CSV del catálogo a `gaq_etl/data/catalogo/`.
