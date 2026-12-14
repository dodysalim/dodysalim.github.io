"""Correlaciones y fuerza de relación con el objetivo."""
from __future__ import annotations

import numpy as np
import pandas as pd


def correlaciones(df: pd.DataFrame, tipos: dict[str, str], maximo: int = 14) -> pd.DataFrame:
    num = [c for c in df.columns if tipos.get(c) == "num" and df[c].std() > 0][:maximo]
    return df[num].corr() if len(num) >= 2 else pd.DataFrame()


def pares(corr: pd.DataFrame, k: int = 8) -> list[tuple[str, str, float]]:
    out = []
    cols = list(corr.columns)
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            v = corr.iloc[i, j]
            if pd.notna(v):
                out.append((cols[i], cols[j], float(v)))
    return sorted(out, key=lambda x: -abs(x[2]))[:k]


def eta(grupos: pd.Series, y: pd.Series) -> float:
    d = pd.DataFrame({"g": grupos, "y": y}).dropna()
    if len(d) < 3 or d["g"].nunique() < 2:
        return np.nan
    mu = d["y"].mean()
    sst = ((d["y"] - mu) ** 2).sum()
    g = d.groupby("g")["y"].agg(["mean", "count"])
    ssb = (g["count"] * (g["mean"] - mu) ** 2).sum()
    return float(np.sqrt(ssb / sst)) if sst else np.nan


def cramer(a: pd.Series, b: pd.Series) -> float:
    t = pd.crosstab(a, b)
    if t.shape[0] < 2 or t.shape[1] < 2:
        return np.nan
    n = t.values.sum()
    esperado = np.outer(t.sum(axis=1), t.sum(axis=0)) / n
    chi2 = ((t.values - esperado) ** 2 / esperado).sum()
    return float(np.sqrt(chi2 / n / (min(t.shape) - 1)))


def agrupar(s: pd.Series, k: int = 12) -> pd.Series:
    top = s.value_counts().index[:k]
    return s.where(s.isin(top) | s.isna(), "Otros")


def clase_positiva(y: pd.Series):
    vc = y.value_counts()
    return vc.index[-1] if len(vc) == 2 else None


def relacion_objetivo(df: pd.DataFrame, tipos: dict[str, str], objetivo: str, tarea: str) -> pd.DataFrame:
    y = df[objetivo]
    pos = clase_positiva(y) if tarea == "clasificacion" else None
    yb = (y == pos).astype(float).where(y.notna()) if pos is not None else None
    filas = []
    for c in df.columns:
        if c == objetivo or tipos.get(c) not in ("num", "cat"):
            continue
        x = df[c]
        if tarea == "regresion":
            v, med = (x.corr(y), "r de Pearson") if tipos[c] == "num" else (eta(agrupar(x), y), "η")
        elif tipos[c] == "num":
            v, med = (x.corr(yb), "punto-biserial") if yb is not None else (eta(agrupar(y.astype(str)), x), "η")
        else:
            v, med = cramer(agrupar(x), agrupar(y.astype(str))), "V de Cramér"
        if pd.notna(v):
            filas.append({"variable": c, "fuerza": float(v), "abs": abs(float(v)), "medida": med})
    if not filas:
        return pd.DataFrame(columns=["variable", "fuerza", "abs", "medida"])
    return pd.DataFrame(filas).sort_values("abs", ascending=False).reset_index(drop=True)
