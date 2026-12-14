"""Notebook de EDA en Python, explicado con markdown y listo para presentar."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .informe import hallazgos


def _md(t: str) -> str:
    return t.replace("<b>", "**").replace("</b>", "**")


def _celdas(cfg: dict, res: dict) -> list[tuple[str, str]]:
    est, obj, pos, tarea = cfg["modelo_estrella"], cfg.get("objetivo"), cfg.get("positivo"), cfg.get("tarea")
    p0, p = res["perfil_inicial"], res["perfil"]
    fcol = est.get("fecha")
    dims = [d for d in est["dimensiones"] if d != obj]
    nums = [c for c in cfg.get("numericas_principales", []) if c in res["datos"].columns]
    m = res.get("modelo")
    C: list[tuple[str, str]] = []
    md = lambda t: C.append(("md", t))
    py = lambda t: C.append(("py", t))

    md(f"""# Análisis exploratorio de datos: {cfg['nombre']}

**Fuente:** `{cfg['fuente']}` · **{p0.n} filas y {p0.m} columnas** · generado con DD Insight el {datetime.now():%d/%m/%Y}

Este notebook acompaña al proyecto completo. La ingeniería de datos (`ingenieria/etl.py`) ya llevó el archivo
de la capa **bronce** (original) a la capa **plata** (limpia) y a la capa **oro** (modelo estrella). Aquí se explica
qué tienen los datos, qué se limpió y por qué, y qué muestran.

**Contenido**
1. Configuración
2. Carga de las capas bronce y plata
3. Calidad de los datos
4. Limpieza aplicada
5. Análisis univariado
6. Análisis bivariado{' con el objetivo' if obj else ''}
7. Correlaciones
8. {'Tendencia en el tiempo' if fcol else 'Tendencia (no hay columna de fecha)'}
9. {'Modelo base' if obj and tarea else 'Modelo (no hay objetivo)'}
10. Conclusiones y próximos pasos""")

    md("""## 1. Configuración

Importamos las librerías, definimos la ruta del proyecto y los colores DD para que todos los gráficos se vean igual.""")
    py(f"""import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

RAIZ = Path.cwd().parent if Path.cwd().name == "python" else Path.cwd()
CONFIG = json.loads((RAIZ / "ingenieria/config.json").read_text(encoding="utf-8"))
OBJETIVO = {obj!r}
POSITIVO = {pos!r}
FECHA = {fcol!r}
DIMENSIONES = {dims!r}
NUMERICAS = {nums!r}

