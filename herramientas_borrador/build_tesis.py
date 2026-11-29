# -*- coding: utf-8 -*-
"""Genera el borrador de tesis sobre la plantilla CUCEA (3 CONTENIDO CUCEA.docx)."""
import re, copy, sys
from docx import Document
from docx.shared import Pt, Cm, Twips
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

TEMPLATE = r"C:\Users\PC BEAR\Documents\MCD\Protocolo\3  CONTENIDO  CUCEA.docx"
OUT = r"C:\Users\PC BEAR\Documents\MCD\Tesis\Tesis_Borrador_CUCEA.docx"

doc = Document(TEMPLATE)
body = doc.element.body
sect = body.find(qn('w:sectPr'))
for el in list(body):
    if el is not sect:
        body.remove(el)

FONT = "Times New Roman"
TOKEN = re.compile(r'(\*\*.+?\*\*|\*.+?\*|\[\[.+?\]\])')


def _fmt(run, size=12, bold=None, italic=None):
    run.font.name = FONT
    run._element.rPr.rFonts.set(qn('w:hAnsi'), FONT)
    run._element.rPr.rFonts.set(qn('w:cs'), FONT)
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def add_runs(par, text, size=12, bold=False):
    for part in TOKEN.split(text):
        if not part:
            continue
        if part.startswith('**') and part.endswith('**'):
            r = par.add_run(part[2:-2]); _fmt(r, size, True)
        elif part.startswith('[[') and part.endswith(']]'):
            r = par.add_run('[' + part[2:-2] + ']'); _fmt(r, size, bold)
            r.font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif part.startswith('*') and part.endswith('*') and len(part) > 2:
            r = par.add_run(part[1:-1]); _fmt(r, size, bold, True)
        else:
            r = par.add_run(part); _fmt(r, size, bold)


def spacing(par, line=2.0, after=0, before=0):
    pf = par.paragraph_format
    pf.line_spacing = line
    pf.space_after = Pt(after)
    pf.space_before = Pt(before)


def page_break():
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    spacing(p, 1.0)


def chapter(text):
    if len(doc.paragraphs) > 0:
        page_break()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_runs(p, text, 14, True)
    for r in p.runs: r.bold = True
    spacing(p, 1.0, after=12)


def heading(text):
    p = doc.add_paragraph()
    add_runs(p, text, 12, True)
    for r in p.runs: r.bold = True
    spacing(p, 2.0, after=3)
    p.paragraph_format.keep_with_next = True


def sub(text):
    p = doc.add_paragraph()
    add_runs(p, text, 12, True)
    for r in p.runs: r.bold = True
    spacing(p, 1.5, after=3, before=6)
    p.paragraph_format.keep_with_next = True


def para(text):
    p = doc.add_paragraph()
    p.paragraph_format.first_line_indent = Twips(708)
    add_runs(p, text)
    spacing(p, 2.0)


def items(lst, numbered=False):
    for i, t in enumerate(lst, 1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.left_indent = Twips(708 + 360)
        pf.first_line_indent = Twips(-360)
        add_runs(p, (f"{i}. " if numbered else "• ") + t)
        spacing(p, 2.0)


def _cell_borders(tbl):
    tblPr = tbl._tbl.tblPr
    borders = OxmlElement('w:tblBorders')
    for e in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        b = OxmlElement(f'w:{e}')
        b.set(qn('w:val'), 'single'); b.set(qn('w:sz'), '4')
        b.set(qn('w:space'), '0'); b.set(qn('w:color'), '000000')
        borders.append(b)
    tblPr.append(borders)


def table(num, title, header, rows, widths=None, size=10):
    p = doc.add_paragraph()
    add_runs(p, f"**Tabla {num}**", 12)
    spacing(p, 1.0, after=0, before=6)
    p.paragraph_format.keep_with_next = True
    p = doc.add_paragraph()
    add_runs(p, f"*{title}*", 12)
    spacing(p, 1.0, after=4)
    p.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(header))
    _cell_borders(t)
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ''
        add_runs(c.paragraphs[0], h, size, True)
        for r in c.paragraphs[0].runs: r.bold = True
        spacing(c.paragraphs[0], 1.0, after=2, before=2)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ''
            add_runs(cells[i].paragraphs[0], v, size)
            spacing(cells[i].paragraphs[0], 1.0, after=2, before=2)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    # repetir encabezado
    trPr = t.rows[0]._tr.get_or_add_trPr()
    h = OxmlElement('w:tblHeader'); h.set(qn('w:val'), 'true'); trPr.append(h)
    p = doc.add_paragraph(); spacing(p, 1.0, after=6)
    return t


def note(text):
    p = doc.add_paragraph()
    add_runs(p, text, 10)
    spacing(p, 1.0, after=8)


# =====================================================================
# CAPÍTULO I
# =====================================================================
chapter("CAPÍTULO I: CONTEXTO DEL PROBLEMA")

heading("1.1 Introducción")
para("En la producción de pollo de engorda, quien opera necesita medir, comparar y anticipar su desempeño con rapidez y no solo al cierre del ciclo, porque las decisiones diarias sobre unos pocos puntos porcentuales de mortalidad, consumo de alimento o conversión se traducen en diferencias importantes en el desempeño productivo. En México, la Unión Nacional de Avicultores (UNA) reportó para 2023 una producción de carne de pollo cercana a 3.85 millones de toneladas y un consumo per cápita de alrededor de 34.7 kg [[CITA PENDIENTE: confirmar estas cifras en el boletín oficial de la UNA o en el SIAP y citar la fuente; por ahora provienen de notas de prensa del sector]]. Esa necesidad convierte la información operativa en un insumo para la toma de decisiones.")
para("Grupo Avícola Quiñones (GAQ) opera 31 granjas de engorda y varias líneas de incubación en Jalisco, México. Su información operativa existe y es abundante: solo en 2026, la base de crianza acumula 24,606 registros diarios de 465 casetas distribuidas en 81 parvadas (combinación de granja y ciclo), a los que se suman los registros de recepción de huevo, cargas de incubadora y reproductoras. Sin embargo, esa información se registra en libros de Excel independientes que se actualizan cada semana sobre los mismos archivos, con referencias rotas, nombres inconsistentes y sin un modelo de datos común. Por ello se usa para reportar lo ocurrido y rara vez para decidir lo que sigue.")
para("Esta investigación se centra en la crianza de pollo de engorda, la etapa que concentra el mayor volumen de registros y las decisiones operativas diarias. Propone un **modelo de ciencia de los datos** que integre los registros de crianza en una base unificada y trazable, enlazada al lote y al origen del huevo de cada caseta, y que sobre ella construya indicadores clave de desempeño, modelos analíticos y un tablero de control para la toma de decisiones proactiva. El trabajo sigue la metodología CRISP-DM (Chapman et al., 2000) y se inscribe en la línea de investigación Big Data de la Maestría en Ciencia de los Datos del Centro Universitario de Ciencias Económico Administrativas (CUCEA) de la Universidad de Guadalajara.")
para("La tesis se organiza en cinco capítulos. El Capítulo I presenta el contexto del problema, la justificación, las hipótesis y los objetivos. El Capítulo II desarrolla el marco teórico conceptual: la cadena productiva avícola y sus estándares técnicos, la ciencia de los datos, la ingeniería de datos, el análisis estadístico, el modelado predictivo y los tableros de control. El Capítulo III describe el contexto metodológico: fuentes de datos, proceso de extracción, transformación y carga (ETL), modelo de datos, diseño de los modelos predictivos y alcances. El Capítulo IV reúne los resultados y su discusión, y el Capítulo V las conclusiones y el trabajo futuro.")

