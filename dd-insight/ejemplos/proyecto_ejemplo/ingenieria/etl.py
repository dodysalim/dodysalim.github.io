#!/usr/bin/env python3
"""Canalización de datos (ETL) del proyecto «clientes_credito_ejemplo». Generada por DD Insight.

Arquitectura medallón:
  bronce  datos/bronce/       el archivo original, sin tocar
  plata   datos/plata/        datos tipados y limpios
  oro     datos/oro/ + datos/almacen.sqlite   modelo estrella (hechos + dimensiones)

Uso (desde la carpeta del proyecto):   python ingenieria/etl.py
Las reglas viven en ingenieria/config.json: cámbialas y vuelve a correrla.
Si cambias el archivo de bronce por uno nuevo con las mismas columnas, la canalización lo procesa igual.
Solo necesita pandas y numpy.
"""
from __future__ import annotations

import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = Path(__file__).resolve().parent / "config.json"
VACIOS = ['', 'na', 'n/a', 'nan', 'null', 'none', '-', '?', '#n/a', 'nd', 's/d', 'sin dato', 'missing']

def leer_archivo(ruta: str | Path, hoja: str | int = 0) -> pd.DataFrame:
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


def _txt_num(v) -> str:
    try:
        f = float(v)
        return str(int(f)) if f.is_integer() else str(f)
    except (TypeError, ValueError):
        return str(v)



MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
         "octubre", "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


# ── 1. Extraer (capa bronce) ────────────────────────────────────────────────
def extraer(cfg: dict) -> pd.DataFrame:
    """Lee el archivo original tal como llegó. La capa bronce nunca se modifica."""
    return leer_archivo(RAIZ / cfg["fuente"])