AZUL, TURQUESA, AMARILLO, ROJO, NOCHE = "#3B4FD8", "#4FC1C6", "#F7E463", "#E8452C", "#0B1433"
plt.rcParams.update({{"figure.figsize": (9, 4), "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "axes.prop_cycle": plt.cycler(color=[TURQUESA, AZUL, AMARILLO, ROJO])}})
pd.set_option("display.max_columns", 50)
pd.set_option("display.float_format", lambda x: f"{{x:,.2f}}")""")

    md("""## 2. Carga de las capas bronce y plata

- **Bronce** es el archivo tal como llegó. Se lee todo como texto para ver los problemas originales.
- **Plata** es el resultado de la canalización: tipos correctos, sin duplicados y con los vacíos tratados.""")
    ext = Path(cfg["fuente"]).suffix.lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        lectura = 'pd.read_excel(RAIZ / CONFIG["fuente"], dtype=str)'
    elif ext == ".json":
        lectura = 'pd.read_json(RAIZ / CONFIG["fuente"], dtype=False).astype(str)'
    elif ext == ".parquet":
        lectura = 'pd.read_parquet(RAIZ / CONFIG["fuente"]).astype(str)'
    else:
        lectura = 'pd.read_csv(RAIZ / CONFIG["fuente"], dtype=str, keep_default_na=False, sep=None, engine="python", encoding="utf-8-sig")'
    py(f"""bronce = {lectura}
tipos = CONFIG["tipos"]
plata = pd.read_csv(RAIZ / "datos/plata/datos_limpios.csv", encoding="utf-8-sig",
                    dtype={{c: str for c, t in tipos.items() if t in ("cat", "id", "texto", "const")}},
                    parse_dates=[c for c, t in tipos.items() if t == "fecha" and c in pd.read_csv(RAIZ / "datos/plata/datos_limpios.csv", nrows=0).columns])
print(f"Bronce: {{bronce.shape[0]:,}} filas x {{bronce.shape[1]}} columnas")
print(f"Plata:  {{plata.shape[0]:,}} filas x {{plata.shape[1]}} columnas")
plata.head()""")

    faltan = sorted([c for c in p0.columnas if c.vacios], key=lambda c: -c.vacios)[:3]
    md(f"""## 3. Calidad de los datos

DD Insight calcula una nota de calidad de 0 a 100 con cuatro partes: completitud (45 %), unicidad (25 %),
validez, es decir pocos atípicos (20 %), y consistencia, es decir sin columnas constantes (10 %).

- Nota inicial: **{p0.calidad}/100**. Después de la limpieza: **{p.calidad}/100**.
- Filas duplicadas en el original: **{p0.duplicados}**.
- Columnas con más vacíos: {', '.join(f'**{c.nombre}** ({c.vacios})' for c in faltan) if faltan else 'ninguna tiene vacíos'}.

La tabla siguiente cuenta, en la capa bronce, los vacíos (incluidos textos como «NA» o «-») y los valores distintos de cada columna.""")
    py("""VACIOS = {"", "na", "n/a", "nan", "null", "none", "-", "?", "#n/a", "nd", "s/d", "sin dato", "missing"}
es_vacio = bronce.apply(lambda s: s.astype(str).str.strip().str.lower().isin(VACIOS))
calidad = pd.DataFrame({
    "tipo detectado": pd.Series(tipos),
    "vacíos": es_vacio.sum(),
    "% vacíos": (es_vacio.mean() * 100).round(1),
    "distintos": bronce.nunique(),
}).sort_values("vacíos", ascending=False)
print("Filas duplicadas en bronce:", bronce.duplicated().sum())
calidad""")
    py("""validaciones = json.loads((RAIZ / "ingenieria/calidad.json").read_text(encoding="utf-8"))
pd.DataFrame(validaciones["validaciones"])""")
    md("""Las validaciones las corre la canalización cada vez: si alguna sale en `False`, `etl.py` termina con error
para que el problema no llegue al tablero.""")

    md("## 4. Limpieza aplicada\n\nCada regla está en `ingenieria/config.json` y se puede cambiar. Esto fue lo que se hizo y por qué:\n\n"
       + ("\n".join(f"- **{a.texto}.** {a.razon}" for a in res["acciones"]) or "- No hizo falta limpiar nada.")
       + "\n\nLa misma lista, tal como la registró la última corrida:")
    py("""for paso in validaciones["limpieza"]:
    print("·", paso)""")

    md("""## 5. Análisis univariado

### Variables numéricas

Primero el resumen estadístico. Conviene comparar media y mediana: si están lejos, la variable está sesgada
y la mediana la describe mejor.""")
    py("""plata[NUMERICAS].describe().T.assign(asimetria=plata[NUMERICAS].skew())""")
    sesgo = [c for c in p.columnas if c.tipo == "num" and abs(c.stats.get("asimetria", 0)) > 1 and c.nombre in nums]
    md("Los histogramas muestran la forma de cada variable."
       + (f" Fíjate en **{sesgo[0].nombre}**, que tiene asimetría de {sesgo[0].stats['asimetria']:.2f}." if sesgo else ""))
    py("""n = len(NUMERICAS)
filas = int(np.ceil(n / 3))
fig, ejes = plt.subplots(filas, 3, figsize=(13, 3.2 * filas))
for eje, col in zip(np.ravel(ejes), NUMERICAS):
    eje.hist(plata[col].dropna(), bins=30, color=TURQUESA, edgecolor="white")
    eje.axvline(plata[col].median(), color=NOCHE, ls="--", lw=1)
    eje.set_title(col)
for eje in np.ravel(ejes)[n:]:
    eje.set_visible(False)
fig.suptitle("Distribución de las variables numéricas (línea: mediana)", fontweight="bold")
plt.tight_layout()""")
    if dims:
        md("""### Variables categóricas

¿Cuánto pesa cada categoría? Una categoría muy pequeña puede dar tasas engañosas porque tiene pocos casos.""")
        py("""filas = int(np.ceil(len(DIMENSIONES) / 2))
fig, ejes = plt.subplots(filas, 2, figsize=(13, 3.4 * filas))
for eje, col in zip(np.ravel(ejes), DIMENSIONES):
    conteo = plata[col].value_counts().head(12).sort_values()
    eje.barh(conteo.index, conteo.values, color=AZUL)
    eje.set_title(col)
for eje in np.ravel(ejes)[len(DIMENSIONES):]:
    eje.set_visible(False)
plt.tight_layout()""")

    if obj:
        md(f"## 6. Análisis bivariado con el objetivo\n\nLa variable objetivo es **{obj}**"
           + (f" y el caso que interesa es **{obj} = {pos}**." if pos else "."))
        if pos:
            py("""bandera = (plata[OBJETIVO] == POSITIVO).astype(int)
print(f"Tasa general de {OBJETIVO} = {POSITIVO}: {bandera.mean():.1%} ({bandera.sum()} de {len(bandera)})")""")
            if dims:
                md("""### Tasa por categoría

Cada barra es la tasa dentro de la categoría; la línea punteada es la tasa general. Las categorías que se alejan
de la línea son las que más diferencian el riesgo.""")
                py("""filas = int(np.ceil(len(DIMENSIONES) / 2))
fig, ejes = plt.subplots(filas, 2, figsize=(13, 3.4 * filas))
for eje, col in zip(np.ravel(ejes), DIMENSIONES):
    tasa = bandera.groupby(plata[col]).mean().sort_values()
    eje.barh(tasa.index, tasa.values, color=[ROJO if v > bandera.mean() else TURQUESA for v in tasa.values])
    eje.axvline(bandera.mean(), color=NOCHE, ls="--", lw=1)
    eje.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    eje.set_title(f"Tasa de {OBJETIVO} por {col}")
for eje in np.ravel(ejes)[len(DIMENSIONES):]:
    eje.set_visible(False)
plt.tight_layout()""")
            md("""### Variables numéricas según el objetivo

Comparamos la mediana de cada variable en los dos grupos. Una diferencia grande indica una variable útil para predecir.""")
            py("""comparacion = plata.groupby(OBJETIVO)[NUMERICAS].median().T
comparacion["diferencia_%"] = (comparacion[POSITIVO] / comparacion.drop(columns=POSITIVO).iloc[:, 0] - 1) * 100
comparacion.sort_values("diferencia_%", key=abs, ascending=False)""")
            py("""top = NUMERICAS[:4]
fig, ejes = plt.subplots(1, len(top), figsize=(3.4 * len(top), 3.6))
for eje, col in zip(np.atleast_1d(ejes), top):
    etiquetas = sorted(plata[OBJETIVO].unique())
    grupos = [plata.loc[plata[OBJETIVO] == g, col].dropna() for g in etiquetas]
    caja = eje.boxplot(grupos, patch_artist=True, showfliers=False)
    eje.set_xticks(range(1, len(etiquetas) + 1), etiquetas)
    for parche, color in zip(caja["boxes"], [TURQUESA, ROJO, AZUL, AMARILLO]):
        parche.set_facecolor(color)
    eje.set_title(col)
plt.tight_layout()""")
        elif tarea == "regresion":
            md("Para un objetivo numérico, miramos su distribución y su relación con las demás variables numéricas.")
            py("""fig, ejes = plt.subplots(1, min(3, len(NUMERICAS)), figsize=(13, 3.6))
for eje, col in zip(np.atleast_1d(ejes), NUMERICAS[:3]):
    eje.scatter(plata[col], plata[OBJETIVO], s=8, alpha=.4, color=AZUL)
    eje.set_xlabel(col); eje.set_ylabel(OBJETIVO)
plt.tight_layout()""")
            if dims:
                py("""plata.groupby(DIMENSIONES[0])[OBJETIVO].agg(["count", "mean", "median"]).sort_values("mean", ascending=False)""")
        else:
            md("Con varias clases, la tabla cruzada muestra cómo se reparte cada una dentro de las categorías.")
            if dims:
                py("""pd.crosstab(plata[DIMENSIONES[0]], plata[OBJETIVO], normalize="index").round(3)""")
            py("""plata.groupby(OBJETIVO)[NUMERICAS].median()""")
        rel = res.get("relacion")
        if rel is not None and len(rel):
            md("Según DD Insight, lo que más se relaciona con el objetivo es "
               + ", ".join(f"**{r.variable}** ({r.fuerza:.2f})" for r in rel.head(4).itertuples()) + ".")
    else:
        md("## 6. Análisis bivariado\n\nNo se eligió variable objetivo, así que comparamos las categorías principales entre sí.")
        if len(dims) >= 2:
            py("""pd.crosstab(plata[DIMENSIONES[0]], plata[DIMENSIONES[1]], normalize="index").round(3)""")

    md("""## 7. Correlaciones

La correlación de Pearson va de -1 a 1. Valores sobre 0,85 en valor absoluto indican variables casi duplicadas,
que conviene no usar juntas en un modelo lineal.""")
    py("""corr = plata[NUMERICAS].corr()
fig, eje = plt.subplots(figsize=(7.5, 6))
im = eje.imshow(corr, cmap="RdBu_r", vmin=-1, vmax=1)
eje.set_xticks(range(len(corr)), corr.columns, rotation=45, ha="right")
eje.set_yticks(range(len(corr)), corr.columns)
for i in range(len(corr)):
    for j in range(len(corr)):
        eje.text(j, i, f"{corr.iat[i, j]:.2f}", ha="center", va="center", fontsize=8,
                color="white" if abs(corr.iat[i, j]) > 0.6 else "black")
fig.colorbar(im, shrink=.8)
eje.set_title("Matriz de correlación")
plt.tight_layout()""")
    pares = res["pares"][:3]
    if pares:
        md("Los pares más correlacionados: " + "; ".join(f"**{a}** y **{b}** ({r:.2f})" for a, b, r in pares) + ".")

    if fcol:
        md(f"""## 8. Tendencia en el tiempo

Agrupamos por mes según **{fcol}**. Si la cantidad o la tasa cambian mucho de un mes a otro, puede haber
estacionalidad o un cambio de política que vale la pena investigar.""")
        py("""mensual = plata.set_index(FECHA).resample("MS")
fig, eje = plt.subplots(figsize=(11, 3.8))
conteo = mensual.size()
eje.bar(conteo.index, conteo.values, width=20, color=TURQUESA, label="Registros")
eje.set_ylabel("Registros")
if POSITIVO is not None:
    eje2 = eje.twinx()
    tasa = (plata[OBJETIVO] == POSITIVO).groupby(plata[FECHA].dt.to_period("M").dt.to_timestamp()).mean()
    eje2.plot(tasa.index, tasa.values, color=ROJO, marker="o", lw=2, label=f"Tasa de {OBJETIVO}")
    eje2.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:.0%}"))
    eje2.spines["right"].set_visible(True)
eje.set_title("Evolución mensual")
plt.tight_layout()""")
    else:
        md("## 8. Tendencia en el tiempo\n\nEl archivo no tiene una columna de fecha, así que no hay análisis temporal.")

    if obj and tarea and m is not None:
        md(f"""## 9. Modelo base

Un modelo base responde una pregunta simple: ¿se puede anticipar **{obj}** con estas columnas? Comparamos un
modelo de referencia (que siempre predice lo más común), uno lineal y un bosque aleatorio con validación cruzada de 5 partes,
y medimos el mejor en un 20 % de datos que el modelo nunca vio.""")
        py(f"""from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

VARIABLES = {m.variables!r}
num = [c for c in VARIABLES if tipos[c] == "num"]
cat = [c for c in VARIABLES if tipos[c] == "cat"]
X, y = plata[VARIABLES], plata[OBJETIVO]{'.astype(str)' if tarea == 'clasificacion' else ''}
prep = ColumnTransformer([
    ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("esc", StandardScaler())]), num),
    ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                      ("ohe", OneHotEncoder(handle_unknown="ignore", max_categories=13))]), cat),
])
X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=42{', stratify=y' if tarea == 'clasificacion' else ''})
""" + ("""METRICA = "roc_auc" if y.nunique() == 2 else "f1_macro"
modelos = {
    "Referencia": DummyClassifier(strategy="most_frequent"),
    "Regresión logística": LogisticRegression(max_iter=2000, class_weight="balanced"),
    "Bosque aleatorio": RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced_subsample", random_state=42, n_jobs=-1),
}""" if tarea == "clasificacion" else """METRICA = "r2"
modelos = {
    "Referencia": DummyRegressor(),
    "Regresión Ridge": Ridge(alpha=1.0),
    "Bosque aleatorio": RandomForestRegressor(n_estimators=300, min_samples_leaf=2, random_state=42, n_jobs=-1),
}""") + """
resultados = {}
for nombre, est in modelos.items():
    pipe = Pipeline([("prep", prep), ("modelo", est)])
    resultados[nombre] = cross_val_score(pipe, X_tr, y_tr, cv=5, scoring=METRICA)
