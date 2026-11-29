# -*- coding: utf-8 -*-
"""Convierte el transcript.jsonl de una sesión exportada de Claude Code en un
Markdown legible: mensajes del usuario, respuestas del asistente y una línea
por herramienta usada. Omite razonamiento interno, resultados de herramientas
y bloques <system-reminder>.

Uso: py exportar_conversacion.py <transcript.jsonl> <salida.md> [titulo]
"""
import json, re, sys

src, out = sys.argv[1], sys.argv[2]
titulo = sys.argv[3] if len(sys.argv) > 3 else "Conversación"

QUITAR = re.compile(r"<(system-reminder|local-command-stdout|command-message)>.*?</\1>", re.S)


def limpiar_usuario(t):
    t = QUITAR.sub("", t)
    m = re.search(r"<command-name>(.*?)</command-name>", t, re.S)
    a = re.search(r"<command-args>(.*?)</command-args>", t, re.S)
    if m:
        t = f"{m.group(1).strip()} {a.group(1).strip() if a else ''}"
    t = re.sub(r"<[^>]+>", "", t) if t.lstrip().startswith("<") else t
    return t.strip()


def resumen_herramienta(b):
    nombre = b.get("name", "?").split("__")[-1]
    inp = b.get("input") or {}
    det = inp.get("description") or inp.get("file_path") or inp.get("query") or ""
    return f"- *Herramienta:* `{nombre}`" + (f" — {str(det)[:120]}" if det else "")


lineas = [f"# {titulo}", "",
          "Exportado de Claude Code. Incluye los mensajes del usuario, las respuestas del asistente "
          "y una línea por cada herramienta usada (sin sus resultados).", ""]
ultimo = None
for l in open(src, encoding="utf-8"):
    o = json.loads(l)
    if o.get("type") not in ("user", "assistant") or o.get("isSidechain"):
        continue
    cont = (o.get("message") or {}).get("content")
    if o["type"] == "user":
        if isinstance(cont, str):
            t = limpiar_usuario(cont)
            if t:
                lineas += ["---", "", "## Usuario", "", t, ""]
                ultimo = "user"
        continue
    for b in cont or []:
        if b.get("type") == "text" and b.get("text", "").strip():
            if ultimo != "assistant":
                lineas += ["## Asistente", ""]
            lineas += [b["text"].strip(), ""]
            ultimo = "assistant"
        elif b.get("type") == "tool_use":
            if ultimo != "assistant":
                lineas += ["## Asistente", ""]
                ultimo = "assistant"
            lineas.append(resumen_herramienta(b))
    if lineas and lineas[-1].startswith("- *Herramienta"):
        lineas.append("")

open(out, "w", encoding="utf-8").write(re.sub(r"\n{3,}", "\n\n", "\n".join(lineas)))
print("OK", out)
