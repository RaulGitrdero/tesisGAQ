# Capítulo I. Secciones 1.11 y 1.12 (borrador)

> Borrador para insertar en el Capítulo I después de la sección 1.6 (Hipótesis) o donde indique el director. Redactado sin referencias a rentabilidad, costos ni beneficio económico. Cifras tomadas del documento de contexto (corte 24 de noviembre de 2026).

## 1.11 Objetivos

### 1.11.1 Objetivo general

Desarrollar un modelo de ciencia de los datos que integre los registros operativos de reproductoras, incubación y crianza de Grupo Avícola Quiñones (GAQ) en una base de datos unificada y trazable, y que, mediante análisis estadístico, modelos predictivos y un tablero de control con alertas tempranas, constituya una herramienta de apoyo a la toma de decisiones productivas, siguiendo la metodología CRISP-DM.

### 1.11.2 Objetivos específicos

1. **Diagnóstico y modelo de datos.** Diagnosticar la estructura y la calidad de las fuentes de datos de GAQ (libros de Excel de reproductoras, incubación y crianza) y diseñar un modelo dimensional que establezca la parvada como entidad central, de modo que cada registro pueda rastrearse del lote de huevo a la caseta. *(H₁a)*
2. **Integración de datos.** Construir un proceso ETL en Python que extraiga, limpie, valide y cargue los registros históricos (2020–2026) y los actualizados semanalmente en una base unificada, con un catálogo maestro de granjas, parvadas, casetas y lotes, y con un registro de las ejecuciones y de los problemas de calidad detectados. Meta: al menos 95 % de los registros enlazados a lote y origen de huevo. *(H₁a)*
3. **Análisis exploratorio y contraste estadístico.** Caracterizar el desempeño productivo mediante análisis exploratorio de datos y contrastar, con α = 0.05, si existen diferencias significativas de mortalidad y consumo según estirpe, origen del huevo y estación del año. *(H₁b)*
4. **Modelos predictivos.** Desarrollar y evaluar modelos que anticipen la mortalidad acumulada al día 42 a partir de los primeros 14 días, identifiquen casetas en riesgo, estimen el consumo de alimento, la incubabilidad y la producción de reproductoras, y detecten anomalías y segmentos de comportamiento, comparando su desempeño contra la curva estándar y contra un modelo de referencia. *(H₁c)*
5. **Tablero de control y alertas tempranas.** Diseñar e implementar un tablero de control con indicadores clave de desempeño y alertas tempranas, y validar con datos reales si estas se emiten con mayor anticipación que el semáforo de mortalidad vigente en GAQ. *(H₁d)*

**Correspondencia con CRISP-DM y el cronograma:**

| Objetivo | Fase CRISP-DM | Semestre previsto |
| --- | --- | --- |
| 1 | Comprensión del negocio y de los datos | S1 (ago 2026 – ene 2027) |
| 2 | Preparación de los datos | S1–S2 |
| 3 | Comprensión de los datos y análisis exploratorio | S2 (feb – jul 2027) |
| 4 | Modelado y evaluación | S3 (ago 2027 – ene 2028) |
| 5 | Evaluación y despliegue | S3–S4 (hasta jul 2028) |

## 1.12 Alcances y limitaciones

### 1.12.1 Alcances

**Alcance de la investigación.** Aplicada, cuantitativa y de tipo descriptivo-predictivo. Describe el estado de los datos y el desempeño productivo, y predice mortalidad, consumo, incubabilidad y producción. No es un estudio causal ni experimental.

**Delimitación de contenido.**
- **Cadena productiva:** reproductoras, incubación y crianza de pollo de engorda, con la parvada como eje de trazabilidad.
- **Unidad de análisis:** caseta-parvada en crianza (465 casetas-sexo en la versión vigente de BD_POLLO_2026), lote en incubación y lote de reproductoras.
- **Periodo de los datos:** registros de 2020 a 2026. El corte de la base de crianza vigente es el 12 de octubre de 2026.
- **Fuentes:** las seis fuentes vigentes de GAQ descritas en el protocolo (INCUBACIÓN_JUNIO, BD_POLLO_2026, BSC de incubación, MORTALIDADES_REPROS, PRODUCCION_POR_LOTE y REPORTE_SEMANA_24_AVES).
- **Estándares de referencia:** Ross 308 (estándar externo de la línea genética) y FCS (estándar interno de GAQ).