tabla = pd.DataFrame({n: {"promedio": s.mean(), "desv": s.std()} for n, s in resultados.items()}).T
tabla.sort_values("promedio", ascending=False)""")
        if tarea == "clasificacion":
            py("""from sklearn.metrics import classification_report, roc_auc_score, ConfusionMatrixDisplay
mejor = tabla.drop("Referencia")["promedio"].idxmax()
final = Pipeline([("prep", prep), ("modelo", modelos[mejor])]).fit(X_tr, y_tr)
pred = final.predict(X_te)
print("Mejor modelo:", mejor)
if POSITIVO is not None:
    prob = final.predict_proba(X_te)[:, list(final.classes_).index(POSITIVO)]
    print(f"AUC en prueba: {roc_auc_score(y_te == POSITIVO, prob):.3f}")
print(classification_report(y_te, pred, zero_division=0))
ConfusionMatrixDisplay.from_predictions(y_te, pred, cmap="Blues")
plt.title("Matriz de confusión (datos de prueba)");""")
        else:
            py("""from sklearn.metrics import mean_absolute_error, r2_score
mejor = tabla.drop("Referencia")["promedio"].idxmax()
final = Pipeline([("prep", prep), ("modelo", modelos[mejor])]).fit(X_tr, y_tr)
pred = final.predict(X_te)
print("Mejor modelo:", mejor)
print(f"R² en prueba: {r2_score(y_te, pred):.3f} · error medio absoluto: {mean_absolute_error(y_te, pred):,.2f}")
plt.scatter(y_te, pred, s=10, alpha=.5, color=AZUL)
plt.plot([y_te.min(), y_te.max()], [y_te.min(), y_te.max()], color=ROJO, ls="--")
plt.xlabel("Real"); plt.ylabel("Predicho"); plt.title("Real contra predicho");""")
        md("""### ¿Qué variables pesan más?