# ── 2. Transformar (capa plata) ─────────────────────────────────────────────
def tipar(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Convierte cada columna al tipo detectado y guardado en config.json."""
    df = normalizar_vacios(df)
    out = pd.DataFrame(index=df.index)
    for col, tipo in cfg["tipos"].items():
        s = df[col]
        if tipo == "num":
            out[col] = a_numero(s)
        elif tipo == "fecha":
            out[col] = a_fecha(s)
        elif tipo == "cat" and col in cfg.get("categoricas_numericas", []):
            out[col] = s.map(lambda v: v if pd.isna(v) else _txt_num(v))
        elif tipo in ("cat", "texto", "id"):
            out[col] = s.map(lambda v: v if pd.isna(v) else str(v).strip())
        else:
            out[col] = s
    return out


def limpiar(df: pd.DataFrame, cfg: dict) -> tuple[pd.DataFrame, list[str]]:
    """Aplica las reglas de limpieza de config.json, en el mismo orden que DD Insight."""
    reglas, obj, registro = cfg["limpieza"], cfg.get("objetivo"), []
    if reglas.get("quitar_filas_sin_objetivo") and obj:
        antes = len(df)
        df = df[df[obj].notna()]
        registro.append(f"Filas sin objetivo quitadas: {antes - len(df)}")
    if reglas.get("quitar_duplicados"):
        antes = len(df)
        df = df[~df.astype(str).duplicated()]
        registro.append(f"Filas duplicadas quitadas: {antes - len(df)}")
    df = df.copy()
    for col, (lo, hi) in reglas.get("acotar", {}).items():
        s = df[col]
        nuevo = s.clip(lo, hi)
        registro.append(f"{col}: {int(((nuevo != s) & s.notna()).sum())} valores acotados entre {lo:g} y {hi:g}")
        df[col] = nuevo
    for col, metodo in reglas.get("rellenar", {}).items():
        s = df[col]
        valor = s.median() if metodo == "mediana" else s.mode().iloc[0]
        registro.append(f"{col}: {int(s.isna().sum())} vacíos rellenados con la {metodo} ({valor})")
        df[col] = s.fillna(valor)
    if reglas.get("quitar_columnas"):
        df = df.drop(columns=reglas["quitar_columnas"])
        registro.append("Columnas quitadas: " + ", ".join(reglas["quitar_columnas"]))
    return df.reset_index(drop=True), registro


# ── 3. Modelar (capa oro: modelo estrella) ──────────────────────────────────
def modelar(df: pd.DataFrame, cfg: dict) -> tuple[dict[str, pd.DataFrame], str]:
    """Arma la tabla de hechos y sus dimensiones para Power BI y SQL."""
    est = cfg["modelo_estrella"]
    h = df.copy()
    clave = est.get("clave")
    if not clave or clave not in h or h[clave].isna().any() or h[clave].duplicated().any():
        clave = "id_fila"
        h.insert(0, clave, np.arange(1, len(h) + 1))
    tablas: dict[str, pd.DataFrame] = {}
    for col in est["dimensiones"]:
        valores = h[col].dropna().astype(str).value_counts().index
        clave_dim = f"id_{col}"
        dim = pd.DataFrame({clave_dim: np.arange(1, len(valores) + 1), col: list(valores)})
        h[clave_dim] = h[col].map(lambda v: v if pd.isna(v) else str(v)).map(dict(zip(dim[col], dim[clave_dim]))).astype("Int64")
        tablas[f"dim_{col}"] = dim
    fcol = est.get("fecha")
    if fcol:
        f = pd.to_datetime(h[fcol]).dt.normalize()
        rango = pd.date_range(f.min(), f.max(), freq="D")
        tablas["dim_fecha"] = pd.DataFrame({
            "fecha": rango, "anio": rango.year, "trimestre": "T" + rango.quarter.astype(str),
            "mes": rango.month, "nombre_mes": [MESES[m - 1] for m in rango.month],
            "anio_mes": rango.strftime("%Y-%m"), "dia_semana": [DIAS[d] for d in rango.dayofweek],
            "num_dia_semana": rango.dayofweek + 1,
        })
        h[fcol] = f
    obj, pos = cfg.get("objetivo"), cfg.get("positivo")
    if obj and pos is not None and obj in h:
        h[f"{obj}_flag"] = (h[obj].astype(str) == str(pos)).astype(int)
    hechos = h.drop(columns=est["dimensiones"])
    primero = [clave] + ([fcol] if fcol else []) + [f"id_{c}" for c in est["dimensiones"]]
    tablas["hechos"] = hechos[primero + [c for c in hechos.columns if c not in primero]]
    return tablas, clave


def _tipo_sql(s: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(s) or pd.api.types.is_integer_dtype(s):
        return "INTEGER"
    if pd.api.types.is_float_dtype(s):
        return "REAL"
    return "TEXT"


def ddl(tablas: dict[str, pd.DataFrame], clave: str, cfg: dict) -> str:
    """Escribe el esquema SQL (SQLite) con llaves primarias y foráneas."""
    q = lambda x: '"' + str(x).replace('"', '""') + '"'
    partes = []
    for nombre, t in tablas.items():
        if nombre == "hechos":
            continue
        pk = "fecha" if nombre == "dim_fecha" else t.columns[0]
        cols = [f"  {q(c)} {_tipo_sql(t[c])}" + (" PRIMARY KEY" if c == pk else " NOT NULL") for c in t.columns]
        partes.append(f"CREATE TABLE {q(nombre)} (\n" + ",\n".join(cols) + "\n);")
    h = tablas["hechos"]
    cols = [f"  {q(c)} {_tipo_sql(h[c])}" + (" PRIMARY KEY" if c == clave else "") for c in h.columns]
    for c in cfg["modelo_estrella"]["dimensiones"]:
        cols.append(f"  FOREIGN KEY ({q('id_' + c)}) REFERENCES {q('dim_' + c)} ({q('id_' + c)})")
    fcol = cfg["modelo_estrella"].get("fecha")
    if fcol:
        cols.append(f"  FOREIGN KEY ({q(fcol)}) REFERENCES \"dim_fecha\" (\"fecha\")")
    partes.append('CREATE TABLE "hechos" (\n' + ",\n".join(cols) + "\n);")
    union = " ".join(f"LEFT JOIN {q('dim_' + c)} USING ({q('id_' + c)})" for c in cfg["modelo_estrella"]["dimensiones"])
    if fcol:
        union += f' LEFT JOIN "dim_fecha" d ON d."fecha" = h.{q(fcol)}'
    extra = "".join(f", {q('dim_' + c)}.{q(c)}" for c in cfg["modelo_estrella"]["dimensiones"])
    extra += ', d."anio", d."anio_mes", d."trimestre"' if fcol else ""
    partes.append(f'-- Vista con los nombres legibles, lista para consultar\nCREATE VIEW "vista_analitica" AS\n'
                  f'SELECT h.*{extra}\nFROM "hechos" h {union};')
    return "\n\n".join(partes) + "\n"


def _para_disco(t: pd.DataFrame) -> pd.DataFrame:
    t = t.copy()
    for c in t.columns:
        if pd.api.types.is_datetime64_any_dtype(t[c]):
            t[c] = t[c].dt.strftime("%Y-%m-%d")
    return t


# ── 4. Cargar (almacén SQLite y archivos) ───────────────────────────────────
def cargar_almacen(tablas: dict[str, pd.DataFrame], esquema: str, ruta: Path) -> list[tuple]:
    if ruta.exists():
        ruta.unlink()
    con = sqlite3.connect(ruta)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(esquema)
        for nombre in [n for n in tablas if n != "hechos"] + ["hechos"]:
            t = _para_disco(tablas[nombre])
            filas = [tuple(None if pd.isna(v) else (v.item() if hasattr(v, "item") else v) for v in fila)
                     for fila in t.itertuples(index=False, name=None)]
            marcas = ", ".join("?" * len(t.columns))
            con.executemany(f'INSERT INTO "{nombre}" VALUES ({marcas})', filas)
        con.commit()
        return con.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        con.close()


# ── 5. Validar ──────────────────────────────────────────────────────────────
def validar(bronce, plata, tablas, clave, cfg, fk_rotas) -> list[dict]:
    v = []

    def chequeo(nombre, ok, detalle):
        v.append({"validacion": nombre, "ok": bool(ok), "detalle": detalle})

    faltan = [c for c in cfg["tipos"] if c not in bronce.columns]
    chequeo("Columnas esperadas en el archivo", not faltan, "Faltan: " + ", ".join(faltan) if faltan else "Están todas")
    obj = cfg.get("objetivo")
    if obj and obj in plata:
        chequeo("Objetivo sin vacíos", plata[obj].notna().all(), f"{int(plata[obj].isna().sum())} vacíos en {obj}")
    dup = int(plata.astype(str).duplicated().sum())
    chequeo("Sin filas duplicadas en plata", dup == 0, f"{dup} duplicadas")
    rell = [c for c in cfg["limpieza"].get("rellenar", {}) if c in plata]
    vac = int(plata[rell].isna().sum().sum()) if rell else 0
    chequeo("Columnas rellenadas sin vacíos", vac == 0, f"{vac} vacíos en {len(rell)} columnas")
    fuera = sum(int(((plata[c] < lo) | (plata[c] > hi)).sum()) for c, (lo, hi) in cfg["limpieza"].get("acotar", {}).items() if c in plata)
    chequeo("Valores acotados dentro del rango", fuera == 0, f"{fuera} fuera de rango")
    h = tablas["hechos"]
    chequeo("Llave de hechos única", h[clave].is_unique and h[clave].notna().all(), f"Llave: {clave}")
    chequeo("Hechos conservan todas las filas de plata", len(h) == len(plata), f"{len(h)} de {len(plata)}")
    huerfanas = 0
    for c in cfg["modelo_estrella"]["dimensiones"]:
        huerfanas += int((~h[f"id_{c}"].dropna().isin(tablas[f"dim_{c}"][f"id_{c}"])).sum())
    chequeo("Integridad referencial hechos → dimensiones", huerfanas == 0 and not fk_rotas,
            f"{huerfanas} llaves sin dimensión; {len(fk_rotas)} errores en SQLite")
    fcol = cfg["modelo_estrella"].get("fecha")
    if fcol:
        sin = int((~h[fcol].dropna().isin(tablas["dim_fecha"]["fecha"])).sum())
        chequeo("Fechas dentro del calendario", sin == 0, f"{sin} fechas sin calendario")
    return v


def main() -> int:
    t0 = time.time()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    log(f"Proyecto «{cfg['nombre']}»")
    bronce = extraer(cfg)
    log(f"Bronce: {len(bronce):,} filas y {bronce.shape[1]} columnas desde {cfg['fuente']}")
    plata, registro = limpiar(tipar(bronce, cfg), cfg)
    for r in registro:
        log("  · " + r)
    (RAIZ / "datos/plata").mkdir(parents=True, exist_ok=True)
    plata.to_csv(RAIZ / "datos/plata/datos_limpios.csv", index=False, encoding="utf-8-sig", date_format="%Y-%m-%d")
    log(f"Plata: {len(plata):,} filas y {plata.shape[1]} columnas")
    tablas, clave = modelar(plata, cfg)
    oro = RAIZ / "datos/oro"
    oro.mkdir(parents=True, exist_ok=True)
    for nombre, t in tablas.items():
        _para_disco(t).to_csv(oro / f"{nombre}.csv", index=False, encoding="utf-8")
    esquema = ddl(tablas, clave, cfg)
    (Path(__file__).resolve().parent / "esquema.sql").write_text(esquema, encoding="utf-8")
    fk_rotas = cargar_almacen(tablas, esquema, RAIZ / "datos/almacen.sqlite")
    log("Oro: " + ", ".join(f"{n} ({len(t):,})" for n, t in tablas.items()) + " → datos/almacen.sqlite")
    validaciones = validar(bronce, plata, tablas, clave, cfg, fk_rotas)
    for x in validaciones:
        log(f"  {'✔' if x['ok'] else '✘'} {x['validacion']}: {x['detalle']}")
    informe = {
        "ejecutado": datetime.now().isoformat(timespec="seconds"), "segundos": round(time.time() - t0, 2),
        "capas": {"bronce": {"archivo": cfg["fuente"], "filas": len(bronce), "columnas": int(bronce.shape[1])},
                  "plata": {"archivo": "datos/plata/datos_limpios.csv", "filas": len(plata), "columnas": int(plata.shape[1])},
                  "oro": {n: {"archivo": f"datos/oro/{n}.csv", "filas": len(t)} for n, t in tablas.items()}},
        "limpieza": registro, "validaciones": validaciones,
    }
    (Path(__file__).resolve().parent / "calidad.json").write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = all(x["ok"] for x in validaciones)
    log(("Listo" if ok else "Terminó con validaciones fallidas") + f" en {time.time() - t0:.1f} s")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
