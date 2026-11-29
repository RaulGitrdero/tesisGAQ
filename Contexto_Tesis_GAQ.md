# Contexto de la tesis GAQ: traspaso a un chat nuevo

Corte: 24 de noviembre de 2026. Copia este documento al iniciar un chat nuevo (o di "lee claude/Contexto_Tesis_GAQ.md del proyecto") y adjunta `Archivos_Tesis_GAQ.zip` más los Excel fuente de GAQ que vayas a usar.

## 1. Quién y qué

- **Autor:** Raúl Alfonso Cordero Villalobos, Maestría en Ciencia de los Datos, CUCEA, Universidad de Guadalajara. Línea de investigación: Big Data.
- **Director de tesis:** Eduardo de la Fuente. **Coordinadora de la maestría:** Ana Rosa Jiménez Meza.
- **Título registrado:** Modelo de Ciencia de los Datos para la Optimización de la Productividad y Rentabilidad en la Industria Avícola. Caso: Grupo Avícola Quiñones (GAQ).
- **Duración:** 4 semestres, ago 2026 – jul 2028. Hoy: Semestre 1 (ago 2026 – ene 2027), fase CRISP-DM de comprensión del negocio y de los datos.
- **Problema:** GAQ registra reproductoras, incubación y crianza en libros de Excel separados que actualiza cada semana sobre los mismos archivos, sin modelo de datos común, con errores de captura y sin trazabilidad lote → parvada. Las decisiones son reactivas.
- **Propuesta:** base unificada y trazable (ETL + modelo dimensional), modelos predictivos y tablero de control con alertas tempranas, con CRISP-DM como marco.

## 2. Preferencias de trabajo

- Todo en español, registro académico (normas CUCEA/UdeG), referencias en APA 7.
- Usar terminología de ciencia de datos: CRISP-DM, pipeline, ETL, EDA, "tablero de control" (no dashboard), "indicadores clave de desempeño" (no KPIs).
- **No mencionar rentabilidad, costos ni beneficio económico** en el texto de la tesis: hablar de "herramientas para la toma de decisiones". El título aún dice "Rentabilidad"; cambiarlo solo si lo acuerda con el director.
- Python es el lenguaje principal. **No usar dbt** por ahora.
- Trabajar con datos reales de GAQ, no ejemplos hipotéticos.
- Ross 308 = estándar externo de la línea genética. FCS = Feed Conversion Standard, estándar interno de GAQ (conversión alimenticia acumulada esperada por etapa). BSC = Balance Scorecard.

## 3. Entregables hechos

| Entregable | Archivo / enlace | Notas |
| --- | --- | --- |
| Protocolo de investigación (formato CUCEA, 12 secciones) | Protocolo_MCD_Cordero_Villalobos.docx | Pendiente: numeración de la lista en 8.3 empieza en 7 |
| Presentación de coloquio (7 diapositivas, 5 min) | Coloquio_Avicola_Quinones.pptx | |
| Plan del Semestre 1 (Capítulo I, ETL, BD con diagramas) | Plan_Semestre1_ETL_BaseDatos.docx | |
| Ejercicios de distribuciones (binomial, exponencial, Poisson) | Distribuciones_Probabilidad_Avicola.docx | Huevo apto p = 0.87, n = 500; λ = 0.125 alertas/día |
| 23 CSV extraídos de los Excel | CSVs_Avicola_Quinones_v2.zip | ≈64 mil registros, 2020–2026 |
| ETL Python + SQLite | gaq_etl_pipeline.zip | Ver sección 5 |
| Diccionario de datos de las 15 hojas de BD_POLLO_2026 | Diccionario_Datos_BD_POLLO_2026.xlsx | Problemas de calidad marcados en amarillo |
| Catálogo maestro | Catalogo_Maestro_GAQ.xlsx, Catalogo_CSVs.zip, build_catalogo.py | Ver sección 6 |
| Capítulo I (borrador) | https://claude.ai/artifact/KLW7YPCQ2sBmqKCzG9qr9h (Claude Doc) | Secciones 1.1 a 1.10 + fuentes |
| Línea del tiempo interactiva "Ruta de tesis GAQ" | https://claude.ai/artifact/EyZkHPFBSLC6C9yPfQ4CM9 (HTML) | Secciones A–D, corte 17 nov 2026 |

