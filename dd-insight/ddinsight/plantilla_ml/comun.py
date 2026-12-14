"""Piezas compartidas del proyecto de machine learning.

Todo lo que entrenar.py, predecir.py, monitoreo.py y api.py necesitan en común:
leer la configuración, preparar las variables, validar datos nuevos y medir deriva.
Generado por DD Insight; puedes editarlo.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ML = Path(__file__).resolve().parents[1]          # carpeta ml/
RAIZ = ML.parent                                  # carpeta del proyecto
CONFIG = ML / "config_ml.json"
MODELOS = ML / "modelos"
REPORTES = ML / "reportes"
FIGURAS = ML / "figuras"
EXPERIMENTOS = ML / "experimentos"


def leer_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def leer_datos(cfg: dict, ruta: str | Path | None = None) -> pd.DataFrame:
    """Lee la capa plata (o el archivo indicado) con los tipos de la configuración."""
    ruta = Path(ruta) if ruta else RAIZ / cfg["datos"]
    if ruta.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(ruta, dtype=object)
    else:
        df = pd.read_csv(ruta, encoding="utf-8-sig", dtype=object, keep_default_na=False, sep=None, engine="python")
    df.columns = [str(c).strip() for c in df.columns]
    return tipar(df.replace("", np.nan), cfg)


def tipar(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    df = df.copy()
    for c in cfg["numericas"]:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in cfg["categoricas"]:
        if c in df:
            df[c] = df[c].map(lambda v: np.nan if pd.isna(v) else str(v).strip()).astype(object)
    for c in cfg["fechas"]:
        if c in df:
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def variables_de_fecha(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Convierte cada fecha en año, mes, día de la semana y días desde la referencia."""
    df = df.copy()
    ref = pd.Timestamp(cfg["fecha_referencia"]) if cfg.get("fecha_referencia") else None
    for c in cfg["fechas"]:
        if c not in df:
            continue
        f = pd.to_datetime(df[c], errors="coerce")
        df[f"{c}__anio"] = f.dt.year
        df[f"{c}__mes"] = f.dt.month
        df[f"{c}__dia_semana"] = f.dt.dayofweek
        if ref is not None:
            df[f"{c}__dias"] = (f - ref).dt.days
    return df


def columnas_modelo(cfg: dict) -> tuple[list[str], list[str]]:
    """Variables numéricas y categóricas que entran al modelo (incluye las derivadas de fechas)."""
    num = list(cfg["numericas"])
    for c in cfg["fechas"]:
        num += [f"{c}__anio", f"{c}__mes", f"{c}__dia_semana"] + ([f"{c}__dias"] if cfg.get("fecha_referencia") else [])
    return num, list(cfg["categoricas"])


def preparar_X(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    num, cat = columnas_modelo(cfg)
    df = variables_de_fecha(df, cfg)
    X = pd.DataFrame(index=df.index)
    for c in num:
        X[c] = pd.to_numeric(df[c], errors="coerce") if c in df else np.nan
    for c in cat:
        X[c] = df[c].astype(object).where(df[c].notna(), np.nan) if c in df else np.nan
    return X


def preparar_y(df: pd.DataFrame, cfg: dict) -> pd.Series:
    y = df[cfg["objetivo"]]
    if cfg["tarea"] == "clasificacion":
        return y.map(lambda v: np.nan if pd.isna(v) else str(v).strip())
    return pd.to_numeric(y, errors="coerce")


def validar(df: pd.DataFrame, cfg: dict) -> list[str]:
    """Problemas que impiden predecir con estos datos (lista vacía = todo bien)."""
    entradas = cfg["numericas"] + cfg["categoricas"] + cfg["fechas"]
    faltan = [c for c in entradas if c not in df.columns]
    problemas = []
    if faltan:
        problemas.append("Faltan columnas: " + ", ".join(faltan))
    for c in cfg["numericas"]:
        if c in df:
            texto = df[c].dropna()
            malos = pd.to_numeric(texto, errors="coerce").isna().sum()
            if len(texto) and malos / len(texto) > 0.2:
                problemas.append(f"La columna {c} debería ser numérica y {malos} valores no lo son")
    if len(df) == 0:
        problemas.append("El archivo no tiene filas")
    return problemas


# ── Deriva (PSI) ────────────────────────────────────────────────────────────
def referencia(df: pd.DataFrame, cfg: dict) -> dict:
    """Distribución de cada variable en entrenamiento, para comparar datos futuros."""
    ref = {}
    for c in cfg["numericas"]:
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if s.nunique() < 2:
            continue
        cortes = np.unique(np.quantile(s, np.linspace(0, 1, 11)))
        cortes[0], cortes[-1] = -np.inf, np.inf
        prop = np.histogram(s, bins=cortes)[0] / len(s)
        ref[c] = {"tipo": "num", "cortes": [float(x) for x in cortes], "prop": prop.tolist()}
    for c in cfg["categoricas"]:
        s = df[c].dropna().astype(str)
        if s.empty:
            continue
        top = s.value_counts(normalize=True).head(20)
        ref[c] = {"tipo": "cat", "prop": {k: float(v) for k, v in top.items()}}
    return ref


def psi(esperado: np.ndarray, actual: np.ndarray) -> float:
    e = np.clip(np.asarray(esperado, float), 1e-4, None)
    a = np.clip(np.asarray(actual, float), 1e-4, None)
    return float(np.sum((a - e) * np.log(a / e)))


def deriva(df: pd.DataFrame, ref: dict) -> pd.DataFrame:
    filas = []
    for c, r in ref.items():
        if c not in df:
            continue
        if r["tipo"] == "num":
            s = pd.to_numeric(df[c], errors="coerce").dropna()
            if s.empty:
                continue
            cortes = np.array(r["cortes"], float)
            actual = np.histogram(s, bins=cortes)[0] / len(s)
            valor = psi(r["prop"], actual)
        else:
            s = df[c].dropna().astype(str)
            if s.empty:
                continue
            claves = list(r["prop"])
            esperado = np.array([r["prop"][k] for k in claves] + [max(0.0, 1 - sum(r["prop"].values()))])
            vc = s.value_counts(normalize=True)
            actual = np.array([vc.get(k, 0.0) for k in claves] + [float(vc[~vc.index.isin(claves)].sum())])
            valor = psi(esperado, actual)
        nivel = "estable" if valor < 0.1 else "vigilar" if valor < 0.25 else "cambio fuerte"
        filas.append({"variable": c, "psi": round(valor, 4), "nivel": nivel})
    return pd.DataFrame(filas, columns=["variable", "psi", "nivel"]).sort_values("psi", ascending=False, ignore_index=True)
