"""Proyecto completo a partir de un archivo: ingeniería de datos, Excel, Power BI, notebook de EDA e informe.

Estructura que genera:

    <salida>/
      README.md                     cómo está armado y cómo usar cada parte
      datos/bronce/                 archivo original, sin tocar
      datos/plata/datos_limpios.csv datos tipados y limpios
      datos/oro/*.csv               modelo estrella (hechos + dimensiones)
      datos/almacen.sqlite          el mismo modelo estrella en una base SQL
      ingenieria/etl.py             canalización reproducible (solo necesita pandas)
      ingenieria/config.json        tipos y reglas de limpieza, editables
      ingenieria/esquema.sql        tablas, llaves y vista analítica
      ingenieria/consultas.sql      consultas de ejemplo
      ingenieria/calidad.json       validaciones de la última corrida
      excel/reporte.xlsx            reporte con fórmulas y gráficos
      powerbi/                      consultas Power Query, medidas DAX, tema y guía paso a paso
      python/eda.ipynb              EDA explicado con markdown, ya ejecutado
      informe/informe.html          informe automático de DD Insight
      ml/                           machine learning: entrenar, predecir, API, pruebas y deriva
"""
from __future__ import annotations

import inspect
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from . import analizar, datos as _datos, perfil as _perfil
from .informe import hallazgos

CUERPO_ETL = Path(__file__).with_name("_etl_cuerpo.py")