**Productos.** Base de datos unificada y catálogo maestro, proceso ETL documentado y reproducible, análisis exploratorio con pruebas de hipótesis, modelos predictivos evaluados y un tablero de control con alertas tempranas, validados con datos reales de GAQ.

**Herramientas.** Python como lenguaje principal; SQLite en el prototipo, con migración prevista a un gestor como PostgreSQL.

### 1.12.2 Limitaciones

1. **Calidad de los datos de origen.** Los libros de Excel se actualizan semanalmente sobre los mismos archivos y contienen errores de captura: valores #N/A, #DIV/0! y #REF!, fechas seriales y una fecha del año 2029, edades negativas, categorías de sexo inconsistentes, escalas de mortalidad mezcladas (fracción y porcentaje) y existencias negativas. La limpieza aplica reglas documentadas, pero no puede recuperar información que no fue registrada.
2. **Variables ausentes.** El archivo de crianza vigente no incluye pesajes durante el ciclo ni kilos vendidos. Por ello, no se puede calcular la conversión alimenticia real ni el peso al cierre, y los modelos de consumo se limitan al consumo frente al estándar. Si GAQ proporciona estos datos, el alcance podrá ampliarse.
3. **Unidades pendientes de confirmar.** Las columnas Acumulado y Diario de consumo, el umbral 0.8 de Mort Dia y la columna Diferencia del semáforo requieren confirmación de GAQ, y las conclusiones sobre consumo dependen de ella.
4. **Trazabilidad incompleta.** 30 de los 61 lotes del catálogo solo aparecen en crianza, y falta la relación lote → granja reproductora. Mientras no se valide con GAQ, el análisis por origen del huevo y la trazabilidad completa hasta reproductoras tienen cobertura parcial.
5. **Cobertura temporal desigual.** Los registros históricos de 2020 a 2025 no tienen la misma estructura ni completitud que los de 2026, lo que limita las comparaciones entre años y la estimación de efectos estacionales, que requieren varios ciclos anuales.
6. **Caso único.** Los resultados corresponden a GAQ, sus granjas, estirpes y prácticas de manejo. Su generalización a otras empresas avícolas es limitada y se plantea como hipótesis para estudios posteriores.
7. **Alcance de las asociaciones.** El diseño es observacional. Las diferencias por origen, estirpe o estación se interpretan como asociaciones y no como relaciones causales.
8. **Despliegue.** El tablero se alimenta de la carga semanal de archivos. No incluye captura en tiempo real ni integración con sistemas de las granjas. El formulario de captura directa se considera una línea futura.
9. **Disponibilidad de GAQ.** La validación de lotes, unidades y reglas de negocio depende del tiempo del personal de GAQ y del acceso a los archivos actualizados.

### 1.12.3 Exclusiones

El estudio no evalúa aspectos económicos ni financieros, no emite recomendaciones sanitarias, de nutrición o de manejo veterinario, y no sustituye el criterio técnico del personal de GAQ. Los modelos y las alertas se plantean como apoyo a la decisión, no como decisión automatizada.

---

## Notas para la revisión (no forman parte del texto)

- **Coherencia con las preguntas de 1.4:** el Capítulo I en Claude Docs tiene una pregunta general y cinco específicas que no pude ver. Los cinco objetivos específicos se redactaron para corresponder a H₁a–H₁d y a los análisis P1–P6, A1 y A2. Hay que cotejarlos uno a uno con las cinco preguntas y ajustar el orden si no coinciden.
- **Cambio frente al protocolo:** el protocolo (sección IV) tiene seis objetivos específicos, con "optimizar productividad y rentabilidad" en el general. Aquí se reducen a cinco, se retira "rentabilidad" y se agregan metas verificables ligadas a las hipótesis. Conviene confirmarlo con el director, porque el título registrado sigue diciendo "Rentabilidad".
- **Pendiente de la sección 1.12.2, punto 5:** supongo que 2020–2025 tiene estructura distinta a 2026. Se deduce de los 23 CSV extraídos, pero no lo revisé. Falta confirmarlo antes de dejarlo en el texto.
- **Cifras para verificar:** 465 casetas-sexo y 61 lotes (30 solo en crianza) provienen del documento de contexto.
- **Referencias:** este bloque no cita fuentes. Para las limitaciones de datos de las empresas avícolas se puede usar a Castellanos-Ruelas et al. (2022), ya incluido en el protocolo, pero esa cita aún no la he verificado.
