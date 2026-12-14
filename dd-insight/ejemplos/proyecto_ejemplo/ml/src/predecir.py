"""Predice con el modelo entrenado sobre datos nuevos.

Uso (desde la carpeta del proyecto):
    python ml/src/predecir.py nuevos.csv
    python ml/src/predecir.py nuevos.xlsx --salida resultados.csv --umbral 0.4

El archivo nuevo necesita las mismas columnas de entrada que el entrenamiento
(las ves en ml/modelos/metadatos.json, campo "entradas"); puede traer otras columnas,
que se copian tal cual a la salida.
Generado por DD Insight; puedes editarlo.
"""
from __future__ import annotations

import argparse
import json
import sys
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402


@lru_cache(maxsize=1)
def cargar() -> tuple:
    if not (C.MODELOS / "modelo.joblib").exists():
        raise FileNotFoundError("No hay modelo entrenado. Corre primero: python ml/src/entrenar.py")
    modelo = joblib.load(C.MODELOS / "modelo.joblib")
    meta = json.loads((C.MODELOS / "metadatos.json").read_text(encoding="utf-8"))
    return modelo, meta, C.leer_config()


def predecir(df: pd.DataFrame, umbral: float | None = None) -> pd.DataFrame:
    """Devuelve las columnas originales más la predicción (y la probabilidad, si aplica)."""
    modelo, meta, cfg = cargar()
    problemas = C.validar(df, cfg)
    if problemas:
        raise ValueError("; ".join(problemas))
    datos = C.tipar(df, cfg)
    X = C.preparar_X(datos, cfg).reindex(columns=meta["columnas_modelo"])
    salida = df.copy()
    if meta["tarea"] == "clasificacion" and meta.get("positivo") is not None:
        pos = meta["positivo"]
        u = meta["umbral"] if umbral is None else float(umbral)
        prob = modelo.predict_proba(X)[:, list(modelo.classes_).index(pos)]
        neg = [c for c in modelo.classes_ if c != pos][0]
        salida[f"probabilidad_{pos}"] = np.round(prob, 4)
        salida["prediccion"] = np.where(prob >= u, pos, neg)
        salida["umbral"] = u
    elif meta["tarea"] == "clasificacion":
        prob = modelo.predict_proba(X)
        salida["prediccion"] = modelo.classes_[prob.argmax(1)]
        salida["confianza"] = np.round(prob.max(1), 4)
    else:
        salida["prediccion"] = np.round(modelo.predict(X), 4)
    return salida


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Predice con el modelo entrenado.")
    ap.add_argument("archivo", help="CSV o Excel con las columnas de entrada")
    ap.add_argument("--salida", "-s", help="archivo de salida (por defecto <archivo>_predicciones.csv)")
    ap.add_argument("--umbral", type=float, help="umbral de probabilidad (solo clasificación binaria)")
    a = ap.parse_args(argv)
    ruta = Path(a.archivo)
    if ruta.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(ruta, dtype=object)
    else:
        df = pd.read_csv(ruta, encoding="utf-8-sig", dtype=object, keep_default_na=False, sep=None, engine="python")
        df = df.replace("", np.nan)
    df.columns = [str(c).strip() for c in df.columns]
    try:
        res = predecir(df, a.umbral)
    except (ValueError, FileNotFoundError) as e:
        print(f"No se pudo predecir: {e}", file=sys.stderr)
        return 1
    destino = Path(a.salida) if a.salida else ruta.with_name(ruta.stem + "_predicciones.csv")
    res.to_csv(destino, index=False, encoding="utf-8-sig")
    print(f"{len(res):,} predicciones guardadas en {destino}".replace(",", "."))
    if "prediccion" in res:
        col = res["prediccion"]
        print(col.describe().round(3).to_string() if pd.api.types.is_numeric_dtype(col)
              else col.value_counts().head(10).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
