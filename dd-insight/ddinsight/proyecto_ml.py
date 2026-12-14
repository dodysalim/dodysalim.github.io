"""Proyecto de machine learning listo para producción, dentro del proyecto completo.

Genera la carpeta ml/:

    ml/
      README_ML.md            cómo entrenar, predecir, servir y vigilar el modelo
      config_ml.json          objetivo, variables y opciones de entrenamiento (editable)
      src/comun.py            lectura, variables derivadas, validación y deriva
      src/entrenar.py         búsqueda de hiperparámetros, umbral, evaluación y explicación
      src/predecir.py         predicciones por lotes desde CSV o Excel
      src/monitoreo.py        deriva de datos (PSI) y desempeño con datos nuevos
      src/api.py              API con FastAPI
      tests/test_modelo.py    pruebas del modelo y de la API
      notebooks/modelado.ipynb  el modelado explicado con markdown, ya ejecutado
      modelos/                modelo.joblib, metadatos, referencia y tarjeta del modelo
      reportes/ figuras/ experimentos/
      Dockerfile, requirements_ml.txt
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

PLANTILLA = Path(__file__).with_name("plantilla_ml")
FUENTES = ("comun.py", "entrenar.py", "predecir.py", "monitoreo.py", "api.py")


def configuracion(cfg: dict, plata: pd.DataFrame, semilla: int = 42) -> dict | None:
    obj, tarea = cfg.get("objetivo"), cfg.get("tarea")
    if not obj or tarea not in ("clasificacion", "regresion") or obj not in plata.columns:
        return None
    tipos = cfg["tipos"]
    catnum = set(cfg.get("categoricas_numericas", []))
    cols = [c for c in plata.columns if c != obj]
    numericas = [c for c in cols if tipos.get(c) == "num" and c not in catnum]
    categoricas = [c for c in cols if (tipos.get(c) == "cat" or c in catnum) and plata[c].nunique() <= 100]
    fechas = [c for c in cols if tipos.get(c) == "fecha"]
    usadas = set(numericas + categoricas + fechas)
    excluidas = {c: ("identificador" if tipos.get(c) == "id" else "texto libre" if tipos.get(c) == "texto"
                     else "más de 100 categorías" if tipos.get(c) == "cat" else tipos.get(c) or "sin tipo")
                 for c in cols if c not in usadas}
    ref = None
    if fechas:
        f = pd.to_datetime(plata[fechas[0]], errors="coerce").min()
        ref = None if pd.isna(f) else f.date().isoformat()
    n = len(plata)
    return {
        "nombre": cfg["nombre"], "datos": "datos/plata/datos_limpios.csv",
        "objetivo": obj, "tarea": tarea, "positivo": cfg.get("positivo"),
        "numericas": numericas, "categoricas": categoricas, "fechas": fechas, "fecha_referencia": ref,
        "excluidas": excluidas,
        "semilla": semilla, "prueba": 0.2, "cv": 5, "particion": "aleatoria",
        "busqueda_iteraciones": 12 if n <= 20000 else 8, "max_filas": 300000, "max_filas_busqueda": 20000,
        "criterio_umbral": "f1", "recall_minimo": 0.7, "curva_aprendizaje": n <= 200000,
        "_ayuda": {
            "particion": "aleatoria o temporal (temporal deja las fechas más recientes para prueba)",
            "criterio_umbral": "f1 (equilibrio) o recall (asegura recall_minimo y maximiza la precisión)",
            "busqueda_iteraciones": "combinaciones de hiperparámetros por modelo; más es más lento y a veces mejor",
        },
    }


def crear(raiz: Path, cfg: dict, plata: pd.DataFrame, semilla: int = 42, ejecutar_notebook: bool = True,
          rapido: bool = False, log=lambda *a, **k: None) -> dict | None:
    cml = configuracion(cfg, plata, semilla)
    if cml is None:
        log("· Sin proyecto de ML: no hay una columna objetivo para predecir")
        return None
    raiz = Path(raiz).resolve()
    ml = raiz / "ml"
    for sub in ("src", "tests", "notebooks", "modelos", "reportes", "figuras", "experimentos"):
        (ml / sub).mkdir(parents=True, exist_ok=True)
    for f in FUENTES:
        shutil.copy2(PLANTILLA / f, ml / "src" / f)
    shutil.copy2(PLANTILLA / "test_modelo.py", ml / "tests" / "test_modelo.py")
    (ml / "config_ml.json").write_text(json.dumps(cml, ensure_ascii=False, indent=2), encoding="utf-8")
    (ml / "requirements_ml.txt").write_text(
        "pandas>=2.0\nnumpy>=1.24\nscipy>=1.10\nscikit-learn>=1.3\nmatplotlib>=3.7\njoblib>=1.3\nopenpyxl>=3.1\n"
        "fastapi>=0.110\nuvicorn>=0.27\nhttpx>=0.27\npytest>=7\n", encoding="utf-8")
    (ml / "Dockerfile").write_text(DOCKERFILE, encoding="utf-8")

    log("· Machine learning: búsqueda de hiperparámetros, umbral, evaluación y explicación")
    orden = [sys.executable, str(ml / "src/entrenar.py")] + (["--rapido"] if rapido else [])
    corrida = subprocess.run(orden, capture_output=True, text=True, cwd=raiz)
    (ml / "experimentos/ultima_corrida.log").write_text(corrida.stdout + corrida.stderr, encoding="utf-8")
    if corrida.returncode != 0:
        raise RuntimeError("El entrenamiento falló:\n" + corrida.stderr[-2500:])
    meta = json.loads((ml / "modelos/metadatos.json").read_text(encoding="utf-8"))

    log("· Notebook de modelado" + (" (ejecutándolo)" if ejecutar_notebook else ""))
    _notebook(ml / "notebooks/modelado.ipynb", cml, meta, ejecutar_notebook)
    (ml / "README_ML.md").write_text(readme_ml(cml, meta), encoding="utf-8")
    return {"config": cml, "metadatos": meta}


DOCKERFILE = """# Imagen para servir el modelo con la API
# Construir (desde la carpeta del proyecto): docker build -f ml/Dockerfile -t modelo-ddinsight .
# Correr: docker run -p 8000:8000 modelo-ddinsight   →  http://localhost:8000/docs
FROM python:3.12-slim
WORKDIR /app
COPY ml/requirements_ml.txt ml/requirements_ml.txt
RUN pip install --no-cache-dir -r ml/requirements_ml.txt
COPY ml/config_ml.json ml/config_ml.json
COPY ml/src ml/src
COPY ml/modelos ml/modelos
EXPOSE 8000
CMD ["uvicorn", "api:app", "--app-dir", "ml/src", "--host", "0.0.0.0", "--port", "8000"]
"""


def _n(v, d=3):
    return "—" if v is None else f"{v:.{d}f}".replace(".", ",")


def readme_ml(cml: dict, meta: dict) -> str:
    m, ic = meta["metricas_prueba"], meta["intervalos_95"]
    principales = [k for k in ("auc", "auc_pr", "f1", "recall", "precision", "f1_macro", "exactitud_balanceada",
                               "r2", "mae", "rmse") if k in m][:5]
    filas = [f"| {k} | {_n(m[k])} | " + (f"{_n(ic[k][0])} – {_n(ic[k][1])}" if k in ic else "—") + " |" for k in principales]
    ejemplo_umbral = (f"\nEl umbral de **{_n(meta['umbral'], 2)}** se eligió con predicciones fuera de pliegue (sin mirar la prueba). "
                      "Para cambiarlo sin reentrenar: `python ml/src/predecir.py nuevos.csv --umbral 0.4`. "
                      "La tabla `reportes/umbral.csv` muestra precisión, recall y casos marcados para cada umbral.\n"
                      if meta.get("umbral") is not None else "")
    exc = ", ".join(f"`{c}` ({r})" for c, r in cml["excluidas"].items()) or "ninguna"
    return f"""# Machine learning: {cml['nombre']}