La importancia por permutación mide cuánto empeora el modelo si se desordena una variable. Es más honesta que
la importancia interna de los árboles porque se calcula sobre datos de prueba.""")
        py("""imp = permutation_importance(final, X_te, y_te, scoring=METRICA, n_repeats=5, random_state=42)
importancia = pd.Series(imp.importances_mean, index=VARIABLES).sort_values()
importancia.tail(12).plot.barh(color=TURQUESA, title="Importancia por permutación")
plt.tight_layout()""")
        fila = m.tabla.set_index("modelo").loc[m.mejor]
        if tarea == "clasificacion" and m.extra.get("binaria"):
            lect = f"En la corrida de DD Insight ganó **{m.mejor}** con AUC de **{fila['auc']:.3f}** en prueba. Un AUC de 0,5 es azar y 1 es perfecto."
        elif tarea == "clasificacion":
            lect = f"En la corrida de DD Insight ganó **{m.mejor}** con F1 macro de **{fila['f1_macro']:.3f}** en prueba."
        else:
            lect = f"En la corrida de DD Insight ganó **{m.mejor}** con R² de **{fila['r2']:.3f}** en prueba."
        md(lect + " Los resultados de este notebook pueden variar un poco porque el modelo se entrena de nuevo.")
    else:
        md("## 9. Modelo base\n\nNo se entrenó un modelo porque no hay una variable objetivo adecuada.")

    md("## 10. Conclusiones y próximos pasos\n\n" + "\n".join(f"- {_md(t)}" for _, t in hallazgos(res)) + """

**Próximos pasos sugeridos**

- Validar con el área de negocio si las reglas de limpieza de `config.json` tienen sentido.
- Llevar las medidas a Power BI (`powerbi/GUIA_POWERBI.md`) y compartir el tablero.
- Si el modelo se va a usar, ajustar el umbral de decisión según el costo de cada tipo de error y probarlo con datos más recientes.""")
    return C


def crear(ruta: Path, cfg: dict, res: dict, ejecutar: bool = True) -> None:
    import nbformat
    from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

    nb = new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    nb.cells = [new_markdown_cell(t) if k == "md" else new_code_cell(t) for k, t in _celdas(cfg, res)]
    if ejecutar:
        from nbclient import NotebookClient
        NotebookClient(nb, timeout=600, kernel_name="python3", resources={"metadata": {"path": str(ruta.parent)}}).execute()
    nbformat.write(nb, ruta)
