"""DD Insight: un proyecto de ciencia de datos completo a partir de un archivo."""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd

from . import exploracion, informe, limpieza, modelo
from .datos import cargar, datos_ejemplo
from .perfil import perfilar

__version__ = "1.1.0"
__all__ = ["analizar", "crear_proyecto", "cargar", "datos_ejemplo", "perfilar", "__version__"]


def analizar(fuente: str | Path | pd.DataFrame, objetivo: str | None = "auto", salida: str | Path | None = "resultados_ddinsight",
             limpiar: bool = True, entrenar: bool = True, semilla: int = 42, muestra: int | None = 50000,
             nombre: str | None = None, verbose: bool = False) -> dict:
    """Corre todo el flujo: perfil, limpieza, exploración, modelo e informe.

    fuente: ruta a CSV/Excel/JSON/Parquet o un DataFrame.
    objetivo: columna a predecir; "auto" la adivina y None solo explora.
    salida: carpeta donde se guardan informe.html, datos_limpios.csv, resumen.json y modelo.joblib.
    """
    log = print if verbose else (lambda *a, **k: None)
    if isinstance(fuente, pd.DataFrame):
        crudo, nombre = fuente.copy(), nombre or "DataFrame"
    else:
        crudo, nombre = cargar(fuente), nombre or Path(fuente).name
    log(f"· Perfilando {len(crudo):,} filas y {crudo.shape[1]} columnas")
    perfil0, tipado = perfilar(crudo)
    if objetivo == "auto":
        objetivo = limpieza.adivinar_objetivo(perfil0)
    elif objetivo is not None and objetivo not in tipado.columns:
        raise KeyError(f"La columna objetivo «{objetivo}» no existe. Columnas: {', '.join(tipado.columns)}")
    acciones = limpieza.sugerir(perfil0, objetivo) if limpiar else []
    log(f"· Limpieza: {len(acciones)} acciones")
    limpio, registro = limpieza.limpiar(tipado, perfil0, acciones)
    tipos = {c.nombre: c.tipo for c in perfil0.columnas if c.nombre in limpio.columns}
    perfil1 = _reperfilar(limpio, tipos)
    corr = exploracion.correlaciones(limpio, tipos)
    res = {"nombre": nombre, "objetivo": objetivo, "perfil_inicial": perfil0, "perfil": perfil1, "datos": limpio,
           "acciones": acciones, "registro": registro, "correlacion": corr, "pares": exploracion.pares(corr)}
    if objetivo:
        tarea = modelo.tipo_tarea(limpio[objetivo], tipos[objetivo])
        res["tarea"] = tarea
        res["relacion"] = exploracion.relacion_objetivo(limpio, tipos, objetivo, tarea) if tarea else None
        if entrenar and tarea:
            log(f"· Entrenando modelos de {tarea} para «{objetivo}»")
            res["modelo"] = modelo.entrenar(limpio, tipos, objetivo, semilla=semilla, muestra=muestra)
    res["html"] = informe.generar(res)
    if salida:
        _guardar(res, Path(salida))
        log(f"· Resultados en {Path(salida).resolve()}")
    return res


def _reperfilar(df: pd.DataFrame, tipos: dict[str, str]):
    """Perfila el DataFrame limpio conservando los tipos detectados al inicio."""
    p, _ = perfilar(df.astype({c: object for c, t in tipos.items() if t in ("cat", "id", "texto", "const")}))
    for c in p.columnas:
        if c.nombre in tipos and c.tipo != tipos[c.nombre] and tipos[c.nombre] in ("cat", "num", "fecha"):
            c.tipo = tipos[c.nombre]
    return p


def _guardar(res: dict, carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "informe.html").write_text(res["html"], encoding="utf-8")
    res["datos"].to_csv(carpeta / "datos_limpios.csv", index=False, encoding="utf-8-sig")
    resumen = {
        "archivo": res["nombre"], "objetivo": res["objetivo"], "tarea": res.get("tarea"),
        "calidad_inicial": res["perfil_inicial"].calidad, "calidad_final": res["perfil"].calidad,
        "filas": [res["perfil_inicial"].n, res["perfil"].n], "columnas": [res["perfil_inicial"].m, res["perfil"].m],
        "limpieza": res["registro"],
        "perfil": json.loads(res["perfil_inicial"].tabla().to_json(orient="records", force_ascii=False)),
    }
    m = res.get("modelo")
    if m is not None:
        resumen["modelo"] = {"mejor": m.mejor, "metricas": json.loads(m.tabla.to_json(orient="records", force_ascii=False)),
                             "importancia": json.loads(m.importancia.head(15).to_json(orient="records", force_ascii=False)),
                             "variables": m.variables, "excluidas": m.excluidas}
        joblib.dump(m.pipeline, carpeta / "modelo.joblib")
    (carpeta / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2, default=str), encoding="utf-8")


def crear_proyecto(*args, **kwargs):
    """Proyecto completo: ETL por capas, Excel, kit de Power BI, notebook de EDA e informe. Ver ddinsight.proyecto."""
    from .proyecto import crear_proyecto as _crear
    return _crear(*args, **kwargs)