Generado con DD Insight el {datetime.now():%d/%m/%Y}. Predice **`{cml['objetivo']}`**
({'clasificación' if cml['tarea'] == 'clasificacion' else 'regresión'}{f", clase positiva `{meta['positivo']}`" if meta.get('positivo') else ''}).

## Resultado

Modelo elegido: **{meta['modelo']}**, con {meta['metrica_cv']} de {_n(meta['cv_media'])} en validación cruzada.
En la partición de prueba ({meta['filas_prueba']} filas que el modelo nunca vio):

| Métrica | Valor | Intervalo 95 % |
|---|---|---|
{chr(10).join(filas)}

El modelo de referencia, que no aprende nada, obtiene {_coma(meta['referencia_prueba'])}.
{ejemplo_umbral}
La tarjeta completa del modelo está en [`modelos/TARJETA_MODELO.md`](modelos/TARJETA_MODELO.md) y el análisis
explicado paso a paso en [`notebooks/modelado.ipynb`](notebooks/modelado.ipynb).

## Cómo está hecho

1. **Datos:** parte de la capa plata (`{cml['datos']}`). Las fechas se convierten en año, mes, día de la semana
   y días transcurridos. Variables excluidas: {exc}.
2. **Partición:** {int(cml['prueba'] * 100)} % para prueba, separado antes de todo lo demás ({cml['particion']}).
3. **Preprocesamiento dentro del pipeline:** imputación (mediana con indicador de vacío, o categoría "(vacío)"),
   escalado y one-hot con categorías raras agrupadas. Se ajusta solo con entrenamiento, así no hay fuga de información.
