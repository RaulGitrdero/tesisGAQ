"""Catálogo maestro GAQ: granjas, parvadas (granja-ciclo), casetas-parvada y lotes, con llaves hacia BD.

Uso (requiere pandas, numpy y openpyxl; NO es dependencia del ETL):
    py tools/build_catalogo.py <BD_POLLO.xlsx> <salida_catalogo.xlsx> <dir_csv_incubacion> [dir_salida_csv]

    dir_csv_incubacion : carpeta con RECEPCION_HUEVO.csv y CARGAS_INCUBACION.csv
    dir_salida_csv     : opcional; por defecto <proyecto>/data/catalogo (donde lo lee el ETL)
"""
import sys, re, unicodedata, warnings, pandas as pd, numpy as np
from pathlib import Path
warnings.filterwarnings("ignore")
XLSX = sys.argv[1]; OUT = sys.argv[2]; CSV_DIR = sys.argv[3]
OUT_CSV = Path(sys.argv[4]) if len(sys.argv) > 4 else Path(__file__).resolve().parent.parent / "data" / "catalogo"
OUT_CSV.mkdir(parents=True, exist_ok=True)
def strip_acc(s): return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
def clean(s): return re.sub(r'\s+', ' ', str(s)).strip()
def clave(s): return re.sub(r'[^A-Z0-9]+', '_', strip_acc(clean(s)).upper()).strip('_')
GC = re.compile(r'^(.*?)\s*-\s*(\d+)\s*/\s*(\d{2})$')
def parse_gc(s):
    m = GC.match(clean(s));  
    return (clean(m.group(1)), int(m.group(2)), 2000+int(m.group(3))) if m else (None, None, None)
def norm_kz(k):
    m = re.search(r'(\d+)', str(k)); return f"Kz {int(m.group(1))}" if m else None
def norm_sexo(s):
    s = clean(s).lower()
    return 'Macho' if s == 'macho' else 'Hembra' if s == 'hembra' else 'Mixto' if s.startswith('m /') or s == 'mixto' else None

enc = pd.read_excel(XLSX, sheet_name="Encasetado", header=1).iloc[:, 1:]
enc.columns = ['granja_raw','kz_raw','fecha_encasetado','lote_raw','sexo_raw','estirpe','peso_inicial_g','aves_encasetadas','origen_huevo']
cas = pd.read_excel(XLSX, sheet_name="% Caseta", header=1).iloc[:, 1:]
cas.columns = ['granja_raw','kz_raw','fecha_encasetado','lote_raw','sexo_raw','estirpe','peso_inicial_g','aves_lote','origen_huevo','aves_recibidas_granja','pct_lote_granja']
mort = pd.read_excel(XLSX, sheet_name="Mort Dia", header=3)
pol = pd.read_excel(XLSX, sheet_name="Pollito entregado", header=0).iloc[:, :5]
pol.columns = ['granja_raw','aves_plan','aves_recibidas','diferencia','pct']
orden = pd.read_excel(XLSX, sheet_name="Orden granjas", header=0).iloc[:, :6]
orden.columns = ['orden','granja','casetas','cap_frio','cap_templado','cap_calor']
bd = pd.read_excel(XLSX, sheet_name="BD", header=1, usecols="A:S"); bd = bd[bd.Granja.notna() & bd.Fecha.notna()].copy()  # 2 filas con solo nombre de granja se excluyen

def add_keys(d, gcol='granja_raw', kcol='kz_raw'):
    p = d[gcol].map(parse_gc); d['granja'] = [x[0] for x in p]; d['ciclo'] = [x[1] for x in p]; d['anio'] = [x[2] for x in p]
    d['granja_clave'] = d.granja.map(lambda s: clave(s) if s else None)
    d['parvada_codigo'] = [f"{g}-C{c}-{str(a)[2:]}" if g else None for g, c, a in zip(d.granja_clave, d.ciclo, d.anio)]
    if kcol: d['caseta'] = d[kcol].map(norm_kz); d['caseta_codigo'] = d.parvada_codigo + '-K' + d.caseta.str.extract(r'(\d+)')[0]
    return d
enc = add_keys(enc); cas = add_keys(cas); mort = add_keys(mort.rename(columns={'Granja':'granja_raw','Kz':'kz_raw'}))
pol = add_keys(pol, kcol=None); bd = add_keys(bd.rename(columns={'Granja':'granja_raw','Caseta':'kz_raw'}))
enc['sexo'] = enc.sexo_raw.map(norm_sexo)

