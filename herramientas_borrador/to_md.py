import re,sys
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
sys.stdout.reconfigure(encoding='utf-8')
SRC=r"C:\Users\PC BEAR\Documents\MCD\Tesis\Tesis_Borrador_CUCEA.docx"
OUT=r"C:\Users\PC BEAR\Documents\MCD\Tesis\Tesis_Borrador_CUCEA.md"
d=Document(SRC)
def inline(p):
    out=[]
    for r in p.runs:
        t=r.text
        if not t: continue
        t=t.replace('|','\|') if getattr(p,'_in_table',False) else t
        if r.bold and r.italic: t=f"***{t}***"
        elif r.bold: t=f"**{t}**"
        elif r.italic: t=f"*{t}*"
        out.append(t)
    s=''.join(out)
    return re.sub(r'\*\*\s*\*\*','',s)
lines=[]
for el in d.element.body.iterchildren():
    tag=el.tag.split('}')[1]
    if tag=='p':
        p=Paragraph(el,d)
        txt=p.text.strip()
        if not txt: continue
        if re.match(r'^(CAPÍTULO [IVX]+:|REFERENCIAS$)',txt): lines += [f"# {txt}",""]
        elif re.match(r'^\d\.\d+ ',txt) and all(r.bold for r in p.runs if r.text.strip()): lines += [f"## {txt}",""]
        elif p.paragraph_format.line_spacing==1.5 and all(r.bold for r in p.runs if r.text.strip()): lines += [f"### {txt}",""]
        elif txt.startswith('• '): lines.append("- "+inline(p)[2:] if inline(p).startswith('• ') else "- "+inline(p))
        elif re.match(r'^\d+\. ',txt): lines.append(inline(p))
        else:
            if lines and lines[-1].startswith(('- ',)) or (lines and re.match(r'^\d+\. ',lines[-1])): lines.append("")
            lines += [inline(p),""]
    elif tag=='tbl':
        t=Table(el,d)
        if lines and lines[-1]!="": lines.append("")
        for i,row in enumerate(t.rows):
            cells=[]
            for c in row.cells:
                pp=c.paragraphs[0]; pp._in_table=True
                cells.append(inline(pp).replace('\n',' '))
            lines.append("| "+" | ".join(cells)+" |")
            if i==0: lines.append("|"+"---|"*len(cells))
        lines.append("")
md=re.sub(r'\n{3,}','\n\n','\n'.join(lines))
# listas: línea en blanco antes del primer ítem ya existe; separar fin de lista
open(OUT,'w',encoding='utf-8').write(md)
print(len(md.split()),'palabras')
