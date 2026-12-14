"""Compara datos nuevos con los de entrenamiento para detectar deriva.

Uso (desde la carpeta del proyecto):
    python ml/src/monitoreo.py nuevos.csv

Calcula el índice de estabilidad poblacional (PSI) de cada variable:
  menos de 0,10 estable · 0,10 a 0,25 vigilar · más de 0,25 cambio fuerte.
Si los datos nuevos traen la columna objetivo, también mide el desempeño actual.
Generado por DD Insight; puedes editarlo.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402


def revisar(df: pd.DataFrame) -> dict:
    cfg = C.leer_config()
    ref = json.loads((C.MODELOS / "referencia.json").read_text(encoding="utf-8"))
    datos = C.tipar(df, cfg)
    tabla = C.deriva(datos, ref)
    resumen = {"fecha": datetime.now().isoformat(timespec="seconds"), "filas": int(len(df)),
               "variables_con_cambio_fuerte": tabla.loc[tabla["nivel"] == "cambio fuerte", "variable"].tolist(),
               "variables_a_vigilar": tabla.loc[tabla["nivel"] == "vigilar", "variable"].tolist(),
               "psi": tabla.to_dict("records")}
    if cfg["objetivo"] in df.columns and df[cfg["objetivo"]].notna().any():
        from predecir import cargar, predecir
        from entrenar import metricas
        _, meta, _ = cargar()
        con = df[df[cfg["objetivo"]].notna()]
        p = predecir(con)
        y = C.preparar_y(con, cfg)
        prob = p.get(f"probabilidad_{meta.get('positivo')}")
        resumen["metricas_actuales"] = metricas(cfg["tarea"], y, p["prediccion"], prob, meta.get("positivo"))
        resumen["metricas_entrenamiento"] = meta["metricas_prueba"]
    return resumen


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mide la deriva de datos nuevos frente al entrenamiento.")
    ap.add_argument("archivo")
    a = ap.parse_args(argv)
    cfg = C.leer_config()
    df = C.leer_datos(cfg, a.archivo)
    r = revisar(df)
    C.REPORTES.mkdir(parents=True, exist_ok=True)
    destino = C.REPORTES / f"deriva_{datetime.now():%Y%m%d_%H%M}.json"
    destino.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(pd.DataFrame(r["psi"]).to_string(index=False))
    if r["variables_con_cambio_fuerte"]:
        print("\nCambio fuerte en: " + ", ".join(r["variables_con_cambio_fuerte"]) + ". Conviene volver a entrenar.")
    else:
        print("\nNinguna variable cambió fuerte.")
    if "metricas_actuales" in r:
        print("Desempeño con estos datos: " + ", ".join(f"{k} {v:.3f}" for k, v in r["metricas_actuales"].items()))
    print(f"Reporte: {destino.relative_to(C.RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