# ---------- cat_granja ----------
orden = orden[orden.granja.notna()].copy()
ALIAS = {'LOS_MOCHIS':'MOCHIS'}  # mismo sitio con distinto nombre entre hojas
orden['granja_clave'] = orden.granja.map(clave).replace(ALIAS)
gr = pd.concat([enc[['granja','granja_clave']], bd[['granja','granja_clave']], pol[['granja','granja_clave']]]).dropna().drop_duplicates('granja_clave')
gr = gr.merge(orden[['granja_clave','orden','casetas','cap_frio','cap_templado','cap_calor']], on='granja_clave', how='outer', indicator=True)
gr['granja'] = gr.granja.fillna(orden.set_index('granja_clave').granja.str.title().reindex(gr.granja_clave).reset_index(drop=True))
gr['en_orden_granjas'] = gr._merge != 'left_only'; gr['en_operacion_2026'] = gr._merge != 'right_only'
gr = gr.drop(columns='_merge').sort_values('granja_clave').reset_index(drop=True)
gr.insert(0, 'id_granja', range(1, len(gr)+1))
gr = gr.rename(columns={'granja':'nombre','casetas':'num_casetas_catalogo'})

# ---------- cat_parvada (granja-ciclo) ----------
pv = enc.groupby(['parvada_codigo','granja_clave','ciclo','anio']).agg(
    fecha_primer_encasetado=('fecha_encasetado','min'), fecha_ultimo_encasetado=('fecha_encasetado','max'),
    num_casetas=('caseta','nunique'), aves_encasetadas=('aves_encasetadas','sum')).reset_index()
b = bd.groupby('parvada_codigo').agg(fecha_primer_registro=('Fecha','min'), fecha_ultimo_registro=('Fecha','max'), registros_bd=('Fecha','size')).reset_index()
pv = pv.merge(b, on='parvada_codigo', how='left')
p = pol.dropna(subset=['parvada_codigo']).drop_duplicates('parvada_codigo')[['parvada_codigo','aves_plan','aves_recibidas','diferencia']]
pv = pv.merge(p, on='parvada_codigo', how='left')
st = mort.groupby('parvada_codigo').Estatus.agg(lambda s: 'Activa' if (s=='Activa').any() else 'Finalizada').rename('estatus').reset_index()
pv = pv.merge(st, on='parvada_codigo', how='left').merge(gr[['id_granja','granja_clave','nombre']], on='granja_clave', how='left')
pv = pv.sort_values(['anio','ciclo','granja_clave']).reset_index(drop=True); pv.insert(0, 'id_parvada', range(1, len(pv)+1))
pv = pv[['id_parvada','parvada_codigo','id_granja','nombre','ciclo','anio','fecha_primer_encasetado','fecha_ultimo_encasetado','num_casetas','aves_encasetadas','aves_plan','aves_recibidas','diferencia','fecha_primer_registro','fecha_ultimo_registro','registros_bd','estatus']].rename(columns={'nombre':'granja'})

# ---------- cat_caseta_parvada ----------
cp = enc.copy()
m = mort.drop_duplicates('caseta_codigo').set_index('caseta_codigo')
cp['estatus'] = cp.caseta_codigo.map(m.Estatus); cp['mort_acum_pct'] = cp.caseta_codigo.map(m['% Mort']); cp['existencia'] = cp.caseta_codigo.map(m.Existencia)
bb = bd.groupby('caseta_codigo').agg(fecha_primer_registro=('Fecha','min'), fecha_ultimo_registro=('Fecha','max'), registros_bd=('Fecha','size')).reset_index()
cp = cp.merge(bb, on='caseta_codigo', how='left').merge(pv[['parvada_codigo','id_parvada']], on='parvada_codigo', how='left')
cp = cp.sort_values(['id_parvada','caseta_codigo']).reset_index(drop=True); cp.insert(0,'id_caseta_parvada', range(1, len(cp)+1))
cp = cp[['id_caseta_parvada','caseta_codigo','id_parvada','parvada_codigo','caseta','sexo','estirpe','fecha_encasetado','peso_inicial_g','aves_encasetadas','origen_huevo','lote_raw','estatus','mort_acum_pct','existencia','fecha_primer_registro','fecha_ultimo_registro','registros_bd']]
dup = cp.caseta_codigo.duplicated().sum()