heading("1.2 Planteamiento del problema")
para("GAQ no puede conocer ni anticipar su desempeño con la rapidez que exige su operación, porque su información está fragmentada en archivos de Excel sin un modelo de datos común. El problema tiene tres componentes.")
para("**Fragmentación y falta de trazabilidad.** Los registros de crianza no comparten llaves con los de recepción de huevo e incubación. No se puede saber con certeza de qué lote y de qué proveedor proviene el pollito de cada caseta, y la mezcla de orígenes de huevo en una misma caseta (en 2026, GAQ, Alpera, Neria y Suamy) impide medir qué proveedor o lote afecta más la mortalidad o el consumo. De los 61 códigos de lote que aparecen en crianza, 30 no se pueden validar contra la recepción de huevo.")
para("**Calidad e inconsistencia de los datos.** Los libros incluyen errores de fórmula (#N/A, #DIV/0!, #REF!), fechas capturadas como números seriales o con año erróneo (2029), existencias negativas en casetas finalizadas, escalas de mortalidad mezcladas (fracción y porcentaje), sexo capturado de tres maneras y unidades ambiguas en el consumo. Cada reporte (semáforo de mortalidad, tabla de existencias, conciliación de pollito entregado) se recalcula a mano o con tablas dinámicas, de modo que dos reportes pueden dar cifras distintas para la misma caseta.")
para("**Decisiones reactivas.** El semáforo de mortalidad compara el día actual con un estándar fijo, pero no estima la mortalidad futura ni el riesgo de una parvada. Los resultados del ciclo se conocen al cierre, cuando ya no se pueden corregir, y el análisis histórico es limitado porque cada actualización sobrescribe el archivo anterior.")
para("La consecuencia es que la empresa dedica tiempo a preparar y conciliar información en lugar de analizarla, y pierde la oportunidad de intervenir antes de que una desviación de mortalidad o consumo se vuelva un problema en la operación. Falta, por tanto, un modelo que integre los datos de crianza con el origen del pollito, garantice su calidad y permita medir, comparar y predecir el desempeño de las parvadas como herramienta para la toma de decisiones.")
sub("Preguntas de investigación")
para("**Pregunta general.** ¿En qué medida un modelo de ciencia de los datos aplicado a los registros de crianza de pollo de engorda de Grupo Avícola Quiñones, con trazabilidad al origen del pollito, permite optimizar su productividad y aportar herramientas para la toma de decisiones?")
para("**Preguntas específicas.**")
items([
    "¿Qué estructura de datos (modelo dimensional y proceso ETL) permite integrar los registros de crianza y darles trazabilidad hasta el lote y el origen del huevo a partir de los archivos de Excel actuales?",
    "¿Qué problemas de calidad presentan esos datos y cómo afectan los indicadores de mortalidad y consumo?",
    "¿Qué variables (línea genética, origen del huevo, lote, edad, estación y granja) explican las diferencias de mortalidad y consumo entre parvadas?",
    "¿Qué precisión alcanzan modelos predictivos de mortalidad acumulada y consumo frente a los estándares actuales (Ross 308 y FCS)?",
    "¿Qué indicadores y visualizaciones debe incluir un tablero de control para que GAQ detecte desviaciones a tiempo y decida con base en datos?",
], numbered=True)

heading("1.3 Justificación")
para("Este estudio se justifica por su aporte en cuatro ámbitos.")
para("**Académico.** Documenta un caso real de integración de datos y analítica predictiva en una agroindustria que opera con hojas de cálculo, un escenario frecuente y poco estudiado. Aplica el ciclo CRISP-DM de extremo a extremo y deja un diseño reproducible (catálogo maestro, diccionario de datos y proceso ETL) que otros trabajos pueden reutilizar.")
para("**Práctico y operativo.** Reduce el tiempo de preparación y conciliación de reportes mediante la actualización automatizada de los archivos que GAQ ya genera cada semana, y añade trazabilidad de cada caseta hasta el lote y el origen del huevo.")
para("**Toma de decisiones.** La mortalidad y el consumo de alimento son los indicadores que más pesan en la operación. Con poblaciones cercanas a 2.8 millones de aves activas, detectar a tiempo una desviación de décimas de punto porcentual involucra miles de aves y kilogramos de alimento por ciclo. Indicadores, predicciones y alertas confiables dan a GAQ herramientas para decidir antes de que la desviación se consolide.")
para("**Tecnológico y de gestión.** Pasar de reportes reactivos a un tablero de control con alertas tempranas y modelos predictivos, alineado con la transformación digital de la industria agroalimentaria, permite además comparar líneas genéticas, proveedores de huevo y granjas con criterios homogéneos.")
para("El proyecto es viable: se cuenta con acceso a los datos reales de GAQ, con 24,606 registros diarios de crianza en 2026 y registros históricos desde 2020.")