4. **Modelos:** referencia, {'regresión logística' if cml['tarea'] == 'clasificacion' else 'regresión Ridge'}, bosque aleatorio y gradient boosting,
   cada uno con búsqueda aleatoria de {cml['busqueda_iteraciones']} combinaciones de hiperparámetros y validación cruzada de {cml['cv']} pliegues.
   {'Las clases desbalanceadas se compensan con pesos.' if cml['tarea'] == 'clasificacion' else ''}
5. **Elección:** gana el mejor puntaje en validación cruzada; la prueba se usa una sola vez, al final.
6. **Evaluación:** métricas en prueba con intervalos de confianza por bootstrap, {'curvas ROC y precisión-recall, calibración, matriz de confusión' if meta.get('umbral') is not None else 'matriz de confusión' if cml['tarea'] == 'clasificacion' else 'real frente a predicción y residuos'} y curva de aprendizaje.
7. **Explicación:** importancia por permutación, dependencia parcial y desempeño por segmento (`reportes/segmentos.csv`).

## Uso

Desde la carpeta del proyecto:

```bash
pip install -r ml/requirements_ml.txt

python ml/src/entrenar.py                       # vuelve a entrenar (registra el experimento)
python ml/src/entrenar.py --iteraciones 30      # búsqueda más amplia
python ml/src/predecir.py nuevos.csv            # predicciones por lotes → nuevos_predicciones.csv
python ml/src/monitoreo.py nuevos.csv           # deriva de los datos nuevos frente al entrenamiento
python -m pytest ml/tests -q                    # pruebas del modelo y de la API
uvicorn api:app --app-dir ml/src --port 8000    # API → http://localhost:8000/docs
```

Con Docker:

```bash
docker build -f ml/Dockerfile -t modelo-{_slug(cml['nombre'])} .
docker run -p 8000:8000 modelo-{_slug(cml['nombre'])}
```

Ejemplo de llamada a la API:

```bash
curl -X POST http://localhost:8000/predecir -H "Content-Type: application/json" \\
     -d '{{"registros": [{{{', '.join(f'"{c}": ...' for c in (cml['numericas'] + cml['categoricas'])[:3])}}}]}}'
```

