"""Perfil de columnas: tipos, vacíos, distintos, atípicos y nota de calidad."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .datos import VACIOS

TIPOS = {"num": "Numérica", "cat": "Categórica", "fecha": "Fecha", "id": "Identificador",
         "texto": "Texto libre", "const": "Constante"}
_ID = re.compile(r"(^|[_\s-])(id|codigo|código|cod|cedula|cédula|ruc|uuid|key)([_\s-]|$)", re.I)
_FECHA = re.compile(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}")


def a_numero(s: pd.Series) -> pd.Series:
    """Convierte texto a número aceptando $, %, miles y coma decimal."""
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce").astype(float)
    t = s.astype(str).str.strip().str.replace(r"[$€\s]", "", regex=True)
    porc = t.str.endswith("%")
    t = t.str.rstrip("%")
    miles_es = t.str.match(r"^-?\d{1,3}(\.\d{3})+,\d+$") | t.str.match(r"^-?\d{1,3}(\.\d{3}){2,}$")
    t = t.where(~miles_es, t.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    miles_en = t.str.match(r"^-?\d{1,3}(,\d{3})+(\.\d+)?$")
    t = t.where(~miles_en, t.str.replace(",", "", regex=False))
    coma = t.str.match(r"^-?\d*,\d+$")
    t = t.where(~coma, t.str.replace(",", ".", regex=False))
    x = pd.to_numeric(t, errors="coerce")
    return x.where(~porc, x / 100)


def a_fecha(s: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    t = s.astype(str).str.strip()
    iso = t.str.match(r"^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}")
    out = pd.to_datetime(t.where(iso), errors="coerce", format="mixed", dayfirst=False)
    resto = pd.to_datetime(t.where(~iso), errors="coerce", format="mixed", dayfirst=True)
    return out.fillna(resto)


def normalizar_vacios(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in df.columns:
        if df[c].dtype == object or pd.api.types.is_string_dtype(df[c]):
            s = df[c].astype(object).map(lambda v: v.strip() if isinstance(v, str) else v)
            vacio = s.map(lambda v: isinstance(v, str) and v.lower() in VACIOS)
            df[c] = s.mask(vacio | s.isna(), np.nan).astype(object)
    return df


@dataclass
class Columna:
    nombre: str
    tipo: str
    n: int
    vacios: int
    distintos: int
    stats: dict = field(default_factory=dict)
    top: list = field(default_factory=list)

    @property
    def pct_vacios(self) -> float:
        return self.vacios / self.n if self.n else 0.0


@dataclass
class Perfil:
    n: int
    m: int
    columnas: list[Columna]
    duplicados: int
    celdas_vacias: int
    calidad: int
    partes: dict

    def __getitem__(self, nombre: str) -> Columna:
        return next(c for c in self.columnas if c.nombre == nombre)

    def tipo(self, nombre: str) -> str:
        return self[nombre].tipo

    def tabla(self) -> pd.DataFrame:
        return pd.DataFrame([{
            "columna": c.nombre, "tipo": TIPOS[c.tipo], "vacios": c.vacios, "pct_vacios": round(c.pct_vacios, 4),
            "distintos": c.distintos, "atipicos": c.stats.get("atipicos"), **{k: c.stats.get(k) for k in ("media", "mediana", "min", "max")},
        } for c in self.columnas])


def tipar(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Devuelve el DataFrame con tipos convertidos y el tipo detectado de cada columna."""
    df = normalizar_vacios(df)
    out, tipos = pd.DataFrame(index=df.index), {}
    for c in df.columns:
        s = df[c]
        nn = s.dropna()
        if nn.empty or nn.astype(str).nunique() == 1:
            tipos[c], out[c] = "const", s
            continue
        num = a_numero(nn)
        r_num = num.notna().mean()
        txt = nn.astype(str)
        r_fecha = (txt.str.contains(_FECHA) & a_fecha(txt).notna()).mean() if not pd.api.types.is_numeric_dtype(s) else 0
        if pd.api.types.is_datetime64_any_dtype(s):
            tipos[c], out[c] = "fecha", s
        elif r_num >= 0.95 and r_fecha < 0.5:
            uniq = nn.nunique()
            if uniq <= 2:
                tipos[c], out[c] = "cat", s.map(lambda v: v if pd.isna(v) else _txt_num(v))
            elif _ID.search(str(c)) and uniq / len(nn) > 0.95:
                tipos[c], out[c] = "id", s.astype(object)
            else:
                tipos[c], out[c] = "num", a_numero(s)
        elif r_fecha >= 0.9:
            tipos[c], out[c] = "fecha", a_fecha(s)
        else:
            uniq, largo = txt.nunique(), txt.str.len().mean()
            if uniq / len(nn) > 0.95 and len(nn) > 30:
                tipos[c] = "texto" if largo > 40 else "id"
            elif uniq > max(60, len(nn) * 0.5):
                tipos[c] = "texto"
            else:
                tipos[c] = "cat"
            out[c] = s.map(lambda v: v if pd.isna(v) else str(v).strip())
    return out, tipos


def _txt_num(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(v)


def perfilar(df_crudo: pd.DataFrame) -> tuple[Perfil, pd.DataFrame]:
    """Perfila el DataFrame crudo y devuelve (perfil, DataFrame tipado)."""
    df, tipos = tipar(df_crudo)
    n, m = df.shape
    cols = []
    for c in df.columns:
        s, t = df[c], tipos[c]
        col = Columna(c, t, n, int(s.isna().sum()), int(s.nunique(dropna=True)))
        if t == "num":
            a = s.dropna()
            q1, q3 = a.quantile([0.25, 0.75])
            iqr = q3 - q1
            col.stats = {
                "media": float(a.mean()), "desv": float(a.std()), "min": float(a.min()), "q1": float(q1),
                "mediana": float(a.median()), "q3": float(q3), "max": float(a.max()), "asimetria": float(a.skew()),
                "p01": float(a.quantile(0.01)), "p99": float(a.quantile(0.99)),
                "atipicos": int(((a < q1 - 1.5 * iqr) | (a > q3 + 1.5 * iqr)).sum()) if iqr > 0 else 0,
                "extremos": int(((a < q1 - 3 * iqr) | (a > q3 + 3 * iqr)).sum()) if iqr > 0 else 0,
                "entero": bool(np.all(np.mod(a, 1) == 0)),
            }
        elif t == "fecha":
            a = s.dropna()
            col.stats = {"min": a.min(), "max": a.max()}
        if t in ("cat", "const", "texto", "id"):
            col.top = [(str(k), int(v)) for k, v in s.astype("object").value_counts().head(15).items()]
        cols.append(col)
    duplicados = int(df_crudo.astype(str).duplicated().sum())
    celdas = n * m
    vacias = sum(c.vacios for c in cols)
    celdas_num = sum(c.n - c.vacios for c in cols if c.tipo == "num")
    atip = sum(c.stats.get("atipicos", 0) for c in cols)
    partes = {
        "completitud": 1 - vacias / celdas if celdas else 1,
        "unicidad": 1 - duplicados / n if n else 1,
        "validez": 1 - atip / celdas_num if celdas_num else 1,
        "consistencia": 1 - sum(c.tipo == "const" for c in cols) / m if m else 1,
    }
    calidad = round(100 * (0.45 * partes["completitud"] + 0.25 * partes["unicidad"]
                           + 0.2 * partes["validez"] + 0.1 * partes["consistencia"]))
    return Perfil(n, m, cols, duplicados, vacias, calidad, partes), df