heading("1.4 Hipótesis")
para("**Hipótesis general (H₁).** La implementación de un modelo de ciencia de los datos que integre los registros de crianza de GAQ con el origen del pollito mejora la capacidad de la empresa para vigilar y anticipar su mortalidad y consumo de alimento, frente al esquema actual basado en reportes de Excel independientes.")
para("**Hipótesis nula (H₀).** El modelo no produce una mejora medible en esa capacidad respecto del esquema actual.")
para("**Hipótesis específicas.**")
items([
    "**H₁ₐ.** Un modelo dimensional con un catálogo maestro de lotes y parvadas permite enlazar al menos 95 % de los registros de crianza con su lote y origen de huevo.",
    "**H₁b.** La mortalidad acumulada y el consumo de alimento difieren de forma estadísticamente significativa (α = 0.05) según la línea genética, el origen del huevo y la estación del ciclo. [[Revisar con el director: el borrador anterior decía «conversión alimenticia»; con los datos actuales solo se puede analizar el consumo]]",
    "**H₁c.** Un modelo predictivo entrenado con los primeros 14 días de la parvada estima la mortalidad acumulada al día 42 con un error absoluto medio menor que el de la curva estándar usada hoy. [[Ajustar días y métrica tras la fase de modelado]]",
    "**H₁d.** Un tablero de control con alertas basadas en esos modelos permite detectar una parvada en riesgo antes que el semáforo actual. [[Definir con GAQ el criterio de detección y la validación con parvadas históricas]]",
], numbered=True)
para("Las hipótesis H₁b, H₁c y H₁d son contrastables con los datos de 2026 y se verificarán en las fases de modelado y evaluación de CRISP-DM. Los umbrales numéricos son propuestas iniciales por confirmar con el director.")

heading("1.5 Objetivos")
sub("General")
para("Desarrollar un modelo de ciencia de los datos que integre los registros operativos de crianza de pollo de engorda de GAQ en una base de datos unificada y trazable hasta el lote y el origen del huevo, y que, mediante análisis estadístico, modelos predictivos y un tablero de control con alertas tempranas, constituya una herramienta de apoyo a la toma de decisiones productivas, siguiendo la metodología CRISP-DM.")
sub("Particulares")
items([
    "Diagnosticar la estructura y la calidad de las fuentes de datos de crianza de GAQ y diseñar un modelo dimensional que establezca la parvada como entidad central, de modo que cada registro pueda rastrearse del lote de huevo a la caseta (H₁ₐ).",
    "Construir un proceso ETL en Python que extraiga, limpie, valide y cargue los registros históricos (2020–2026) y los actualizados cada semana en una base unificada, con un catálogo maestro de granjas, parvadas, casetas y lotes y un registro de los problemas de calidad detectados. Meta: al menos 95 % de los registros enlazados a lote y origen de huevo (H₁ₐ).",
    "Caracterizar el desempeño productivo mediante análisis exploratorio de datos y contrastar, con α = 0.05, si existen diferencias significativas de mortalidad y consumo según línea genética, origen del huevo y estación del año (H₁b).",
    "Desarrollar y evaluar modelos que anticipen la mortalidad acumulada al día 42 a partir de los primeros 14 días, identifiquen casetas en riesgo, estimen la mortalidad diaria y el consumo de alimento, y detecten anomalías y segmentos de comportamiento, comparando su desempeño contra la curva estándar y contra un modelo de referencia (H₁c).",
    "Diseñar e implementar un tablero de control con indicadores clave de desempeño y alertas tempranas, y validar con datos reales si estas se emiten con mayor anticipación que el semáforo de mortalidad vigente en GAQ (H₁d).",
], numbered=True)

# =====================================================================
# CAPÍTULO II
# =====================================================================
chapter("CAPÍTULO II: MARCO TEÓRICO CONCEPTUAL")

heading("2.1 La cadena productiva avícola y sus estándares técnicos")
para("La producción de carne de pollo es una cadena integrada en tres etapas dependientes entre sí. Las **reproductoras** (*parent stock*) son las aves progenitoras cuyo producto es el huevo fértil; su desempeño se evalúa por el porcentaje de producción de huevo, el porcentaje de huevo incubable, el consumo de alimento por sexo, el porcentaje de apareamiento y la mortalidad por edad (Leeson y Summers, 2010). La **incubación** convierte el huevo fértil en pollito de un día; se mide por el porcentaje de nacimiento (incubabilidad), la fertilidad y la mortalidad embrionaria, que se clasifica por fase del desarrollo (infértil, temprana, intermedia y tardía). La **crianza o engorda** lleva al ave hasta su peso de venta, en cerca de 60 días en las parvadas de GAQ, y se mide por la mortalidad, el peso, el consumo de alimento y la conversión alimenticia, es decir, los kilogramos de alimento consumidos por kilogramo de peso vivo producido.")
para("Lo ocurrido en una etapa condiciona a la siguiente: la edad de la reproductora y el almacenamiento del huevo afectan el nacimiento, y la calidad del pollito afecta la mortalidad y el crecimiento en granja. Por ello, aunque esta tesis se centra en la crianza, incorpora el lote y el origen del huevo de cada caseta como variables explicativas; el análisis de reproductoras e incubación queda como trabajo futuro. [[CITA PENDIENTE: fuente sobre el efecto de la edad de la reproductora y el almacenamiento del huevo en la incubabilidad y el desempeño del pollo]]")
para("El desempeño se evalúa contra estándares técnicos. El externo es el manual de objetivos de desempeño de la línea genética, en este caso Ross 308 (Aviagen, 2022), que define curvas de peso, consumo y conversión por día de vida. El interno de GAQ es el **FCS** (*Feed Conversion Standard*), que fija la conversión alimenticia acumulada esperada por etapa productiva. Las tablas de nutrición de la empresa definen, día por día, la mortalidad, el peso, el consumo y la conversión esperados; por ejemplo, el estándar de mortalidad acumulada llega a 12.7 % al día 67. A ello se suma el *Balance Scorecard* (BSC), un tablero semanal que contrasta lo real con lo presupuestado y que la empresa utiliza para incubación y crianza. La coexistencia de ambos estándares ofrece una doble referencia: Ross 308 permite compararse con la industria global y el FCS evalúa la consistencia interna entre granjas y parvadas.")

heading("2.2 Ciencia de los datos y la metodología CRISP-DM")
para("La ciencia de los datos es una disciplina que combina estadística, programación y conocimiento del dominio para extraer conocimiento accionable a partir de datos (Provost y Fawcett, 2013). Su ciclo de vida más difundido es CRISP-DM (*Cross-Industry Standard Process for Data Mining*), que organiza un proyecto en seis fases iterativas: comprensión del negocio, comprensión de los datos, preparación de los datos, modelado, evaluación y despliegue (Chapman et al., 2000).")
para("En esta tesis, CRISP-DM estructura el trabajo por semestres. La comprensión del negocio y de los datos corresponde al primer semestre, que incluye el perfilado de las fuentes, el diccionario de datos y el catálogo maestro. La preparación de los datos (ETL y modelo dimensional) y el análisis exploratorio ocupan el segundo semestre, el modelado y la evaluación el tercero, y el despliegue y la validación con GAQ el cuarto. La iteración entre fases es parte del método: por ejemplo, los problemas de calidad detectados en la comprensión de los datos regresan a la fase de negocio como preguntas para la empresa.")

