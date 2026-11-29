"""
extractors.py
Un extractor por archivo fuente. Cada función recibe la ruta del .xlsx y
devuelve un diccionario {nombre_tabla: [tuplas_de_datos]} listo para cargar.

La lógica de parseo (qué fila es encabezado, qué columnas leer) está atada
a la ESTRUCTURA de cada reporte, no a la fecha/semana del archivo — por eso
sigue funcionando semana tras semana aunque cambien los datos.

Si GAQ llegara a cambiar la estructura de un reporte (agrega/quita columnas,
mueve el encabezado de fila), el extractor correspondiente es el único lugar
que hay que tocar.
"""

import re
import openpyxl
from utils import safe, g


# ─────────────────────────── bd_pollo (crianza) ───────────────────────────

def extract_bd_pollo(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}

    # PARVADA (hoja Encasetado)
    ws = wb["Encasetado"]
    rows = [r for r in ws.iter_rows(values_only=True) if any(c is not None for c in r)]
    parvada = []
    for r in rows[2:]:
        if r[1] and r[3]:
            parvada.append((safe(r[1]), safe(r[2]), safe(r[3]), safe(r[4]), safe(r[5]),
                             safe(r[6]), safe(r[7]), safe(r[8]), safe(r[9])))
    out["parvada"] = parvada

    # KPI_DIARIO_STD (hoja KPIs)
    ws = wb["KPIs"]
    kpis = []
    for r in list(ws.iter_rows(values_only=True))[5:]:
        if isinstance(g(r, 1), (int, float)):
            kpis.append((safe(r[1]), safe(r[2]), safe(r[3]), safe(r[4]), safe(r[5]),
                         safe(r[6]), safe(r[7]), safe(r[8]), safe(r[9]), safe(r[10])))
    out["kpi_diario_std"] = kpis

    # BSC_SEMANAL (hoja BD)
    ws = wb["BD"]
    bsc = []
    for r in list(ws.iter_rows(values_only=True))[2:]:
        if g(r, 0) and g(r, 1):
            bsc.append(tuple(safe(g(r, i)) for i in range(16)))
    out["bsc_semanal"] = bsc

    # SEMAFORO_MORTALIDAD
    ws = wb["SEMAFORO DE MORTALIDAD"]
    sem = []
    for r in list(ws.iter_rows(values_only=True))[1:]:
        if g(r, 0) and g(r, 1):
            sem.append((safe(r[0]), safe(r[1]), safe(r[2]), safe(r[3]), safe(r[4]),
                        safe(r[5]), safe(g(r, 7)), safe(g(r, 8))))
    out["semaforo_mortalidad"] = sem

    # ORIGEN_HUEVO_CASETA (hoja % Caseta) — opcional, solo si existe
    if "% Caseta" in wb.sheetnames:
        ws = wb["% Caseta"]
        oc = []
        for r in list(ws.iter_rows(values_only=True))[2:]:
            if g(r, 1) and g(r, 3):
                oc.append(tuple(safe(g(r, i)) for i in range(1, 12)))
        out["origen_huevo_caseta"] = oc

    # CONSUMO_DIARIO (hoja CONSUMOS, pivot fecha x granja) — opcional
    if "CONSUMOS" in wb.sheetnames:
        ws = wb["CONSUMOS"]
        rows = list(ws.iter_rows(values_only=True))
        cons = []
        if len(rows) > 3:
            dates = rows[3][1:-1]
            for r in rows[4:]:
                if g(r, 0) and r[0] != "Total general":
                    for i, d in enumerate(dates):
                        val = g(r, 1 + i)
                        if val is not None:
                            cons.append((safe(r[0]), safe(d), safe(val)))
        out["consumo_diario"] = cons

    # MORTALIDAD_DIARIA_CASETA (hoja Mort Dia) — opcional
    if "Mort Dia" in wb.sheetnames:
        ws = wb["Mort Dia"]
        md = []
        for r in list(ws.iter_rows(values_only=True))[4:]:
            if g(r, 2) and g(r, 4):
                md.append((safe(r[2]), safe(r[3]), safe(r[4]), safe(r[5]), safe(r[6]),
                           safe(r[7]), safe(r[8]), safe(r[9]), safe(r[10]), safe(r[11])))
        out["mortalidad_diaria_caseta"] = md

    wb.close()
    return out


# ─────────────────────────── incubacion_junio ───────────────────────────

def extract_incubacion(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}

    # LINEA_INCUBADORA y PROVEEDOR_HUEVO se derivan de CARGAS + RECEPCION
    lineas, proveedores = set(), set()

    if "CARGAS" in wb.sheetnames:
        ws = wb["CARGAS"]
        for r in list(ws.iter_rows(values_only=True))[4:]:
            if g(r, 1):
                lineas.add(str(safe(g(r, 1))))

    if "RECEPCION DE HUEVO " in wb.sheetnames:
        ws = wb["RECEPCION DE HUEVO "]
        rows = list(ws.iter_rows(values_only=True))
        header = rows[2] if len(rows) > 2 else []
        for h in header[2:]:
            if h:
                proveedores.add(str(safe(h)))

    out["linea_incubadora"] = [(l, None) for l in sorted(lineas) if l and l != "None"]
    out["proveedor_huevo"] = [(p, None) for p in sorted(proveedores) if p and p != "None"]

    wb.close()
    return out