## Archivos

| Carpeta | Qué hay |
|---|---|
| `config_ml.json` | objetivo, variables, partición, búsqueda y criterio del umbral; edítalo y vuelve a entrenar |
| `src/` | código del proyecto: `entrenar.py`, `predecir.py`, `monitoreo.py`, `api.py` y `comun.py` |
| `modelos/` | `modelo.joblib`, `metadatos.json`, `referencia.json` (para la deriva) y `TARJETA_MODELO.md` |
| `reportes/` | comparación de modelos, importancia, segmentos, umbral, predicciones de prueba y métricas |
| `figuras/` | gráficos de la evaluación |
| `experimentos/registro.csv` | una fila por cada entrenamiento, con parámetros, métricas y huella de los datos |
| `tests/` | pruebas con pytest |
| `notebooks/modelado.ipynb` | el modelado explicado con markdown |
"""


def _coma(t: str) -> str:
    import re
    return re.sub(r"(\d)\.(\d)", r"\1,\2", t)


def _slug(t: str) -> str:
    import re
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:40] or "modelo"


# ── Notebook de modelado ────────────────────────────────────────────────────
def _celdas(cml: dict, meta: dict) -> list[tuple[str, str]]:
    C: list[tuple[str, str]] = []
    md = lambda t: C.append(("md", t))
    py = lambda t: C.append(("py", t))
    binaria, tarea = meta.get("umbral") is not None, cml["tarea"]
    md(f"""# Modelado: predicción de `{cml['objetivo']}`

**Proyecto:** {cml['nombre']} · generado con DD Insight el {datetime.now():%d/%m/%Y}

Este notebook explica el modelo que entrena `ml/src/entrenar.py`. No vuelve a entrenar: lee el modelo y los
reportes guardados, para que lo que ves aquí sea exactamente lo que usan la API y las predicciones por lotes.
Para reentrenar, corre `python ml/src/entrenar.py` desde la carpeta del proyecto y vuelve a ejecutar este notebook.

**Contenido**
1. Configuración y datos
2. Cómo se evitó la fuga de información
3. Comparación de modelos
4. Resultado en prueba
{"5. Elección del umbral" if binaria else "5. Errores del modelo"}
6. Qué variables pesan
7. Desempeño por segmento
8. Usar el modelo
9. Vigilar la deriva
10. Conclusiones""")
    py("""import json, sys
from pathlib import Path
import pandas as pd
from IPython.display import Image, Markdown, display

ML = Path.cwd().parent if Path.cwd().name == "notebooks" else Path("ml").resolve()
sys.path.insert(0, str(ML / "src"))
import comun as C
from predecir import cargar, predecir

pd.set_option("display.float_format", lambda v: f"{v:,.4f}")
cfg = C.leer_config()
meta = json.loads((ML / "modelos/metadatos.json").read_text(encoding="utf-8"))
metricas = json.loads((ML / "reportes/metricas.json").read_text(encoding="utf-8"))
figura = lambda nombre: display(Image(filename=str(ML / "figuras" / nombre)))""")
    md("## 1. Configuración y datos\n\nLas opciones de entrenamiento viven en `ml/config_ml.json`. "
       "Las variables excluidas no aportan al modelo (identificadores, texto libre o constantes).")
    py("""datos = C.leer_datos(cfg)
print(f"Filas: {len(datos):,} · objetivo: {cfg['objetivo']} ({cfg['tarea']})")
print("Numéricas:", ", ".join(cfg["numericas"]) or "—")
print("Categóricas:", ", ".join(cfg["categoricas"]) or "—")
print("Fechas:", ", ".join(cfg["fechas"]) or "—")
print("Excluidas:", ", ".join(f"{c} ({r})" for c, r in cfg["excluidas"].items()) or "—")
datos[cfg["objetivo"]].value_counts(normalize=True).round(3) if cfg["tarea"] == "clasificacion" else datos[cfg["objetivo"]].describe()""")
    md("""## 2. Cómo se evitó la fuga de información