heading("2.3 Ingeniería de datos: ETL, calidad y modelo dimensional")
para("La ingeniería de datos reúne los procesos y arquitecturas necesarios para recolectar, transformar y almacenar datos de modo que sean útiles para el análisis. El proceso **ETL** (extracción, transformación y carga) toma datos de fuentes heterogéneas, aplica reglas de limpieza y estandarización, y los carga en un repositorio común (Kimball y Ross, 2013). Un ETL robusto es repetible, registra cada ejecución y detecta qué fuentes cambiaron, lo que es necesario cuando los archivos de origen se actualizan cada semana.")
para("La calidad de los datos se entiende como multidimensional: además de la exactitud, importan la completitud, la consistencia, la oportunidad y la interpretabilidad (Wang y Strong, 1996). Estas dimensiones permiten traducir los problemas observados en GAQ (errores de fórmula, escalas mezcladas, fechas erróneas) en reglas de validación medibles y en un diagnóstico cuantitativo.")
para("El **modelo dimensional** organiza la información en tablas de hechos, que registran eventos medibles (por ejemplo, la mortalidad diaria de una caseta), y tablas de dimensiones, que los describen (granja, parvada, caseta, lote, estirpe, fecha) (Kimball y Ross, 2013). Este esquema facilita el análisis por distintos ejes y la trazabilidad. Un **catálogo maestro** (granjas, parvadas, casetas y lotes con llaves únicas y normalizadas) es la pieza que permite enlazar archivos que originalmente no comparten identificadores.")

heading("2.4 Análisis exploratorio de datos e inferencia estadística")
para("El análisis exploratorio de datos (EDA) examina un conjunto de datos mediante estadística descriptiva y visualización para conocer su estructura, detectar valores atípicos y formular hipótesis (Tukey, 1977; James et al., 2021). En el contexto avícola permite caracterizar distribuciones de mortalidad, curvas por edad, diferencias entre granjas y comportamientos estacionales.")
para("Para contrastar si existen diferencias entre grupos (línea genética, origen del huevo, estación) se emplean pruebas de hipótesis. Cuando los supuestos de normalidad y homogeneidad de varianzas se cumplen, se usa el análisis de varianza; cuando no, la prueba no paramétrica de Kruskal-Wallis (Kruskal y Wallis, 1952), y la prueba chi-cuadrada para asociaciones entre variables categóricas. Con muestras grandes, como las de esta tesis, la significancia estadística debe acompañarse de medidas de tamaño del efecto para evitar conclusiones triviales (James et al., 2021).")

heading("2.5 Modelado predictivo y detección de anomalías")
para("Los modelos predictivos usan datos históricos para estimar resultados futuros. En aprendizaje supervisado, la **regresión** estima una variable continua (por ejemplo, la mortalidad acumulada al cierre) y la **clasificación** una categoría (por ejemplo, si una caseta superará el estándar). Entre las técnicas candidatas están la regresión lineal y regularizada, los bosques aleatorios (Breiman, 2001) y el *gradient boosting* (Chen y Guestrin, 2016). Para conteos, como las muertes diarias por caseta, los modelos lineales generalizados de Poisson y binomial negativa son apropiados (McCullagh y Nelder, 1989). Para series de tiempo, como el consumo diario o la postura de reproductoras, se emplean modelos de pronóstico (Hyndman y Athanasopoulos, 2021), y para el tiempo hasta un evento, el estimador de Kaplan-Meier y el modelo de Cox (Kaplan y Meier, 1958; Cox, 1972).")
para("En aprendizaje no supervisado, el agrupamiento (*k-means*, jerárquico) segmenta casetas con perfiles similares, y métodos como *Isolation Forest* (Liu et al., 2008) detectan observaciones fuera del comportamiento esperado (Chandola et al., 2009). La evaluación de modelos con datos ordenados en el tiempo exige particiones temporales (entrenar con ciclos anteriores y probar con posteriores) para no filtrar información del futuro, y se mide con el error absoluto medio en regresión y el área bajo la curva ROC en clasificación, siempre frente a una línea base. Para que los resultados sean utilizables por la operación se requiere interpretabilidad, por ejemplo con valores SHAP (Lundberg y Lee, 2017).")

heading("2.6 Tableros de control y alertas tempranas")
para("Un tablero de control presenta de manera visual y concentrada los indicadores clave de desempeño necesarios para vigilar una operación, de forma que se puedan leer de un vistazo (Few, 2006). En el modelo propuesto, el tablero es la capa de comunicación: traduce los resultados del procesamiento y el modelado en información accionable para quienes toman decisiones.")
para("Las alertas tempranas se apoyan en el control estadístico de procesos, que distingue la variación normal de la que indica una causa asignable mediante gráficos de control (Montgomery, 2019). Combinadas con predicciones de riesgo, permiten pasar de comparar el día actual contra un estándar fijo, como hace el semáforo de mortalidad de GAQ, a avisar cuando la trayectoria de una caseta anticipa una desviación.")

heading("2.7 Antecedentes de la analítica de datos en la avicultura")
para("La literatura internacional señala que la digitalización de los procesos productivos es una vía para mejorar la eficiencia de la producción avícola (Mottet y Tempio, 2017). En particular, la revisión sistemática de Rowe et al. (2019) encontró que el desarrollo de la agricultura de precisión en el sector avícola se ha concentrado en el pollo de engorda y se basa sobre todo en sensores ambientales y portátiles y en cámaras; la revisión más reciente de Brassó et al. (2025) confirma ese panorama y describe las tecnologías para el control ambiental, el análisis de sonido y el monitoreo del peso.")
para("Los trabajos que aplican aprendizaje automático a la mortalidad se apoyan en registros de sensores o de una sola etapa. Alves et al. (2024) entrenaron algoritmos con series de tiempo de comportamiento alimenticio para detectar eventos de mortalidad en pollo de engorda criado en piso, y Pirompud et al. (2024) usaron datos de crianza, captura y transporte para predecir la mortalidad a la llegada a planta con bosques aleatorios, entre cuyas variables más importantes figuraron la mortalidad y el descarte durante la crianza, la densidad de alojamiento, la estación y el peso medio. [[CITA PENDIENTE: agregar referencias sobre analítica en incubación, almacenes de datos agroindustriales y el estado de la digitalización de la avicultura en México]]")
para("Este trabajo se diferencia de ellos en que parte de los registros operativos de crianza en hojas de cálculo reales, los enlaza al lote y al origen del huevo de cada caseta, y en que evalúa los modelos contra los estándares que la empresa utiliza (Ross 308 y FCS).")