# ─────────────────────────── mortalidades_repros ───────────────────────────

def extract_mortalidades_repros(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}

    granjas = {}      # nombre -> True
    lotes = {}        # (granja, sexo) -> (aves_encasetadas, std_mortalidad)
    mort_diaria = []  # (granja, sexo, fecha, edad, total_mort, pct_real, mort_std)

    ws = wb["Diario"]
    rows = list(ws.iter_rows(values_only=True))
    last_granja, last_fecha, last_edad = None, None, None
    for r in rows[3:]:
        if g(r, 1):
            last_granja = safe(r[1])
        if g(r, 2):
            last_fecha = safe(r[2])
        if g(r, 3):
            last_edad = safe(r[3])
        if g(r, 4):
            sexo = safe(r[4])
            aves = safe(r[5])
            total = safe(g(r, 12))
            pct = safe(g(r, 13))
            std = safe(g(r, 14))
            if last_granja:
                granjas[last_granja] = True
                key = (last_granja, sexo)
                if key not in lotes:
                    lotes[key] = (aves, std)
                mort_diaria.append((last_granja, sexo, last_fecha, last_edad, total, pct, std))

    out["_granjas"] = sorted(granjas.keys())
    out["_lotes"] = lotes           # dict, se resuelve en el loader contra IDs reales
    out["_mort_diaria"] = mort_diaria
    wb.close()
    return out


# ─────────────────────────── produccion_por_lote ───────────────────────────

FARM_SHEETS_HINT = ["BANAMICHI", "OPODEPE", "SINOQUIPE", "QUEROBABI"]


def extract_produccion_por_lote(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out_rows = []  # (granja_sheet, fecha, existencia_h, existencia_m, %prod, %incub, incub, comerc, desecho, g_h, g_m, mort_h, mort_m, %aparea)

    for sh in wb.sheetnames:
        if not any(h in sh.upper() for h in FARM_SHEETS_HINT):
            continue
        ws = wb[sh]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[5:]:
            fecha = g(r, 1)
            if fecha is not None and hasattr(fecha, "strftime"):
                out_rows.append((
                    sh, safe(fecha), safe(g(r, 3)), safe(g(r, 4)), safe(g(r, 5)),
                    safe(g(r, 6)), safe(g(r, 7)), safe(g(r, 8)), safe(g(r, 9)),
                    safe(g(r, 10)), safe(g(r, 11)), safe(g(r, 12)), safe(g(r, 13)), safe(g(r, 14)),
                ))
    wb.close()
    return {"_produccion_diaria": out_rows}


# ─────────────────────────── bsc_presentacion ───────────────────────────

def extract_bsc_presentacion(path):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {"mortalidad_embrionaria_lote": [], "inventario_semanal_cajas": [], "presupuesto_repro_incub": []}

    # Mortalidad embrionaria por lote (hojas EMBRIO NN)
    embrio_sheets = [s for s in wb.sheetnames if s.strip().upper().startswith("EMBRIO")]
    for sh in embrio_sheets:
        m = re.search(r"(\d+)", sh)
        semana = int(m.group(1)) if m else None
        ws = wb[sh]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[3:]:
            v0 = g(r, 0)
            if isinstance(v0, str) and any(k in v0.upper() for k in
                                            ["LOTE", "QUEROBABI", "BANAMICHI", "SINOQUIPE", "OPODEPE"]):
                out["mortalidad_embrionaria_lote"].append((
                    None,  # id_lote se resuelve por nombre en el loader (mejor esfuerzo)
                    semana, safe(g(r, 4)), safe(g(r, 5)), safe(g(r, 6)), safe(g(r, 8)),
                    safe(g(r, 10)), safe(g(r, 12)), safe(g(r, 14)), safe(g(r, 16)),
                    safe(g(r, 18)), safe(g(r, 20)), safe(g(r, 21)),
                ))

    # Inventario semanal de cajas de huevo (hojas SEMANA NN)
    semana_sheets = [s for s in wb.sheetnames if s.strip().upper().startswith("SEMANA")]
    for sh in semana_sheets:
        ws = wb[sh]
        rows = list(ws.iter_rows(values_only=True))
        if len(rows) < 9:
            continue
        lote_header = rows[6]
        edad_row = rows[8]
        m = re.search(r"(\d+)", sh)
        semana = int(m.group(1)) if m else None
        for i in range(3, len(lote_header), 3):
            lote_name = g(lote_header, i)
            if lote_name:
                out["inventario_semanal_cajas"].append((
                    None, semana, safe(g(edad_row, i)), safe(g(edad_row, i + 1)), safe(g(edad_row, i + 2)),
                ))

    # Presupuesto conjunto reproductoras + incubación
    if "PRESUPUESTO REPRO E INCUB" in wb.sheetnames:
        ws = wb["PRESUPUESTO REPRO E INCUB"]
        rows = list(ws.iter_rows(values_only=True))
        for r in rows[7:]:
            if isinstance(g(r, 1), (int, float)):
                out["presupuesto_repro_incub"].append((
                    safe(g(r, 1)), safe(g(r, 3)), safe(g(r, 4)), safe(g(r, 5)),
                    safe(g(r, 6)), safe(g(r, 9)), safe(g(r, 11)), safe(g(r, 13)),
                ))

    wb.close()
    return out