- La partición de **prueba** se separa primero y solo se usa al final, una vez.
- La imputación, el escalado y la codificación están **dentro del pipeline**: en cada pliegue de la validación
  cruzada se ajustan solo con los datos de entrenamiento de ese pliegue.
- El modelo se **elige** por su puntaje en validación cruzada, no por la prueba.""" +
       ("\n- El **umbral** se elige con predicciones fuera de pliegue del entrenamiento, no con la prueba." if binaria else "") +
       "\n\nRevisa igualmente que ninguna variable de entrada se conozca solo después del resultado.")
    md("## 3. Comparación de modelos\n\nCada modelo pasó por una búsqueda aleatoria de hiperparámetros. "
       "La fila **Referencia** es un modelo que no aprende nada: cualquier modelo útil debe superarla con claridad.")
    py("""tabla = pd.read_csv(ML / "reportes/comparacion_modelos.csv")
display(tabla[["modelo", "cv_media", "cv_desv", "parametros", "segundos", "elegido"]])
figura("01_comparacion_modelos.png")""")
    md("## 4. Resultado en prueba\n\nEl intervalo del 95 % sale de remuestrear la prueba 300 veces: "
       "muestra cuánto podría variar la métrica con otra muestra de datos.")
    py("""ic = metricas["intervalos_95"]
pd.DataFrame([{"métrica": k, "valor": v, "ic95_bajo": ic.get(k, [None, None])[0], "ic95_alto": ic.get(k, [None, None])[1],
               "referencia": metricas["referencia"].get(k)} for k, v in metricas["prueba"].items()])""")
    if binaria:
        py('figura("02_roc.png"); figura("03_precision_recall.png")')
        md("La **curva ROC** resume qué tan bien ordena el modelo los casos (AUC = 0,5 es azar). "
           "La **curva precisión-recall** es más honesta cuando la clase positiva es poco frecuente: "
           "la línea gris es lo que lograría el azar.")
        py('figura("05_calibracion.png"); figura("06_matriz_confusion.png")')
        md("La **calibración** compara la probabilidad que da el modelo con lo que pasó en realidad. Como el modelo "
           "compensa el desbalance de clases, sus probabilidades tienden a ser más altas que la frecuencia real: "
           "úsalas para ordenar casos, no como probabilidad exacta, salvo que las recalibres.")
        md("## 5. Elección del umbral\n\nEl modelo da una probabilidad; el umbral decide desde cuándo marcar un caso. "
           "Subirlo da más precisión y menos recall; bajarlo, lo contrario. La tabla muestra algunos puntos.")
        py("""u = pd.read_csv(ML / "reportes/umbral.csv")
print(f"Umbral elegido: {meta['umbral']:.2f} (criterio: {cfg['criterio_umbral']})")
display(u[u["umbral"].isin([0.2, 0.3, 0.4, 0.5, 0.6, 0.7, meta["umbral"]])].drop_duplicates())
figura("04_umbral.png")""")
    elif tarea == "clasificacion":
        py('figura("06_matriz_confusion.png")')
        md("## 5. Errores del modelo\n\nLa diagonal de la matriz son aciertos; fuera de ella, qué clases se confunden entre sí.")
        py("""p = pd.read_csv(ML / "reportes/predicciones_prueba.csv")
pd.crosstab(p["real"], p["prediccion"], normalize="index").round(3)""")
    else:
        py('figura("02_real_vs_prediccion.png"); figura("03_residuos.png")')
        md("## 5. Errores del modelo\n\nSi el modelo fuera perfecto, los puntos caerían sobre la línea roja. "
           "Los residuos deberían repartirse alrededor de cero sin forma clara; un embudo indica que el error crece con el valor.")
        py("""p = pd.read_csv(ML / "reportes/predicciones_prueba.csv")
