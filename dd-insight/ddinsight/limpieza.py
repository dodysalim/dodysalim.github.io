"""Sugerencias de limpieza con su razón, y su aplicación con registro."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .perfil import Perfil


def _f(x: float) -> str:
    """Número con formato local: 3.282,99"""
    return f"{x:,.2f}".replace(",", "\u202f").replace(".", ",").replace("\u202f", ".")

OBJETIVOS = ("target", "objetivo", "label", "etiqueta", "clase", "class", "y", "mora", "default", "incumplimiento",
             "churn", "abandono", "fraude", "fraud", "aprobado", "resultado", "outcome", "survived", "precio",
             "price", "venta", "ventas", "sales", "salario", "salary")


@dataclass
class Accion:
    clave: str
    columna: str | None
    texto: str
    razon: str


def adivinar_objetivo(perfil: Perfil) -> str | None:
    ok = [c for c in perfil.columnas if c.tipo in ("num", "cat") and c.distintos >= 2
          and not (c.tipo == "cat" and c.distintos > 30)]
    for c in ok:
        if c.nombre.lower() in OBJETIVOS:
            return c.nombre
    for c in ok:
        if any(o in c.nombre.lower() for o in OBJETIVOS if len(o) > 3):
            return c.nombre
    for c in reversed(ok):
        if c.tipo == "cat" and c.distintos <= 10:
            return c.nombre
    return ok[-1].nombre if ok else None


def sugerir(perfil: Perfil, objetivo: str | None = None) -> list[Accion]:
    acc: list[Accion] = []
    if objetivo and perfil[objetivo].vacios:
        acc.append(Accion("sin_objetivo", objetivo, f"Quitar {perfil[objetivo].vacios} filas sin valor en «{objetivo}»",
                          "Sin el objetivo esas filas no sirven para entrenar ni evaluar."))
    if perfil.duplicados:
        acc.append(Accion("duplicados", None, f"Eliminar {perfil.duplicados} filas duplicadas",
                          "Son copias exactas; inflan conteos y hacen que el modelo parezca mejor."))
    for c in perfil.columnas:
        st = c.stats
        if c.nombre == objetivo:
            if c.tipo == "num" and st.get("extremos") and st["p99"] > st["p01"]:
                acc.append(Accion("acotar", c.nombre, f"Acotar los extremos del objetivo «{c.nombre}» a {_f(st['p01'])} – {_f(st['p99'])}",
                                  f"{st['extremos']} valores extremos dominarían el error del modelo de regresión."))
            continue
        if c.tipo == "const":
            acc.append(Accion("quitar", c.nombre, f"Quitar la columna «{c.nombre}»",
                              "Tiene un solo valor; no aporta información." if c.vacios < c.n else "Está vacía."))
            continue
        if c.pct_vacios > 0.6:
            acc.append(Accion("quitar", c.nombre, f"Quitar la columna «{c.nombre}»",
                              f"Le falta el {c.pct_vacios:.0%} de los valores."))
            continue
        if c.tipo == "num" and st.get("extremos") and st["p99"] > st["p01"]:
            acc.append(Accion("acotar", c.nombre, f"Acotar los atípicos de «{c.nombre}» a {_f(st['p01'])} – {_f(st['p99'])}",
                              f"{st['extremos']} valores extremos (más de 3 rangos intercuartílicos); se conservan las filas."))
        if c.vacios and c.tipo == "num":
            acc.append(Accion("imputar", c.nombre, f"Rellenar los vacíos de «{c.nombre}» ({c.vacios}) con la mediana",
                              "La mediana no se deja arrastrar por los extremos."))
        elif c.vacios and c.tipo == "cat" and c.top:
            acc.append(Accion("imputar", c.nombre, f"Rellenar los vacíos de «{c.nombre}» ({c.vacios}) con «{c.top[0][0]}»",
                              "Es el valor más frecuente (la moda)."))
    return acc


def limpiar(df: pd.DataFrame, perfil: Perfil, acciones: list[Accion]) -> tuple[pd.DataFrame, list[str]]:
    """Aplica las acciones sobre el DataFrame tipado y devuelve (df_limpio, registro)."""
    df = df.copy()
    log: list[str] = []
    for a in acciones:
        if a.clave == "sin_objetivo":
            antes = len(df)
            df = df[df[a.columna].notna()]
            log.append(f"Se quitaron {antes - len(df)} filas sin valor en el objetivo.")
    if any(a.clave == "duplicados" for a in acciones):
        antes = len(df)
        df = df[~df.astype(str).duplicated()]
        log.append(f"Se eliminaron {antes - len(df)} filas duplicadas.")
    for a in acciones:
        if a.clave == "acotar":
            st = perfil[a.columna].stats
            s = df[a.columna]
            nuevo = s.clip(st["p01"], st["p99"])
            log.append(f"«{a.columna}»: {int((nuevo != s).sum() - (s.isna().sum()))} valores acotados entre {_f(st['p01'])} y {_f(st['p99'])}.")
            df[a.columna] = nuevo
    for a in acciones:
        if a.clave == "imputar":
            s = df[a.columna]
            relleno = s.median() if perfil.tipo(a.columna) == "num" else s.mode().iloc[0]
            log.append(f"«{a.columna}»: {int(s.isna().sum())} vacíos rellenados con {_f(relleno) if isinstance(relleno, float) else relleno}.")
            df[a.columna] = s.fillna(relleno)
    quitar = [a.columna for a in acciones if a.clave == "quitar"]
    if quitar:
        df = df.drop(columns=quitar)
        log.append(f"Se quitaron {len(quitar)} columnas: {', '.join(quitar)}.")
    if not log:
        log.append("No se aplicó ningún cambio.")
    return df.reset_index(drop=True), log
