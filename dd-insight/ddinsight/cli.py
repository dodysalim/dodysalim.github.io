"""Línea de comandos: ddinsight analizar datos.csv --objetivo mora"""
from __future__ import annotations

import argparse
import sys
import time

from . import __version__, analizar, datos_ejemplo


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ddinsight", description="Proyecto de ciencia de datos automático a partir de un archivo.")
    p.add_argument("--version", action="version", version=f"ddinsight {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analizar", help="Perfil, limpieza, exploración, modelo e informe HTML")
    a.add_argument("archivo", help="CSV, TSV, Excel, JSON o Parquet")
    a.add_argument("-o", "--objetivo", default="auto", help='Columna a predecir ("auto" la adivina; "ninguno" solo explora)')
    a.add_argument("-s", "--salida", default="resultados_ddinsight", help="Carpeta de resultados")
    a.add_argument("--sin-limpieza", action="store_true", help="No aplicar la limpieza sugerida")
    a.add_argument("--sin-modelo", action="store_true", help="Solo perfil y exploración")
    a.add_argument("--semilla", type=int, default=42)
    a.add_argument("--muestra", type=int, default=50000, help="Máximo de filas para entrenar (0 = todas)")

    pr = sub.add_parser("proyecto", help="Proyecto completo: ETL (bronce/plata/oro + SQLite), Excel, Power BI, notebook EDA, machine learning e informe")
    pr.add_argument("archivo", help="CSV, TSV, Excel, JSON o Parquet")
    pr.add_argument("-o", "--objetivo", default="auto", help='Columna a predecir ("auto" la adivina; "ninguno" solo explora)')
    pr.add_argument("-s", "--salida", default="proyecto_ddinsight", help="Carpeta del proyecto (debe estar vacía o no existir)")
    pr.add_argument("--sin-ejecutar", action="store_true", help="No ejecutar el notebook (más rápido)")
    pr.add_argument("--semilla", type=int, default=42)
    pr.add_argument("--sin-ml", action="store_true", help="No generar la carpeta ml/ (machine learning)")
    pr.add_argument("--ml-rapido", action="store_true", help="Búsqueda de hiperparámetros más corta")

    e = sub.add_parser("ejemplo", help="Crea un CSV de ejemplo para probar la herramienta")
    e.add_argument("-s", "--salida", default="clientes_credito_ejemplo.csv")
    e.add_argument("-n", "--filas", type=int, default=1200)

    args = p.parse_args(argv)
    if args.cmd == "ejemplo":
        datos_ejemplo(args.filas).to_csv(args.salida, index=False, encoding="utf-8-sig")
        print(f"Ejemplo guardado en {args.salida} (datos inventados)")
        return 0

    t0 = time.time()
    if args.cmd == "proyecto":
        from .proyecto import crear_proyecto
        objetivo = None if args.objetivo.lower() in ("ninguno", "none", "") else args.objetivo
        try:
            r = crear_proyecto(args.archivo, args.salida, objetivo=objetivo, semilla=args.semilla,
                               ejecutar_notebook=not args.sin_ejecutar, verbose=True,
                               ml=not args.sin_ml, ml_rapido=args.ml_rapido)
        except (FileNotFoundError, FileExistsError, KeyError, ValueError, RuntimeError) as err:
            print(f"Error: {err}", file=sys.stderr)
            return 1
        v = r["calidad"]["validaciones"]
        print(f"\nValidaciones: {sum(x['ok'] for x in v)} de {len(v)} pasan")
        if r.get("ml"):
            mt = r["ml"]["metadatos"]
            print(f"Machine learning: {mt['modelo']} · " + ", ".join(f"{k} {v:.3f}" for k, v in list(mt["metricas_prueba"].items())[:4]))
        print(f"Listo en {time.time() - t0:.1f} s. Empieza por {args.salida}/README.md")
        return 0

    objetivo = None if args.objetivo.lower() in ("ninguno", "none", "") else args.objetivo
    try:
        res = analizar(args.archivo, objetivo=objetivo, salida=args.salida, limpiar=not args.sin_limpieza,
                       entrenar=not args.sin_modelo, semilla=args.semilla, muestra=args.muestra or None, verbose=True)
    except (FileNotFoundError, KeyError, ValueError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    p0, p1 = res["perfil_inicial"], res["perfil"]
    print(f"\nCalidad de datos: {p0.calidad}/100 → {p1.calidad}/100 · {p1.n:,} filas · {p1.m} columnas")
    if res.get("objetivo"):
        print(f"Objetivo: {res['objetivo']} ({res.get('tarea') or 'sin modelo'})")
    m = res.get("modelo")
    if m is not None:
        print(f"Mejor modelo: {m.mejor}")
        print(m.tabla.round(3).to_string(index=False))
    print(f"\nListo en {time.time() - t0:.1f} s. Abre {args.salida}/informe.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