# =====================================================================
# CAPÍTULO III
# =====================================================================
chapter("CAPÍTULO III: CONTEXTO METODOLÓGICO")

heading("3.1 Tipo y diseño de la investigación")
para("La investigación es aplicada, de enfoque cuantitativo y alcance descriptivo-predictivo: describe el estado de los datos y el desempeño productivo, y predice la mortalidad y el consumo de alimento en la crianza. El diseño es observacional, por lo que las diferencias entre grupos se interpretan como asociaciones y no como relaciones causales. El marco de trabajo es CRISP-DM (Chapman et al., 2000), con el calendario de la Tabla 1.")
table(1, "Fases de CRISP-DM, objetivos y calendario de la tesis",
      ["Semestre", "Fase CRISP-DM", "Actividades principales", "Objetivo"],
      [["S1 (ago 2026 – ene 2027)", "Comprensión del negocio y de los datos", "Perfilado de fuentes, diccionario de datos, catálogo maestro, ETL inicial, Capítulo I", "1, 2"],
       ["S2 (feb – jul 2027)", "Preparación de los datos; análisis exploratorio", "Modelo dimensional final, carga histórica 2020–2026, EDA y pruebas de H₁b, Capítulos II y III", "2, 3"],
       ["S3 (ago 2027 – ene 2028)", "Modelado y evaluación", "Modelos predictivos (H₁c), evaluación, prototipo del tablero, Capítulo IV", "4, 5"],
       ["S4 (feb – jul 2028)", "Despliegue", "ETL, tablero y alertas en operación (H₁d), validación con GAQ, Capítulo V, defensa", "5"]],
      widths=[3.2, 3.8, 6.6, 1.8])
note("Nota. Calendario propuesto, por confirmar con el director de tesis.")

heading("3.2 Fuentes de datos")
para("Los datos provienen de los registros operativos de GAQ del periodo 2020–2026. La fuente principal es la base de crianza; de incubación solo se usan la recepción y la carga de huevo, para identificar el lote y el origen del pollito. La Tabla 2 resume las fuentes vigentes y su uso en este estudio. Se descartaron DATOS_POLLO_2026.xlsx y la versión anterior de BD_POLLO_2026, que fueron reemplazados.")
table(2, "Fuentes de datos vigentes de GAQ",
      ["Archivo", "Módulo", "Uso en la tesis", "Contenido principal"],
      [["BD_POLLO_2026.xlsx (corte 12 oct 2026)", "Crianza", "Principal", "Registro diario por caseta, encasetado, mortalidad, consumo, venta, origen del huevo, semáforo"],
       ["REPORTE_SEMANA_24_AVES.xlsx", "Crianza", "Complementaria", "Existencia, mortalidad y peso semanal contra estándar por granja"],
       ["INCUBACIÓN_JUNIO.xlsx", "Incubación", "Solo lote y origen del huevo", "Recepción y compra de huevo, cargas de incubadora, nacimientos por lote"],
       ["BSC_PARA_PRESENTACION_INC_SEM_34.xlsx", "Incubación", "Trabajo futuro", "Presupuesto frente a real por lote, mortalidad embrionaria por fase"],
       ["MORTALIDADES_REPROS.xlsx", "Reproductoras", "Trabajo futuro", "Mortalidad diaria por sexo, caseta y edad"],
       ["PRODUCCION_POR_LOTE.xlsx", "Reproductoras", "Trabajo futuro", "Producción de huevo, huevo incubable, consumo y apareamiento por lote"]],
      widths=[5.0, 2.4, 2.8, 5.2])
para("El libro BD_POLLO_2026 es la fuente central de la crianza. Su hoja **BD** (encabezado en la fila 2) contiene el registro diario por caseta, con 24,606 registros del 24 de marzo al 12 de octubre de 2026 y las columnas fecha, granja, caseta, fecha de encasetado, lote, sexo, estirpe, peso del pollito, aves encasetadas, edad, muertes del día, porcentaje de mortalidad del día y del estándar, consumo acumulado y diario, estándar de consumo y venta real. Otras hojas clave son *Encasetado* (465 casetas-sexo, con origen del huevo), *% Caseta* (aves exactas por lote), *Mort Dia* (corte diario y estatus), *Pollito entregado*, *Orden granjas* (capacidad por clima), *KPIs* (tabla de nutrición estándar, días 1 a 67) y *SEMAFORO DE MORTALIDAD*. Las hojas *Existencia*, *CONSUMOS* y *Detalle1–3* son tablas dinámicas derivadas y no se cargan.")

heading("3.3 Proceso ETL")
para("El proceso ETL se implementó en Python con almacenamiento en SQLite, que sirve de prototipo antes de migrar a un gestor de mayor escala. Se compone de módulos de configuración (patrones de nombre por fuente), utilidades, extractores, cargadores, un orquestador y un script de ejecución con opciones para forzar la recarga y omitir la exportación a CSV. El esquema relacional tiene 20 tablas, incluida una bitácora de ejecuciones.")
para("El proceso descubre los archivos semanales por patrón de nombre, calcula su hash MD5 para omitir los que no cambiaron y recarga por completo la fuente que sí cambió. Las reglas de transformación se derivan de los problemas documentados en el diccionario de datos: normalización de nombres de granja (por ejemplo, «Los Mochis» y «Mochis»), conversión de fechas seriales, homologación de sexo, escalas de mortalidad a una sola unidad, y descarte o marcado de valores con error de fórmula y de edades negativas. Cada ejecución se registra, de modo que los problemas detectados queden documentados y no se oculten.")
para("En la versión actual faltan tres elementos: tomar el consumo diario de la hoja BD y no del pivote CONSUMOS (la tabla de consumo diario solo tiene 2 filas), cargar la tabla de lotes de incubación a partir de las hojas de cargas, recepción y compra de huevo, e integrar el catálogo maestro y sus llaves.")