# ---------- cat_lote ----------
rec = pd.read_csv(f'{CSV_DIR}/RECEPCION_HUEVO.csv', on_bad_lines='skip'); rec['fecha'] = pd.to_datetime(rec.fecha, errors='coerce'); rec = rec[rec.fecha.notna()]
def lote_code(c):
    c = strip_acc(str(c)).upper(); c = re.sub(r'^LOTE[\s-]*','',c); return re.sub(r'[\s-]+','',c)
skip = {'FECHA','POSTURA','TOTAL','FARIA','PLURITON','REMISIONES'}
lcols = [c for c in rec.columns if c.upper() not in skip and not c.startswith('Unnamed')]
rows = []
for c in lcols:
    s = pd.to_numeric(rec[c], errors='coerce'); mk = s.notna() & (s > 0)
    if mk.any(): rows.append(dict(lote_codigo=lote_code(c), columna_recepcion=c, huevos_recibidos=int(s[mk].sum()), primera_recepcion=rec.loc[mk,'fecha'].min(), ultima_recepcion=rec.loc[mk,'fecha'].max()))
ll = pd.DataFrame(rows)
ll['tipo'] = np.where(ll.lote_codigo.str.match(r'^\d'), 'lote reproductoras (GAQ)', 'proveedor externo')
car = pd.read_csv(f'{CSV_DIR}/CARGAS_INCUBACION.csv'); car = car[pd.to_numeric(car.lote, errors='coerce').notna()].copy(); car['huevos_cargados'] = pd.to_numeric(car.huevos_cargados, errors='coerce'); car['fecha_carga'] = pd.to_datetime(car.fecha_carga, errors='coerce')
car['lote_codigo'] = car.lote.map(lambda x: str(int(float(x)))); cg = car.groupby('lote_codigo').agg(huevos_cargados=('huevos_cargados','sum'), primera_carga=('fecha_carga','min'), ultima_carga=('fecha_carga','max')).reset_index()
ll = ll.merge(cg, on='lote_codigo', how='left')

def tokens(s):
    s = clean(s).upper()
    return re.findall(r'\d+[A-Z]?(?![A-Z])', s) if s and s != 'NAN' else []
bridge = []
cas_ok = cas.dropna(subset=['caseta_codigo']).copy()
cas_ok['sexo'] = cas_ok.sexo_raw.map(norm_sexo)
orig_map = enc.set_index('caseta_codigo').origen_huevo.to_dict()
for _, r in cas_ok.iterrows():   # % Caseta: un lote por fila con aves exactas (ciclos recientes)
    toks = [str(int(r.lote_raw))] if isinstance(r.lote_raw,(int,float)) else (tokens(r.lote_raw) or [lote_code(r.lote_raw)])
    for cod in toks:
        bridge.append(dict(caseta_codigo=r.caseta_codigo, lote_codigo=cod, aves_lote=r.aves_lote/len(toks), origen_huevo=r.origen_huevo, fuente='% Caseta', ponderacion='exacta' if len(toks)==1 else 'dividida en partes iguales'))
in_cas = {b['caseta_codigo'] for b in bridge}
for _, r in enc.iterrows():      # resto: parseo de la cadena de lotes, sin ponderación
    if r.caseta_codigo in in_cas: continue
    for t in dict.fromkeys(tokens(r.lote_raw)):
        bridge.append(dict(caseta_codigo=r.caseta_codigo, lote_codigo=t, aves_lote=np.nan, origen_huevo=r.origen_huevo, fuente='Encasetado.Lote (parseado)', ponderacion='sin ponderar'))
br = pd.DataFrame(bridge).drop_duplicates(['caseta_codigo','lote_codigo'])
known = set(ll.lote_codigo)
br['lote_conocido'] = br.lote_codigo.isin(known)
lc = br.groupby('lote_codigo').agg(casetas=('caseta_codigo','nunique'), aves_exactas=('aves_lote', lambda x: x.sum(min_count=1)),
        origen_huevo=('origen_huevo', lambda s: '/'.join(sorted({p.strip() for x in s.dropna() for p in str(x).split('/')})))).reset_index()