p["error_abs"] = (p["real"] - p["prediccion"]).abs()
p.sort_values("error_abs", ascending=False).head(10)""")
    md("## 6. Qué variables pesan\n\nLa **importancia por permutación** mide cuánto empeora el modelo en prueba si se "
       "mezclan al azar los valores de una variable. Una importancia cercana a cero significa que el modelo casi no la usa.")
    py("""imp = pd.read_csv(ML / "reportes/importancia.csv")
display(imp.head(10))
figura("07_importancia.png")""")
    py("""if (ML / "figuras/08_dependencia_parcial.png").exists():
    figura("08_dependencia_parcial.png")
if (ML / "figuras/09_curva_aprendizaje.png").exists():
    figura("09_curva_aprendizaje.png")""")
    md("La **dependencia parcial** muestra cómo cambia la predicción promedio al mover una variable, dejando las demás "
       "como están. La **curva de aprendizaje** indica si más datos ayudarían: si la curva de validación sigue subiendo, sí.")
    md("## 7. Desempeño por segmento\n\nUn modelo puede funcionar bien en promedio y mal en un grupo. Revisa los "
       "segmentos con resultados muy distintos antes de usarlo para decidir sobre personas.")
    py("""try:
    seg = pd.read_csv(ML / "reportes/segmentos.csv")
except pd.errors.EmptyDataError:
    seg = pd.DataFrame()
display(seg if not seg.empty else Markdown("No hay segmentos con al menos 20 filas en prueba para comparar."))""")
    md("## 8. Usar el modelo\n\nLa misma función que usan la API y `predecir.py`:")
    py("""nuevos = datos.drop(columns=[cfg["objetivo"]]).sample(5, random_state=1)
predecir(nuevos)[[c for c in predecir(nuevos).columns if c not in nuevos.columns or c in cfg["categoricas"][:2]]]""")
    md("## 9. Vigilar la deriva\n\nCuando lleguen datos nuevos, `python ml/src/monitoreo.py nuevos.csv` compara su distribución "
       "con la de entrenamiento (PSI). Aquí, como ejemplo, se simula un cambio: la primera variable numérica sube un 30 %.")
    py("""ref = json.loads((ML / "modelos/referencia.json").read_text(encoding="utf-8"))
simulado = datos.copy()
if cfg["numericas"]:
    simulado[cfg["numericas"][0]] = simulado[cfg["numericas"][0]] * 1.3
C.deriva(simulado, ref).head(8)""")
    md("## 10. Conclusiones")
    py("""m = metricas["prueba"]
lineas = [f"- Modelo elegido: **{meta['modelo']}** ({meta['metrica_cv']} en validación cruzada: {meta['cv_media']:.3f})."]
for k in [k for k in ("auc", "f1", "recall", "precision", "f1_macro", "r2", "mae") if k in m][:4]:
    lo, hi = metricas["intervalos_95"].get(k, (None, None))
    lineas.append(f"- {k} en prueba: **{m[k]:.3f}**" + (f" (IC95 {lo:.3f}–{hi:.3f})" if lo is not None else "") + ".")
lineas.append(f"- Variables que más pesan: {', '.join(imp['variable'].head(3))}.")
lineas.append(f"- Referencia sin aprendizaje: {meta['referencia_prueba']}.")
display(Markdown("\\n".join(lineas)))""")
    md("**Siguientes pasos sugeridos:** probar una búsqueda más amplia (`--iteraciones 30`), revisar los segmentos con peor "
       "resultado, validar con datos más recientes (`--particion temporal`) y, antes de usarlo, confirmar con el negocio "
       "el costo de cada tipo de error para ajustar el umbral.")
    return C


def _notebook(ruta: Path, cml: dict, meta: dict, ejecutar: bool) -> None:
    import nbformat
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook
    nb = new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    nb.cells = [new_markdown_cell(t) if k == "md" else new_code_cell(t) for k, t in _celdas(cml, meta)]
    if ejecutar:
        from nbclient import NotebookClient
        NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(ruta.parent)}}).execute()
    nbformat.write(nb, ruta)