heading("3.4 Modelo de datos y catálogo maestro")
para("El modelo entidad-relación original tiene 15 entidades en tres módulos (reproductoras, incubación y crianza), con la **parvada** como entidad central. Con el enfoque en crianza, el esquema dimensional final prioriza ese módulo y conserva de los demás solo el lote y el origen del huevo; las entidades de reproductoras e incubación quedan disponibles para trabajo futuro. El catálogo maestro asigna llaves únicas y legibles: la parvada se identifica por granja, ciclo y año (por ejemplo, SAN_AGUSTIN-C4-26), la caseta-parvada agrega el número de caseta (SAN_AGUSTIN-C4-26-K3) y los lotes se normalizan desde cadenas de texto libre. Con esas llaves, cada registro diario de crianza se enlaza a su caseta-parvada, y esta a sus lotes de huevo mediante la relación caseta-lote.")

heading("3.5 Análisis exploratorio y contraste de hipótesis")
para("El análisis exploratorio se realizará sobre la base integrada y comprenderá distribuciones de mortalidad y consumo, curvas por edad frente a los estándares, comparativos por granja, estirpe, sexo y origen del huevo, y revisión de valores atípicos. Para contrastar la hipótesis H₁b se usarán, según los supuestos, análisis de varianza o la prueba de Kruskal-Wallis, y chi-cuadrada para variables categóricas, con α = 0.05, acompañadas de medidas de tamaño del efecto y de corrección por comparaciones múltiples.")

heading("3.6 Diseño de los modelos predictivos")
para("La Tabla 3 resume los cuatro modelos predictivos y los dos análisis de apoyo, todos basados en la base diaria de crianza. Los modelos de incubabilidad y de producción de reproductoras planteados en el protocolo quedan como trabajo futuro.")
table(3, "Modelos predictivos y análisis de apoyo",
      ["#", "Modelo", "Qué predice", "Técnicas candidatas"],
      [["P1", "Mortalidad al cierre", "% de mortalidad acumulada de la caseta al cierre, con los primeros 7 a 14 días", "Regresión lineal y regularizada, bosques aleatorios, *gradient boosting*"],
       ["P2", "Caseta en riesgo", "Probabilidad de que la caseta supere el estándar acumulado", "Regresión logística, bosques aleatorios, XGBoost"],
       ["P3", "Mortalidad diaria", "Muertes esperadas por día y caseta", "Modelos lineales generalizados (Poisson, binomial negativa)"],
       ["P4", "Consumo de alimento", "Consumo diario y por fase de alimento", "Regresión y series de tiempo"],
       ["A1", "Detección de anomalías", "Días o casetas fuera de su comportamiento esperado", "Gráficos de control, *Isolation Forest*"],
       ["A2", "Segmentación de casetas", "Grupos de casetas con perfiles similares", "*K-means*, agrupamiento jerárquico"]],
      widths=[1.0, 3.4, 6.0, 5.0])
para("Cada modelo se validará con particiones temporales y se comparará contra la curva estándar como línea base, con error absoluto medio para los modelos de regresión y área bajo la curva ROC para los de clasificación. La interpretabilidad se evaluará con valores SHAP. La conversión alimenticia real y el peso al cierre no se pueden predecir con los datos actuales, porque no se registran pesajes durante el ciclo ni kilos vendidos; si GAQ comparte esos registros, se agregarán como un séptimo modelo.")

heading("3.7 Tablero de control y alertas tempranas")
para("El tablero de control mostrará los indicadores clave de desempeño por granja, parvada y caseta (mortalidad, consumo, ocupación y cumplimiento de entrega de pollito), su comparación con los estándares Ross 308 y FCS, y alertas tempranas derivadas de los modelos P1 a P3 y de gráficos de control. Se desarrollará primero un prototipo en Python (Streamlit u otra herramienta equivalente) alimentado por la base unificada. Para verificar la hipótesis H₁d se compararán, sobre parvadas históricas, el momento en que el tablero emite la alerta con el momento en que el semáforo actual señala la desviación.")

heading("3.8 Alcances y limitaciones")
sub("Alcances")
para("La delimitación del estudio comprende la crianza de pollo de engorda, con la parvada como eje de trazabilidad y el lote y el origen del huevo como variables de entrada; las fuentes de crianza de GAQ y, de incubación, solo la recepción y la carga de huevo; el periodo 2020–2026, con corte de la base de crianza al 12 de octubre de 2026; y los estándares Ross 308 y FCS. Los productos son una base de datos unificada con su catálogo maestro, un proceso ETL documentado y reproducible, el análisis exploratorio con pruebas de hipótesis, los modelos predictivos evaluados y un tablero de control con alertas tempranas validado con datos reales de GAQ.")
sub("Limitaciones")
items([
    "**Calidad de los datos de origen.** Los libros contienen errores de captura que la limpieza trata con reglas documentadas, pero no puede recuperar información que no se registró.",
    "**Variables ausentes.** No hay pesajes durante el ciclo ni kilos vendidos, por lo que no se calculan la conversión alimenticia real ni el peso al cierre, y el análisis de alimento se limita al consumo frente al estándar.",
    "**Unidades por confirmar.** Las columnas de consumo acumulado y diario, el umbral 0.8 de la hoja *Mort Dia* y la columna *Diferencia* del semáforo requieren confirmación de GAQ.",
    "**Trazabilidad incompleta.** 30 de los 61 lotes del catálogo aparecen solo en crianza, por lo que el análisis por origen del huevo tiene cobertura parcial; la trazabilidad hasta la granja reproductora queda fuera del alcance.",
    "**Cobertura temporal desigual.** [[Verificar]] Los registros de 2020 a 2025 pueden no tener la misma estructura ni completitud que los de 2026, lo que limita las comparaciones entre años y la estimación de efectos estacionales.",
    "**Caso único y diseño observacional.** Los resultados corresponden a GAQ y no se generalizan sin más a otras empresas; las diferencias se interpretan como asociaciones y no como causas.",
    "**Despliegue.** El tablero se alimenta de la carga semanal de archivos; no incluye captura en tiempo real ni integración con sistemas de las granjas.",
    "**Dependencia de GAQ.** La validación de lotes, unidades y reglas de negocio depende de la disponibilidad del personal de la empresa.",
])
sub("Exclusiones")
para("El estudio no analiza el desempeño de reproductoras ni de incubación (producción de huevo, incubabilidad, mortalidad embrionaria), que queda como trabajo futuro. Tampoco emite recomendaciones sanitarias, de nutrición ni de manejo veterinario y no sustituye el criterio técnico del personal de GAQ. Los modelos y las alertas son herramientas de apoyo a la decisión y no automatizan decisiones.")

# =====================================================================
# CAPÍTULO IV
# =====================================================================
chapter("CAPÍTULO IV: RESULTADOS Y DISCUSIÓN")

