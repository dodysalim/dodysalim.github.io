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

    pr.add_argument("--ia", action="store_true", help="Al final, ChatGPT y Gemini analizan el proyecto y escriben el informe")

    i = sub.add_parser("ia", help="Equipo de IA: ChatGPT y Gemini analizan un proyecto, se revisan entre sí y escriben el informe")
    i.add_argument("carpeta", nargs="?", default=".", help="Carpeta de un proyecto creado con «ddinsight proyecto»")
    i.add_argument("--con", default="", help="chatgpt, gemini o chatgpt,gemini (por defecto, las que tengan clave)")
    i.add_argument("--sintetiza", default="", help="Qué IA escribe el informe final (por defecto, la última de la lista)")
    i.add_argument("--modelo-chatgpt", default=None, help="Modelo de OpenAI (por defecto, el más nuevo de tu cuenta)")
    i.add_argument("--modelo-gemini", default=None, help="Modelo de Gemini (por defecto, el Flash estable más nuevo)")
    i.add_argument("--modelos", action="store_true", help="Lista los modelos que tus claves pueden usar y termina")
    i.add_argument("--ayuda-claves", action="store_true", help="Cómo conseguir y configurar las claves")

    q = sub.add_parser("preguntar", help="Pregunta en español sobre tus datos; la IA consulta la base SQLite del proyecto")
    q.add_argument("carpeta", help="Carpeta del proyecto")
    q.add_argument("pregunta", help='Por ejemplo: "¿Qué provincia tiene más mora?"')
    q.add_argument("--con", default="", help="chatgpt o gemini (por defecto, la que tenga clave)")
    q.add_argument("--modelo", default=None)

    e = sub.add_parser("ejemplo", help="Crea un CSV de ejemplo para probar la herramienta")
    e.add_argument("-s", "--salida", default="clientes_credito_ejemplo.csv")
    e.add_argument("-n", "--filas", type=int, default=1200)

    args = p.parse_args(argv)
    if args.cmd == "ejemplo":
        datos_ejemplo(args.filas).to_csv(args.salida, index=False, encoding="utf-8-sig")
        print(f"Ejemplo guardado en {args.salida} (datos inventados)")
        return 0

    if args.cmd in ("ia", "preguntar"):
        return _ia(args)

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
        if args.ia:
            from . import ia
            ia.cargar_env(args.salida)
            if ia.disponibles():
                print("\nEquipo de IA")
                try:
                    ria = ia.equipo_ia(args.salida)
                    print(f"Informe de IA: {args.salida}/ia/informe_ia.html · cifras respaldadas: {ria['verificacion']['respaldo_pct']} %")
                except ia.ErrorIA as err:
                    print(f"El equipo de IA no pudo terminar: {err}", file=sys.stderr)
            else:
                print("\nNo encontré claves de IA; el proyecto quedó listo sin el informe de IA.")
                print("Configúralas (ddinsight ia --ayuda-claves) y luego corre: ddinsight ia " + str(args.salida))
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


def _ia(args) -> int:
    from . import ia
    if getattr(args, "ayuda_claves", False):
        print(ia.AYUDA_CLAVES)
        return 0
    ia.cargar_env(args.carpeta)
    con = [x.strip() for x in args.con.split(",") if x.strip()] or None
    try:
        if args.cmd == "preguntar":
            r = ia.preguntar(args.carpeta, args.pregunta, (con or [None])[0], args.modelo)
            print(r["respuesta"])
            for c in r["consultas"]:
                print(f"\n  SQL ({c.get('filas', 'error')} filas): {c['sql']}" + (f"\n  {c['error']}" if c.get("error") else ""))
            print(f"\n— {r['modelo']}")
            return 0
        if args.modelos:
            for nombre in con or ia.disponibles() or ["chatgpt", "gemini"]:
                try:
                    p = ia.proveedor(nombre)
                    print(f"{p.nombre} (elegiría {p.modelo}):\n  " + "\n  ".join(p.modelos()[:40]))
                except ia.ErrorIA as err:
                    print(f"{ia.NOMBRES.get(nombre, nombre)}: {err}")
            return 0
        t0 = time.time()
        r = ia.equipo_ia(args.carpeta, con, args.sintetiza or None,
                         {"chatgpt": args.modelo_chatgpt, "gemini": args.modelo_gemini})
    except ia.ErrorIA as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    v = r["verificacion"]
    print(f"\nCifras revisadas: {v['cifras_revisadas']} · respaldadas: {v['respaldo_pct']} %")
    for p, u in r["registro"]["proveedores"].items():
        print(f"{ia.NOMBRES[p]} ({u['modelo']}): {u['llamadas']} llamadas, {u['entrada']:,} tokens de entrada y {u['salida']:,} de salida")
    print(f"Listo en {time.time() - t0:.1f} s. Abre {r['carpeta']}/informe_ia.html")
    return 0