lote = ll.merge(lc, on='lote_codigo', how='outer')
EXT = ('ALPERA','NERIA','SUAMY')
lote['tipo'] = lote.tipo.fillna(pd.Series(np.where(lote.origen_huevo.fillna('').map(lambda o: bool(o) and set(o.split('/')) <= set(EXT)), 'lote proveedor externo (inferido por origen)', 'por validar (solo aparece en crianza)'), index=lote.index))
lote['estado_validacion'] = np.where(lote.huevos_recibidos.notna() & lote.casetas.notna(), 'ok: recepción + crianza',
                              np.where(lote.huevos_recibidos.notna(), 'solo recepción (sin crianza en 2026)', 'solo crianza: validar con GAQ'))
lote = lote.sort_values('lote_codigo', key=lambda s: s.str.extract(r'(\d+)')[0].astype(float)).reset_index(drop=True); lote.insert(0,'id_lote', range(1,len(lote)+1))
br = br.merge(cp[['caseta_codigo','id_caseta_parvada']], on='caseta_codigo').merge(lote[['lote_codigo','id_lote']], on='lote_codigo')
br.insert(0,'id_puente', range(1,len(br)+1)); br = br[['id_puente','id_caseta_parvada','caseta_codigo','id_lote','lote_codigo','aves_lote','origen_huevo','fuente','ponderacion','lote_conocido']]

# ---------- llaves en BD ----------
bk = cp.set_index('caseta_codigo').id_caseta_parvada
bd['id_caseta_parvada'] = bd.caseta_codigo.map(bk)
bd = bd.merge(pv[['parvada_codigo','id_parvada']], on='parvada_codigo', how='left')
sin = bd[bd.id_caseta_parvada.isna()]
cov = pd.DataFrame([
 ['Registros BD', len(bd)], ['Con id_caseta_parvada', int(bd.id_caseta_parvada.notna().sum())], ['Cobertura %', round(100*bd.id_caseta_parvada.notna().mean(),2)],
 ['Combinaciones granja-ciclo/caseta sin match', sin.caseta_codigo.nunique()], ['Registros BD sin match', len(sin)],
 ['Casetas del catálogo sin registros en BD', int(cp.registros_bd.isna().sum())],
 ['Casetas del catálogo', len(cp)], ['Parvadas (granja-ciclo)', len(pv)], ['Granjas', len(gr)], ['Lotes', len(lote)], ['Filas puente caseta-lote', len(br)],
 ['caseta_codigo duplicados', int(dup)]], columns=['Indicador','Valor'])
sinlist = sin.groupby(['caseta_codigo','granja_raw','kz_raw']).size().reset_index(name='registros_bd')
bdk = bd[['Fecha','id_parvada','id_caseta_parvada','caseta_codigo','granja_raw','kz_raw','Sexo','Cantidad','% Mort día','Acumulado','Diario','Venta real']]

with pd.ExcelWriter(OUT, engine='openpyxl', datetime_format='yyyy-mm-dd') as w:
    pd.DataFrame({'Hoja':['cat_granja','cat_parvada','cat_caseta_parvada','cat_lote','puente_caseta_lote','cobertura_llaves','sin_match_bd'],
      'Descripción':['Granjas normalizadas (sin ciclo/año) + capacidad de Orden granjas','Parvada = granja + ciclo + año (ej. SAN_AGUSTIN-C4-26)','Grano de Encasetado: caseta dentro de una parvada (ej. SAN_AGUSTIN-C4-26-K3)','Lotes de reproductoras / proveedores externos, desde Recepción de huevo y crianza','Relación N:M caseta-parvada ↔ lote (exacta en % Caseta; parseada en el resto)','Cobertura de las llaves sobre BD','Registros de BD cuya caseta no existe en Encasetado']}).to_excel(w,sheet_name='README',index=False)
    for n,d in [('cat_granja',gr),('cat_parvada',pv),('cat_caseta_parvada',cp),('cat_lote',lote),('puente_caseta_lote',br),('cobertura_llaves',cov),('sin_match_bd',sinlist)]: d.to_excel(w,sheet_name=n,index=False)
for n,d in [('cat_granja',gr),('cat_parvada',pv),('cat_caseta_parvada',cp),('cat_lote',lote),('puente_caseta_lote',br),('bd_con_llaves',bdk)]: d.to_csv(OUT_CSV / f'{n}.csv', index=False)
print(cov.to_string(index=False)); print(sinlist.to_string(index=False))
print(lote.estado_validacion.value_counts().to_string()); print(lote[lote.estado_validacion.str.startswith('solo crianza')].lote_codigo.tolist())
print(gr[~(gr.en_orden_granjas & gr.en_operacion_2026)][['nombre','granja_clave','en_orden_granjas','en_operacion_2026']].to_string())