para("Este capítulo presenta los resultados disponibles al corte del 24 de noviembre de 2026, que corresponden a las fases de comprensión de los datos y a los primeros avances de la preparación. Los apartados 4.4 a 4.6 se desarrollarán en los semestres 2 y 3 conforme se completen el análisis exploratorio, el modelado y el tablero.")

heading("4.1 Comprensión de los datos: calidad de las fuentes")
para("El perfilado de las 15 hojas de BD_POLLO_2026 y de las demás fuentes documentó los problemas de la Tabla 4. Cada uno se registró en el diccionario de datos y se traduce en una regla de validación del ETL.")
table(4, "Problemas de calidad detectados en BD_POLLO_2026",
      ["Tipo", "Problema observado"],
      [["Errores de fórmula", "Valores #N/A, #DIV/0! y #REF! en la hoja BD"],
       ["Fechas", "Fechas seriales (número en vez de fecha) y una fecha del año 2029"],
       ["Edad", "Valores de −1 día"],
       ["Categorías", "Sexo capturado como «macho», «M / H» y otras variantes"],
       ["Escalas", "Mortalidad mezclada entre fracción y porcentaje; columna *Diario* de consumo con unidad inconsistente"],
       ["Existencias", "Existencias negativas en casetas finalizadas"],
       ["Tipos de dato", "«Encasetado» es fecha en unas hojas y número de aves en otras"]],
      widths=[3.5, 12.0])

heading("4.2 Integración y trazabilidad")
para("El catálogo maestro construido reúne 31 granjas (con «Los Mochis» y «Mochis» unificadas), 81 parvadas, 465 casetas-parvada, 61 lotes y 1,027 relaciones caseta-lote. Con él, el 100 % de los registros de la hoja BD con fecha queda enlazado a su caseta-parvada. La última prueba del proceso ETL cargó 20 tablas con alrededor de 32 mil filas sin errores.")
para("En relación con la hipótesis H₁ₐ, el objetivo de enlazar al menos 95 % de los registros con su lote y origen del huevo ya se cumple a nivel de caseta. Falta validar los lotes: 30 de los 61 solo aparecen en crianza (por ejemplo, 317–330, 96–99, 176–180, 3, 4 y 42A/B) y no se ha establecido la relación entre lote y granja reproductora. Por tanto, la verificación definitiva de H₁ₐ queda pendiente de la validación con GAQ.")

heading("4.3 Resultados descriptivos preliminares")
para("La Tabla 5 presenta cifras preliminares calculadas con BD_POLLO_2026 antes de la limpieza completa, por lo que deben leerse como una primera aproximación y no como resultados definitivos.")
table(5, "Indicadores preliminares de BD_POLLO_2026 (datos sin limpiar)",
      ["Indicador", "Valor", "Base de cálculo"],
      [["Mortalidad acumulada promedio", "11.7 % (mediana 10.7 %; p10–p90: 6.3–19.4 %)", "Hoja *Mort Dia*, 319 casetas finalizadas"],
       ["Mortalidad en la primera semana", "1.6 %", "Suma de muertes de los días 0–7 entre aves encasetadas, 466 granja-caseta"],
       ["Días sobre el estándar diario de mortalidad", "31 %", "% de mortalidad del día mayor que el del estándar, 24,147 días"],
       ["Consumo real respecto del estándar", "0.89 veces", "Mediana de Diario/Std con Diario entre 0 y 1, 22,219 días"],
       ["Edad promedio a la venta", "56.6 días", "Casetas con venta real mayor que 0, 344 casetas"]],
      widths=[4.8, 5.2, 5.5])
para("La mortalidad acumulada promedio de las casetas finalizadas (11.7 %) es cercana al estándar de 12.7 % al día 67, aunque la comparación directa no es válida porque la edad promedio a la venta es de 56.6 días y no de 67. La dispersión es amplia (p10–p90 de 6.3 % a 19.4 %), lo que indica diferencias importantes entre casetas que el análisis posterior debe explicar. En casi un tercio de los días (31 %) la mortalidad diaria supera la del estándar, lo que respalda la utilidad de un indicador de riesgo basado en la trayectoria y no solo en el valor del día. La razón de consumo de 0.89 respecto del estándar depende de las unidades de la columna *Diario*, que aún no están confirmadas, y no debe interpretarse como un consumo inferior al esperado.")
para("Con este archivo no se puede calcular la conversión alimenticia real ni el peso al cierre, por las razones descritas en el apartado 3.8.")

heading("4.4 Análisis exploratorio y contraste de H₁b")
para("[[Pendiente — Semestre 2. Incluir distribuciones, curvas por edad, comparativos por granja, estirpe y origen, y resultados de las pruebas de hipótesis con tamaños del efecto.]]")
heading("4.5 Desempeño de los modelos predictivos")
para("[[Pendiente — Semestre 3. Incluir el desempeño de P1 a P4, A1 y A2 contra la línea base, la interpretabilidad y la verificación de H₁c.]]")
heading("4.6 Tablero de control y validación de alertas")
para("[[Pendiente — Semestres 3 y 4. Incluir el diseño del tablero, la validación con parvadas históricas y reales, y la verificación de H₁d.]]")
heading("4.7 Discusión")
para("[[Pendiente. Interpretar los resultados frente a la literatura y a los estándares Ross 308 y FCS, y discutir las implicaciones para la toma de decisiones en GAQ.]]")

# =====================================================================
# CAPÍTULO V
# =====================================================================
chapter("CAPÍTULO V: CONCLUSIONES Y TRABAJO FUTURO")

heading("5.1 Conclusiones")
para("[[Borrador preliminar al cierre del Semestre 1; se reescribirá con los resultados finales.]]")
para("Con los avances del primer semestre se puede concluir lo siguiente. Primero, los datos operativos de GAQ son suficientes en volumen para un análisis integrado, pero su estructura actual (libros independientes, sin llaves comunes y con errores de captura) impide la trazabilidad y obliga a un trabajo previo de limpieza. Segundo, un catálogo maestro de granjas, parvadas, casetas y lotes, junto con un proceso ETL repetible, permite enlazar todos los registros diarios de 2026 a su caseta-parvada, lo que satisface a nivel de caseta el criterio de la hipótesis H₁ₐ. Tercero, las cifras preliminares muestran una dispersión amplia de la mortalidad entre casetas y una proporción relevante de días sobre el estándar, lo que justifica construir modelos de riesgo y alertas tempranas. Cuarto, la ausencia de pesajes y de kilos vendidos limita el análisis de conversión alimenticia y constituye el principal vacío de información por resolver con GAQ.")
para("[[Pendiente: respuesta a las preguntas de investigación, verificación de H₁b, H₁c y H₁d, y conclusiones sobre el aporte del modelo a la toma de decisiones.]]")