def crear_proyecto(fuente: str | Path | pd.DataFrame, salida: str | Path = "proyecto_ddinsight",
                   objetivo: str | None = "auto", semilla: int = 42, ejecutar_notebook: bool = True,
                   nombre: str | None = None, verbose: bool = False, ml: bool = True,
                   ml_rapido: bool = False) -> dict:
    """Genera el proyecto completo y devuelve un resumen con las rutas creadas."""
    from . import proyecto_cuaderno, proyecto_excel, proyecto_ml, proyecto_powerbi

    log = print if verbose else (lambda *a, **k: None)
    raiz = Path(salida)
    if raiz.exists() and any(raiz.iterdir()):
        raise FileExistsError(f"La carpeta {raiz} ya existe y no está vacía; elige otra con --salida.")
    for sub in ("datos/bronce", "datos/plata", "datos/oro", "ingenieria", "excel", "powerbi", "python", "informe"):
        (raiz / sub).mkdir(parents=True, exist_ok=True)

    # Bronce: copia exacta del archivo original
    if isinstance(fuente, pd.DataFrame):
        nombre = nombre or "datos"
        archivo = raiz / "datos/bronce" / f"{_seguro(nombre)}.csv"
        fuente.to_csv(archivo, index=False, encoding="utf-8-sig")
    else:
        fuente = Path(fuente)
        nombre = nombre or fuente.stem
        archivo = raiz / "datos/bronce" / fuente.name
        shutil.copy2(fuente, archivo)
    log(f"· Bronce: {archivo.name}")

    log("· Analizando con DD Insight (perfil, limpieza, modelo)")
    res = analizar(archivo, objetivo=objetivo, salida=None, semilla=semilla, nombre=archivo.name)
    cfg = configuracion(res, archivo.relative_to(raiz).as_posix(), nombre)
    (raiz / "ingenieria/config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    (raiz / "ingenieria/etl.py").write_text(script_etl(nombre), encoding="utf-8")

    log("· Corriendo la canalización (bronce → plata → oro → SQLite)")
    corrida = subprocess.run([sys.executable, str(raiz / "ingenieria/etl.py")], capture_output=True, text=True)
    (raiz / "ingenieria/ultima_corrida.log").write_text(corrida.stdout + corrida.stderr, encoding="utf-8")
    if corrida.returncode not in (0, 1) or not (raiz / "ingenieria/calidad.json").exists():
        raise RuntimeError("La canalización falló:\n" + corrida.stderr[-2000:])
    calidad = json.loads((raiz / "ingenieria/calidad.json").read_text(encoding="utf-8"))
    (raiz / "ingenieria/consultas.sql").write_text(consultas_sql(cfg), encoding="utf-8")

    plata = leer_plata(raiz, cfg)
    oro = {p.stem: pd.read_csv(p) for p in sorted((raiz / "datos/oro").glob("*.csv"))}

    log("· Informe HTML")
    (raiz / "informe/informe.html").write_text(res["html"], encoding="utf-8")
    m = res.get("modelo")
    if m is not None:
        import joblib
        joblib.dump(m.pipeline, raiz / "informe/modelo.joblib")

    log("· Excel")
    proyecto_excel.crear(raiz / "excel/reporte.xlsx", plata, cfg, res)
    log("· Power BI")
    proyecto_powerbi.crear(raiz / "powerbi", cfg, oro, res)
    log("· Notebook de EDA" + (" (ejecutándolo)" if ejecutar_notebook else ""))
    proyecto_cuaderno.crear(raiz / "python/eda.ipynb", cfg, res, ejecutar=ejecutar_notebook)
    resultado_ml = None
    if ml:
        resultado_ml = proyecto_ml.crear(raiz, cfg, plata, semilla=semilla, ejecutar_notebook=ejecutar_notebook,
                                         rapido=ml_rapido, log=log)
    (raiz / "requirements.txt").write_text("pandas>=2.0\nnumpy>=1.24\nscikit-learn>=1.3\nmatplotlib>=3.7\n"
                                           "openpyxl>=3.1\njupyter\n", encoding="utf-8")
    (raiz / ".gitignore").write_text(".env\n__pycache__/\n.ipynb_checkpoints/\n", encoding="utf-8")
    (raiz / "README.md").write_text(readme(cfg, res, calidad, oro, resultado_ml), encoding="utf-8")
    return {"carpeta": raiz, "config": cfg, "calidad": calidad, "resultado": res, "ml": resultado_ml}


# ── Configuración que lee la canalización ───────────────────────────────────
def configuracion(res: dict, fuente: str, nombre: str) -> dict:
    p0, datos = res["perfil_inicial"], res["datos"]
    tipos = {c.nombre: c.tipo for c in p0.columnas}
    cat_num = _categoricas_numericas(res)
    limpieza = {"quitar_filas_sin_objetivo": False, "quitar_duplicados": False, "acotar": {}, "rellenar": {}, "quitar_columnas": []}
    for a in res["acciones"]:
        if a.clave == "sin_objetivo":
            limpieza["quitar_filas_sin_objetivo"] = True
        elif a.clave == "duplicados":
            limpieza["quitar_duplicados"] = True
        elif a.clave == "acotar":
            st = p0[a.columna].stats
            limpieza["acotar"][a.columna] = [st["p01"], st["p99"]]
        elif a.clave == "imputar":
            limpieza["rellenar"][a.columna] = "mediana" if tipos[a.columna] == "num" else "moda"
        elif a.clave == "quitar":
            limpieza["quitar_columnas"].append(a.columna)
    final = {c: t for c, t in tipos.items() if c in datos.columns}
    dims = [c for c, t in final.items() if t == "cat" and datos[c].nunique() <= 200]
    fechas = [c for c, t in final.items() if t == "fecha"]
    claves = [c for c, t in final.items() if t == "id" and datos[c].notna().all() and datos[c].is_unique]
    obj, tarea, positivo = res.get("objetivo"), res.get("tarea"), None
    if obj and tarea == "clasificacion" and datos[obj].nunique() == 2:
        m = res.get("modelo")
        positivo = str(m.extra["positiva"]) if m is not None else str(datos[obj].astype(str).value_counts().index[-1])
    numericas = [c for c, t in final.items() if t == "num" and c != obj]
    m = res.get("modelo")
    if m is not None:
        orden = [v for v in m.importancia.variable if v in numericas]
        numericas = orden + [c for c in numericas if c not in orden]
    return {
        "nombre": nombre, "fuente": fuente, "generado": datetime.now().isoformat(timespec="seconds"),
        "objetivo": obj, "tarea": tarea, "positivo": positivo,
        "tipos": tipos, "categoricas_numericas": cat_num, "limpieza": limpieza,
        "modelo_estrella": {"hechos": "hechos", "clave": claves[0] if claves else None,
                            "fecha": fechas[0] if fechas else None, "dimensiones": dims},
        "numericas_principales": numericas,
    }


def _categoricas_numericas(res: dict) -> list[str]:
    """Columnas numéricas con 2 valores que DD Insight trata como categorías (0/1, 1/2…)."""
    out = []
    for c in res["perfil_inicial"].columnas:
        if c.tipo == "cat" and c.distintos <= 2 and c.top:
            if all(_perfil.a_numero(pd.Series([k])).notna().iloc[0] for k, _ in c.top):
                out.append(c.nombre)
    return out


def script_etl(nombre: str) -> str:
    """Arma ingenieria/etl.py: autocontenido, con las mismas funciones de lectura y tipado del paquete."""
    cab = f'''#!/usr/bin/env python3
"""Canalización de datos (ETL) del proyecto «{nombre}». Generada por DD Insight.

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
VACIOS = {_datos.VACIOS!r}

'''
    funciones = [inspect.getsource(_datos.cargar).replace("def cargar(", "def leer_archivo(", 1),
                 inspect.getsource(_datos._nombres_unicos), inspect.getsource(_perfil.a_numero),
                 inspect.getsource(_perfil.a_fecha), inspect.getsource(_perfil.normalizar_vacios),
                 inspect.getsource(_perfil._txt_num)]
    cuerpo = CUERPO_ETL.read_text(encoding="utf-8").split("# flake8: noqa", 1)[1]
    return cab + "\n\n".join(funciones) + cuerpo


def leer_plata(raiz: Path, cfg: dict) -> pd.DataFrame:
    """Lee la capa plata con los tipos correctos."""
    df = pd.read_csv(raiz / "datos/plata/datos_limpios.csv", encoding="utf-8-sig", dtype=object, keep_default_na=False)
    df = df.replace("", np.nan)
    for c in df.columns:
        t = cfg["tipos"].get(c)
        if t == "num":
            df[c] = pd.to_numeric(df[c], errors="coerce")
        elif t == "fecha":
            df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def _seguro(texto: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in texto).strip("_") or "datos"


def consultas_sql(cfg: dict) -> str:
    est, obj, pos = cfg["modelo_estrella"], cfg.get("objetivo"), cfg.get("positivo")
    q = lambda x: '"' + x + '"'
    out = ["-- Consultas de ejemplo sobre datos/almacen.sqlite",
           "-- Ábrelo con DB Browser for SQLite, DBeaver, o en Python: sqlite3.connect('datos/almacen.sqlite')", ""]
    out += ["-- 1. Cuántos registros hay en cada tabla",
            "SELECT 'hechos' AS tabla, COUNT(*) AS filas FROM hechos"
            + "".join(f"\nUNION ALL SELECT 'dim_{d}', COUNT(*) FROM {q('dim_' + d)}" for d in est["dimensiones"]) + ";", ""]
    medida = f"ROUND(AVG({q(obj + '_flag')}) * 100, 1) AS tasa_{_seguro(obj)}_pct" if pos else "COUNT(*) AS registros"
    num = (cfg.get("numericas_principales") or [None])[0]
    for i, d in enumerate([d for d in est["dimensiones"] if d != obj][:3], start=2):
        prom = f", ROUND(AVG({q(num)}), 2) AS promedio_{_seguro(num)}" if num else ""
        out += [f"-- {i}. Indicadores por {d}",
                f"SELECT {q(d)}, COUNT(*) AS registros, {medida}{prom}\nFROM vista_analitica\nGROUP BY {q(d)}\nORDER BY registros DESC;", ""]
    if est.get("fecha"):
        out += ["-- Tendencia mensual",
                f"SELECT anio_mes, COUNT(*) AS registros, {medida}\nFROM vista_analitica\nGROUP BY anio_mes\nORDER BY anio_mes;", ""]
    return "\n".join(out)


def _mil(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def _md(texto: str) -> str:
    return texto.replace("<b>", "**").replace("</b>", "**")


def readme(cfg: dict, res: dict, calidad: dict, oro: dict, resultado_ml: dict | None = None) -> str:
    p0, p = res["perfil_inicial"], res["perfil"]
    est, obj = cfg["modelo_estrella"], cfg.get("objetivo")
    ok = sum(v["ok"] for v in calidad["validaciones"])
    m = res.get("modelo")
    lineas = [
        f"# Proyecto de datos: {cfg['nombre']}", "",
        f"Generado con DD Insight el {datetime.now():%d/%m/%Y}. Parte de `{cfg['fuente']}` "
        f"({_mil(p0.n)} filas y {p0.m} columnas) y llega a un modelo estrella, un reporte en Excel, "
        "un kit para Power BI, un notebook de EDA y un informe HTML.", "",
        "## Resultados principales", "",
        *[f"- {_md(t)}" for _, t in hallazgos(res)], "",
        "## Estructura", "", "```",
        "datos/bronce/           archivo original, sin tocar",
        "datos/plata/            datos tipados y limpios",
        "datos/oro/              modelo estrella en CSV (para Power BI)",
        "datos/almacen.sqlite    el mismo modelo estrella en SQL",
        "ingenieria/             canalización ETL, reglas, esquema, consultas y validaciones",
        "excel/reporte.xlsx      reporte con fórmulas y gráficos",
        "powerbi/                guía, consultas Power Query, medidas DAX y tema",
        "python/eda.ipynb        análisis exploratorio explicado paso a paso",
        "informe/informe.html    informe automático",
        *(["ml/                    proyecto de machine learning: entrenamiento, predicción, API, pruebas y monitoreo"] if resultado_ml else []),
        "```", "",
        "## 1. Ingeniería de datos", "",
        "La canalización sigue la arquitectura medallón: **bronce** guarda el archivo tal como llegó, "
        "**plata** tiene los datos tipados y limpios, y **oro** organiza todo en un modelo estrella.", "",
        f"- Tabla de hechos `hechos` ({_mil(len(oro['hechos']))} filas), con llave `{oro['hechos'].columns[0]}`.",
        *[f"- Dimensión `dim_{d}` ({len(oro['dim_' + d])} valores)." for d in est["dimensiones"]],
        *([f"- Calendario `dim_fecha` ({len(oro['dim_fecha'])} días) a partir de `{est['fecha']}`."] if est.get("fecha") else []),
        f"- {ok} de {len(calidad['validaciones'])} validaciones pasaron en la última corrida (ver `ingenieria/calidad.json`).", "",
        "Para volver a correrla, desde esta carpeta:", "", "```bash", "pip install -r requirements.txt",
        "python ingenieria/etl.py", "```", "",
        "Las reglas de tipos y limpieza están en `ingenieria/config.json`. Si reemplazas el archivo de bronce por "
        "una versión nueva con las mismas columnas, la canalización la procesa igual.", "",
        "Limpieza aplicada:", "", *[f"- {r}" for r in calidad["limpieza"]], "",
        "## 2. Excel", "",
        "`excel/reporte.xlsx` trae los datos limpios en una tabla con filtros, el diccionario de datos, "
        "indicadores y segmentos calculados con fórmulas (cambian si editas la hoja Datos), correlaciones y el resumen del modelo.", "",
        "## 3. Power BI", "",
        "Abre `powerbi/GUIA_POWERBI.md` y sigue los pasos: cargas las tablas de `datos/oro`, revisas las relaciones, "
        "pegas las medidas de `medidas.dax` e importas el tema `tema_dd.json`. Toma unos diez minutos.", "",
        "## 4. Python (EDA)", "",
        "`python/eda.ipynb` explica cada paso en markdown: calidad, limpieza, análisis univariado y bivariado, "
        "correlaciones" + (", tendencia" if est.get("fecha") else "") + (", modelo base" if m is not None else "")
        + " y conclusiones. Ya viene ejecutado; para correrlo de nuevo:", "",
        "```bash", "jupyter notebook python/eda.ipynb", "```", "",
    ]
    if obj:
        lineas += ["## Objetivo del análisis", "",
                   f"Se analizó `{obj}` como variable objetivo ({res.get('tarea') or 'sin modelo'})."
                   + (f" El mejor modelo fue **{m.mejor}**." if m is not None else ""), ""]
    if resultado_ml:
        mt = resultado_ml["metadatos"]
        claves = [k for k in ("auc", "f1", "recall", "f1_macro", "r2", "mae") if k in mt["metricas_prueba"]][:3]
        lineas += ["## 5. Machine learning", "",
                   f"`ml/` es un proyecto de machine learning completo para predecir `{obj}`: búsqueda de hiperparámetros con "
                   "validación cruzada, " + ("umbral elegido sin tocar la prueba, " if mt.get("umbral") is not None else "")
                   + "intervalos de confianza, explicación del modelo, análisis por segmento, scripts de entrenamiento y "
                   "predicción, API con FastAPI, pruebas, Docker y monitoreo de deriva.", "",
                   f"- Modelo elegido: **{mt['modelo']}**.",
                   *[f"- {k} en prueba: {mt['metricas_prueba'][k]:.3f}".replace(".", ",") for k in claves], "",
                   "Empieza por `ml/README_ML.md` y `ml/notebooks/modelado.ipynb`.", ""]
    lineas += ["## 6. Equipo de IA (ChatGPT y Gemini)", "",
               "Con tus claves en un archivo `.env` (`OPENAI_API_KEY` y/o `GEMINI_API_KEY`), desde esta carpeta:", "",
               "```bash", "ddinsight ia .                                   # análisis, revisión cruzada e informe en ia/",
               'ddinsight preguntar . "¿Qué segmento tiene la tasa más alta?"', "```", "",
               "Las IAs reciben un resumen estadístico del proyecto, no las filas de tus datos, y DD Insight verifica "
               "que las cifras del informe salgan de ese resumen. `.env` ya está en `.gitignore`.", ""]
    lineas += [f"Calidad de datos: {p0.calidad}/100 al inicio y {p.calidad}/100 después de la limpieza.", ""]
    return "\n".join(lineas)