## 4. Fuentes de datos de GAQ (versión vigente)

| Archivo | Módulo | Tamaño |
| --- | --- | --- |
| INCUBACIÓN_JUNIO.xlsx | Incubación | 12.9 MB |
| BD_POLLO_2026.xlsx (versión actualizada, corte 12 oct 2026) | Crianza | 7.1 MB |
| BSC_PARA_PRESENTACION_INC_SEM_34.xlsx | Incubación | 1.9 MB |
| MORTALIDADES_REPROS.xlsx | Reproductoras | 1.6 MB |
| PRODUCCION_POR_LOTE.xlsx | Reproductoras | 0.85 MB |
| REPORTE_SEMANA_24_AVES.xlsx | Crianza | 0.36 MB |

Reemplazados, no usar: DATOS_POLLO_2026.xlsx y el BD_POLLO_2026 anterior (5.9 MB).

**BD_POLLO_2026, hojas clave:**
- `BD` (encabezado en fila 2): registro diario por caseta. 24,606 registros, 24 mar – 12 oct 2026. Columnas: Fecha, Granja ("Nombre- ciclo / año"), Caseta ("Kz n"), Fecha2 (encasetado), Lote, Sexo, Estirpe, Peso (g pollito), Encasetado (aves), Edad, Cantidad (muertes del día), % Mort día y % Mort Std (fracciones), Acumulado y Diario (consumo, unidades por confirmar), Std, Venta real, Columna1/2 (llaves técnicas).
- `Encasetado` (465 casetas-sexo, con Origen de huevo: GAQ, Alpera, Neria, Suamy), `% Caseta` (aves exactas por lote), `Mort Dia` (corte diario, existencia, estatus), `Pollito entregado`, `Orden granjas` (capacidad por clima), `KPIs` (tabla de nutrición estándar días 1–67), `SEMAFORO DE MORTALIDAD`. Existencia, CONSUMOS y Detalle1–3 son tablas dinámicas derivadas: no cargar.
- **Problemas de calidad:** #N/A, #DIV/0! y #REF! en la hoja BD; fechas seriales y una de 2029; edad −1; sexo "macho"/"M / H"; escalas de mortalidad mezcladas (fracción vs %); existencias negativas; columna Diario con unidad inconsistente; "Encasetado" es fecha en unas hojas y número de aves en otras.

## 5. ETL (gaq_etl_pipeline.zip)

- Python + SQLite. Módulos: config.py (patrones regex por fuente), utils.py, extractors.py, loaders.py, pipeline.py, run_etl.py (`--force`, `--no-csv`), schema.sql (20 tablas incl. etl_run_log).
- Descubre los archivos semanales por patrón de nombre, omite los sin cambios (hash MD5), recarga completa por fuente. Última prueba: 20 tablas, ~32 mil filas, sin errores.
- **Pendientes:** `consumo_diario` con 2 filas (tomar consumo de la hoja BD, no del pivote CONSUMOS); `lote_incubacion` vacía (cargar CARGAS, RECEPCION y COMPRA de huevo); integrar el catálogo maestro y sus llaves.

## 6. Modelo de datos y catálogo

- Modelo entidad-relación de 15 entidades en 3 módulos (Reproductoras, Incubación, Crianza), con PARVADA como entidad central.
- Catálogo maestro: 31 granjas ("Los Mochis" = "Mochis"), 81 parvadas (granja + ciclo + año, clave tipo `SAN_AGUSTIN-C4-26`), 465 casetas-parvada (`SAN_AGUSTIN-C4-26-K3`), 61 lotes, 1,027 relaciones caseta-lote. El 100 % de los registros de BD con fecha queda enlazado.
- 30 de 61 lotes solo aparecen en crianza (317–330, 96–99, 176–180, 3, 4, 42A/B…): validar con GAQ. Falta la relación lote → granja reproductora.

## 7. Capítulo I (estado)