heading("5.2 Trabajo futuro")
items([
    "Extender el modelo a reproductoras e incubación: modelos de incubabilidad y de producción de reproductoras, y trazabilidad del lote hasta la granja reproductora.",
    "Incorporar pesajes durante el ciclo y kilos vendidos para calcular la conversión alimenticia real y el peso al cierre, y agregar el séptimo modelo predictivo.",
    "Migrar el repositorio de SQLite a un gestor como PostgreSQL y automatizar la ejecución semanal del proceso ETL.",
    "Evaluar un formulario de captura directa a la base de datos (por ejemplo, Streamlit para un prototipo y Django para producción), según las plataformas que use GAQ y la conectividad en las granjas.",
    "Ampliar el modelo con datos de sanidad, clima y manejo de las casetas para mejorar la predicción de la mortalidad.",
    "Replicar el modelo en otras empresas avícolas para evaluar su generalización.",
])

# =====================================================================
# REFERENCIAS
# =====================================================================
chapter("REFERENCIAS")
refs = [
    "Alves, A. A. C., Fernandes, A. F. A., Breen, V., Hawken, R., y Rosa, G. J. M. (2024). Monitoring mortality events in floor-raised broilers using machine learning algorithms trained with feeding behavior time-series data. *Computers and Electronics in Agriculture, 224*, Artículo 109124. https://doi.org/10.1016/j.compag.2024.109124",
    "Aviagen. (2022). *Ross 308 / Ross 308 FF broiler: Performance objectives*. Aviagen Group. https://aa-na.aviagen.com/assets/Tech_Center/Ross_Broiler/RossxRoss308-BroilerPerformanceObjectives2022-EN.pdf",
    "Brassó, L. D., Komlósi, I., y Várszegi, Z. (2025). Modern technologies for improving broiler production and welfare: A review. *Animals, 15*(4), Artículo 493. https://doi.org/10.3390/ani15040493",
    "Breiman, L. (2001). Random forests. *Machine Learning, 45*(1), 5–32. https://doi.org/10.1023/A:1010933404324",
    "Chandola, V., Banerjee, A., y Kumar, V. (2009). Anomaly detection: A survey. *ACM Computing Surveys, 41*(3), Artículo 15. https://doi.org/10.1145/1541880.1541882",
    "Chapman, P., Clinton, J., Kerber, R., Khabaza, T., Reinartz, T., Shearer, C., y Wirth, R. (2000). *CRISP-DM 1.0: Step-by-step data mining guide*. SPSS Inc.",
    "Chen, T., y Guestrin, C. (2016). XGBoost: A scalable tree boosting system. En *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining* (pp. 785–794). ACM. https://doi.org/10.1145/2939672.2939785",
    "Cox, D. R. (1972). Regression models and life-tables. *Journal of the Royal Statistical Society: Series B, 34*(2), 187–220. https://doi.org/10.1111/j.2517-6161.1972.tb00899.x",
    "Few, S. (2006). *Information dashboard design: The effective visual communication of data*. O'Reilly Media.",
    "Hyndman, R. J., y Athanasopoulos, G. (2021). *Forecasting: Principles and practice* (3.ª ed.). OTexts. https://otexts.com/fpp3/",
    "James, G., Witten, D., Hastie, T., y Tibshirani, R. (2021). *An introduction to statistical learning with applications in R* (2.ª ed.). Springer. https://doi.org/10.1007/978-1-0716-1418-1",
    "Kaplan, E. L., y Meier, P. (1958). Nonparametric estimation from incomplete observations. *Journal of the American Statistical Association, 53*(282), 457–481. https://doi.org/10.1080/01621459.1958.10501452",
    "Kimball, R., y Ross, M. (2013). *The data warehouse toolkit: The definitive guide to dimensional modeling* (3.ª ed.). Wiley.",
    "Kruskal, W. H., y Wallis, W. A. (1952). Use of ranks in one-criterion variance analysis. *Journal of the American Statistical Association, 47*(260), 583–621. https://doi.org/10.1080/01621459.1952.10483441",
    "Leeson, S., y Summers, J. D. (2010). *Broiler breeder production*. Nottingham University Press.",
    "Liu, F. T., Ting, K. M., y Zhou, Z.-H. (2008). Isolation forest. En *2008 Eighth IEEE International Conference on Data Mining* (pp. 413–422). IEEE. https://doi.org/10.1109/ICDM.2008.17",
    "Lundberg, S. M., y Lee, S.-I. (2017). A unified approach to interpreting model predictions. En *Advances in Neural Information Processing Systems 30* (pp. 4765–4774). https://arxiv.org/abs/1705.07874",
    "McCullagh, P., y Nelder, J. A. (1989). *Generalized linear models* (2.ª ed.). Chapman & Hall.",
    "Montgomery, D. C. (2019). *Introduction to statistical quality control* (8.ª ed.). Wiley.",
    "Mottet, A., y Tempio, G. (2017). Global poultry production: Current state and future outlook and challenges. *World's Poultry Science Journal, 73*(2), 245–256. https://doi.org/10.1017/S0043933917000071",
    "Pirompud, P., Sivapirunthep, P., Punyapornwithaya, V., y Chaosap, C. (2024). Application of machine learning algorithms to predict dead on arrival of broiler chickens raised without antibiotic program. *Poultry Science, 103*(4), Artículo 103504. https://doi.org/10.1016/j.psj.2024.103504",
    "Provost, F., y Fawcett, T. (2013). *Data science for business: What you need to know about data mining and data-analytic thinking*. O'Reilly Media.",
    "Rowe, E., Dawkins, M. S., y Gebhardt-Henrich, S. G. (2019). A systematic review of precision livestock farming in the poultry sector: Is technology focussed on improving bird welfare? *Animals, 9*(9), Artículo 614. https://doi.org/10.3390/ani9090614",
    "Tukey, J. W. (1977). *Exploratory data analysis*. Addison-Wesley.",
    "Wang, R. Y., y Strong, D. M. (1996). Beyond accuracy: What data quality means to data consumers. *Journal of Management Information Systems, 12*(4), 5–33. https://doi.org/10.1080/07421222.1996.11518099",
]
for r in refs:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Twips(708)
    p.paragraph_format.first_line_indent = Twips(-708)
    add_runs(p, r)
    spacing(p, 2.0)

doc.save(OUT)
print("OK", OUT)
