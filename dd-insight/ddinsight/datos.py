"""Lectura de archivos y datos de ejemplo."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

VACIOS = ["", "na", "n/a", "nan", "null", "none", "-", "?", "#n/a", "nd", "s/d", "sin dato", "missing"]


def cargar(ruta: str | Path, hoja: str | int = 0) -> pd.DataFrame:
    """Lee CSV, TSV, TXT, Excel, JSON o Parquet y devuelve un DataFrame.

    Detecta el separador del CSV y prueba UTF-8 y luego Windows-1252.
    """
    ruta = Path(ruta)
    ext = ruta.suffix.lower()
    if not ruta.exists():
        raise FileNotFoundError(f"No existe el archivo: {ruta}")
    if ext in (".xlsx", ".xlsm", ".xls"):
        df = pd.read_excel(ruta, sheet_name=hoja)
    elif ext == ".json":
        try:
            df = pd.read_json(ruta)
        except ValueError:
            df = pd.read_json(ruta, lines=True)
    elif ext == ".parquet":
        df = pd.read_parquet(ruta)
    else:
        sep = "\t" if ext == ".tsv" else None
        df = None
        for cod in ("utf-8-sig", "cp1252"):
            try:
                df = pd.read_csv(ruta, sep=sep, engine="python", encoding=cod, dtype=object, keep_default_na=False)
                break
            except UnicodeDecodeError:
                continue
        if df is None:
            raise ValueError("No pude decodificar el archivo de texto.")
    df.columns = _nombres_unicos([str(c).strip() or f"columna_{i + 1}" for i, c in enumerate(df.columns)])
    df = df.dropna(how="all")
    if len(df) == 0:
        raise ValueError("El archivo no tiene filas de datos.")
    return df


def _nombres_unicos(cols: list[str]) -> list[str]:
    vistos: dict[str, int] = {}
    out = []
    for c in cols:
        if c in vistos:
            vistos[c] += 1
            out.append(f"{c}_{vistos[c]}")
        else:
            vistos[c] = 1
            out.append(c)
    return out


def datos_ejemplo(n: int = 1200, semilla: int = 7) -> pd.DataFrame:
    """Cartera de crédito sintética con vacíos, duplicados y atípicos a propósito.

    Los datos son inventados: sirven para probar la herramienta.
    """
    r = np.random.default_rng(semilla)
    edad = np.clip(np.round(38 + r.normal(0, 11, n)), 20, 72).astype(int)
    ant = np.round(np.maximum(0, (edad - 19) * r.random(n) * 0.55), 1)
    ingreso = np.round(np.exp(6.75 + 0.012 * (edad - 38) + 0.03 * ant + r.normal(0, 0.42, n)))
    vivienda = r.choice(["Propia", "Alquilada", "Familiar"], n, p=[0.42, 0.38, 0.20])
    plazo = r.choice([12, 24, 36, 48, 60], n, p=[0.15, 0.3, 0.3, 0.15, 0.1])
    monto = np.round(ingreso * (1.5 + r.random(n) * 7) / 50) * 50
    buro = np.clip(np.round(640 + r.normal(0, 95, n) + ant * 3), 320, 950)
    tarjetas = np.minimum(6, np.floor(r.random(n) * r.random(n) * 7)).astype(int)
    canal = r.choice(["Agencia", "App", "Web"], n, p=[0.45, 0.35, 0.2])
    civil = r.choice(["Soltero", "Casado", "Unión libre", "Divorciado"], n, p=[0.38, 0.36, 0.16, 0.10])
    provincia = r.choice(["Guayas", "Pichincha", "Manabí", "Azuay", "El Oro", "Los Ríos", "Santa Elena"], n,
                         p=[0.34, 0.24, 0.12, 0.09, 0.08, 0.07, 0.06])
    carga = monto / plazo / ingreso
    z = (-1.85 + 7 * (carga - 0.1) - 0.017 * (buro - 640) - 0.07 * ant + (vivienda == "Alquilada") * 0.45
         + (canal == "Web") * 0.3 + 0.2 * tarjetas - 0.012 * (edad - 38) + r.normal(0, 0.35, n))
    mora = np.where(r.random(n) < 1 / (1 + np.exp(-z)), "Sí", "No")
    fecha = pd.Timestamp("2025-01-01") + pd.to_timedelta(r.integers(0, 520, n), unit="D")
    ingreso = np.where(r.random(n) < 0.005, ingreso * 25, ingreso)
    df = pd.DataFrame({
        "id_cliente": [f"C{10001 + i}" for i in range(n)],
        "fecha_solicitud": fecha.strftime("%Y-%m-%d"),
        "edad": edad, "provincia": provincia, "estado_civil": civil, "tipo_vivienda": vivienda, "canal": canal,
        "ingreso_mensual": ingreso, "antiguedad_laboral_anios": ant, "monto_prestamo": monto, "plazo_meses": plazo,
        "puntaje_buro": buro, "num_tarjetas": tarjetas, "pais": "Ecuador", "mora": mora,
    })
    df.loc[r.random(n) < 0.06, "ingreso_mensual"] = np.nan
    df.loc[r.random(n) < 0.04, "puntaje_buro"] = np.nan
    dup = df.sample(15, random_state=semilla)
    return pd.concat([df, dup], ignore_index=True)