Estructura basada en la introducción tipo MIT (contexto, problema, motivación, solución, contribuciones, estructura):
1.1 Introducción · 1.2 Antecedentes · 1.3 Planteamiento del problema · 1.4 Preguntas (general + 5 específicas) · 1.5 Justificación · 1.6 Hipótesis (H₁, H₀, H₁a–H₁d) · 1.7 Propuesta, contribuciones y beneficios para GAQ · 1.8 Análisis predictivos (P1 mortalidad al cierre, P2 caseta en riesgo, P3 mortalidad diaria Poisson, P4 consumo, P5 incubabilidad, P6 producción de reproductoras, A1 anomalías, A2 segmentación) · 1.9 Metodologías por fase CRISP-DM · 1.10 Estructura de la tesis (5 capítulos) · Fuentes consultadas.

**Falta:** objetivos general y específicos, alcances y limitaciones, referencias de avicultura (producción nacional UNA/SIAP, avicultura de precisión, predicción de mortalidad), revisión del director.

**Hipótesis específicas:** H₁a ≥95 % de registros enlazados a lote y origen (ya se cumple a nivel caseta); H₁b diferencias significativas por estirpe, origen y estación (α = 0.05); H₁c predicción de mortalidad al día 42 con los primeros 14 días mejor que la curva estándar; H₁d alertas antes que el semáforo actual.

## 8. Cifras preliminares (BD_POLLO_2026, datos sin limpiar)

| Indicador | Valor | Cálculo |
| --- | --- | --- |
| Mortalidad acumulada promedio | 11.7 % (mediana 10.7 %, p10–p90 6.3–19.4 %) | Mort Dia, % Mort, 319 casetas finalizadas |
| Mortalidad primera semana | 1.6 % | BD, Σ Cantidad días 0–7 / encasetadas, 466 granja-caseta |
| Días sobre estándar diario | 31 % | BD, % Mort día > % Mort Std, 24,147 días |
| Consumo real / estándar | 0.89 × | Mediana Diario/Std, Diario entre 0 y 1, 22,219 días |
| Edad promedio a la venta | 56.6 días | BD, Venta real > 0, 344 casetas |

No se puede calcular con este archivo: conversión alimenticia real ni peso al cierre (no hay pesajes ni kilos vendidos).

## 9. Plan de los semestres restantes (propuesta, por confirmar con el director)

- **S1 (resto, hasta ene 2027):** completar Capítulo I, integrar catálogo al ETL, validar lotes y unidades con GAQ, notebook de EDA inicial, entrega S1. Completar S1 = 25 % de la tesis.
- **S2 (feb–jul 2027):** Capítulo II (marco teórico), modelo dimensional final, carga histórica 2020–2026, EDA y pruebas estadísticas (H₁b), Capítulo III (metodología).
- **S3 (ago 2027 – ene 2028):** modelos predictivos (H₁c), evaluación, prototipo del tablero, Capítulo IV (resultados).
- **S4 (feb–jul 2028):** despliegue (ETL + tablero + alertas, H₁d), validación con GAQ, Capítulo V, redacción final y defensa.

## 10. Preguntas abiertas con GAQ / director

- Unidades de las columnas Acumulado y Diario (consumo).
- Significado del umbral 0.8 en Mort Dia y de la columna Diferencia del semáforo.
- Lotes sin respaldo y relación lote → granja reproductora.
- ¿Hay pesajes durante el ciclo y kilos vendidos? (habilitaría la conversión alimenticia real).
- Resultado de la reunión del 13 nov 2026 con el director y la coordinadora (no registrado aún).
- Ideas en evaluación: formulario de captura directa a PostgreSQL (Streamlit para prototipo, Django para producción; depende de si GAQ usa Google o Microsoft y de la conectividad en granjas).

## 11. Instrucción sugerida para el chat nuevo

> Continúo mi tesis de maestría sobre Grupo Avícola Quiñones. Lee el documento de contexto adjunto (Contexto_Tesis_GAQ) y los archivos del zip. Trabaja en español académico, sin mencionar rentabilidad. El siguiente paso es: [escribe aquí la tarea].
