#!/usr/bin/env python3
"""
run_etl.py
Punto de entrada del pipeline. Uso:

    python run_etl.py                 # corrida normal (omite archivos sin cambios)
    python run_etl.py --force         # reprocesa todo aunque no haya cambios
    python run_etl.py --no-csv        # no exportar CSV a data/processed/

Qué hace, en una frase: carga el catálogo maestro (data/catalogo/*.csv),
busca en data/raw/ los reportes de GAQ más recientes de cada tipo, y si
cambiaron desde la última corrida, los limpia, los integra al modelo
dimensional (gaq.db), exporta CSV listos para el EDA o el tablero de
control e imprime la cobertura de llaves del catálogo.

En Windows, si `python` no está disponible, usar el lanzador: `py run_etl.py`.
"""

import argparse
import sys

import pipeline


def main():
    parser = argparse.ArgumentParser(description="Pipeline ETL — Grupo Avícola Quiñones")
    parser.add_argument("--force", action="store_true",
                         help="Reprocesa todos los archivos aunque no hayan cambiado")
    parser.add_argument("--no-csv", action="store_true",
                         help="No exportar CSV a data/processed/ al final")
    args = parser.parse_args()

    summary, cobertura = pipeline.run(force=args.force, export_csv_flag=not args.no_csv)

    n_ok = sum(1 for _, _, status, _ in summary if status == "OK")
    n_err = sum(1 for _, _, status, _ in summary if status.startswith("ERROR"))
    # El detalle de cobertura ya salió en el resumen de pipeline.run (consola
    # y etl_run.log) y quedó en la tabla etl_cobertura_llaves; aquí se repiten
    # solo los dos indicadores clave.
    clave = {r["indicador"]: r for r in cobertura}
    fmt = lambda r: f"{r['pct']:.2f} %" if r["pct"] is not None else "N/A"
    bsc = clave["bsc_semanal con id_parvada"]
    lote = clave["casetas con al menos un lote en el puente"]
    print(f"\nCobertura: bsc_semanal con id_parvada {fmt(bsc)} | casetas con lote {fmt(lote)}"
          f"{' (' + lote['detalle'] + ')' if lote['detalle'] else ''}")
    # Sin emojis: en Windows, con la salida redirigida, la consola usa cp1252
    # y no puede codificarlos.
    print(f"\n[OK] {n_ok} fuente(s) actualizada(s) | [ERROR] {n_err} error(es) | "
          f"ver detalle en {pipeline.config.LOG_PATH}")

    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    main()
