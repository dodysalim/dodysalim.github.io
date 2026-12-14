"""Entrena, ajusta y evalúa el modelo del proyecto.

Uso (desde la carpeta del proyecto):
    python ml/src/entrenar.py
    python ml/src/entrenar.py --iteraciones 30 --particion temporal

Qué hace, en orden:
 1. Lee la capa plata y la configuración ml/config_ml.json.
 2. Separa prueba (20 %) antes de mirar nada más; la prueba solo se usa al final.
 3. Busca hiperparámetros de cada modelo con validación cruzada (RandomizedSearchCV).
 4. Elige el modelo por su puntaje en validación cruzada, no en prueba.
 5. Clasificación binaria: elige el umbral con predicciones fuera de pliegue.
 6. Evalúa en prueba con intervalos de confianza por bootstrap.
 7. Explica el modelo: importancia por permutación, dependencia parcial, desempeño por segmento.
 8. Guarda el modelo, sus metadatos, la referencia para medir deriva, figuras, reportes,
    la tarjeta del modelo y una fila en el registro de experimentos.
Generado por DD Insight; puedes editarlo.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import time
import warnings
from datetime import datetime
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from scipy.stats import loguniform
from sklearn.base import clone
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (HistGradientBoostingClassifier, HistGradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.impute import SimpleImputer
from sklearn.inspection import PartialDependenceDisplay, permutation_importance
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (accuracy_score, average_precision_score, balanced_accuracy_score,
                             brier_score_loss, confusion_matrix, f1_score, mean_absolute_error,
                             mean_squared_error, precision_recall_curve, precision_score, r2_score,
                             recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import (KFold, RandomizedSearchCV, StratifiedKFold, cross_val_predict,
                                     cross_validate, learning_curve, train_test_split)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402

warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

AZUL, AMARILLO, TURQUESA, ROJO, NOCHE, GRIS = "#3b4fd8", "#f7e463", "#4fc1c6", "#e8452c", "#0b1433", "#8d97c7"
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "axes.titlesize": 12, "font.size": 10})


# ── Preparación ─────────────────────────────────────────────────────────────
def preprocesador(num: list[str], cat: list[str]) -> ColumnTransformer:
    pasos = []
    if num:
        pasos.append(("num", Pipeline([("imputar", SimpleImputer(strategy="median", add_indicator=True)),
                                       ("escalar", StandardScaler())]), num))
    if cat:
        pasos.append(("cat", Pipeline([("imputar", SimpleImputer(strategy="constant", fill_value="(vacío)")),
                                       ("codificar", OneHotEncoder(handle_unknown="infrequent_if_exist",
                                                                   min_frequency=0.01, max_categories=20,
                                                                   sparse_output=False))]), cat))
    return ColumnTransformer(pasos, verbose_feature_names_out=False)


def candidatos(tarea: str, semilla: int) -> dict:
    """Modelos y espacios de búsqueda. Agrega o quita los que quieras."""
    if tarea == "clasificacion":
        return {
            "Regresión logística": (LogisticRegression(max_iter=3000, class_weight="balanced"),
                                    {"modelo__C": loguniform(1e-3, 1e2)}),
            "Bosque aleatorio": (RandomForestClassifier(class_weight="balanced_subsample", n_jobs=1, random_state=semilla),
                                 {"modelo__n_estimators": [150, 300], "modelo__max_depth": [None, 6, 10, 16],
                                  "modelo__min_samples_leaf": [1, 2, 5, 10], "modelo__max_features": ["sqrt", 0.5]}),
            "Gradient boosting": (HistGradientBoostingClassifier(class_weight="balanced", random_state=semilla),
                                  {"modelo__learning_rate": loguniform(0.02, 0.3), "modelo__max_leaf_nodes": [15, 31, 63],
                                   "modelo__min_samples_leaf": [10, 20, 40], "modelo__l2_regularization": loguniform(1e-4, 1.0),
                                   "modelo__max_iter": [200, 400]}),
        }
    return {
        "Regresión Ridge": (Ridge(), {"modelo__alpha": loguniform(1e-3, 1e3)}),
        "Bosque aleatorio": (RandomForestRegressor(n_jobs=1, random_state=semilla),
                             {"modelo__n_estimators": [150, 300], "modelo__max_depth": [None, 6, 10, 16],
                              "modelo__min_samples_leaf": [1, 2, 5, 10], "modelo__max_features": [1.0, "sqrt", 0.5]}),
        "Gradient boosting": (HistGradientBoostingRegressor(random_state=semilla),
                              {"modelo__learning_rate": loguniform(0.02, 0.3), "modelo__max_leaf_nodes": [15, 31, 63],
                               "modelo__min_samples_leaf": [10, 20, 40], "modelo__l2_regularization": loguniform(1e-4, 1.0),
                               "modelo__max_iter": [200, 400]}),
    }


# ── Métricas ────────────────────────────────────────────────────────────────
def metricas(tarea: str, y, pred, prob=None, pos=None) -> dict:
    if tarea == "regresion":
        y, pred = np.asarray(y, float), np.asarray(pred, float)
        m = {"r2": r2_score(y, pred), "mae": mean_absolute_error(y, pred),
             "rmse": float(np.sqrt(mean_squared_error(y, pred)))}
        if np.all(np.abs(y) > 1e-9):
            m["mape"] = float(np.mean(np.abs((y - pred) / y)))
        return m
    m = {"exactitud": accuracy_score(y, pred), "exactitud_balanceada": balanced_accuracy_score(y, pred),
         "f1_macro": f1_score(y, pred, average="macro", zero_division=0)}
    if pos is not None:
        yb = np.asarray(y) == pos
        m.update(precision=precision_score(y, pred, pos_label=pos, zero_division=0),
                 recall=recall_score(y, pred, pos_label=pos, zero_division=0),
                 f1=f1_score(y, pred, pos_label=pos, zero_division=0))
        if prob is not None and yb.any() and (~yb).any():
            m.update(auc=roc_auc_score(yb, prob), auc_pr=average_precision_score(yb, prob),
                     brier=brier_score_loss(yb, prob))
    orden = ["auc", "auc_pr", "f1", "recall", "precision", "exactitud_balanceada", "exactitud", "f1_macro", "brier"]
    return {k: float(m[k]) for k in orden if k in m}


def bootstrap(tarea, y, pred, prob, pos, claves, n=300, semilla=0) -> dict:
    """Intervalo del 95 % para cada métrica, remuestreando la prueba."""
    rng = np.random.default_rng(semilla)
    y, pred = np.asarray(y), np.asarray(pred)
    prob = None if prob is None else np.asarray(prob)
    vals = {k: [] for k in claves}
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        try:
            m = metricas(tarea, y[i], pred[i], None if prob is None else prob[i], pos)
        except ValueError:
            continue
        for k in claves:
            if k in m:
                vals[k].append(m[k])
    return {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in vals.items() if len(v) > 20}


def elegir_umbral(y, prob, pos, criterio: str, recall_minimo: float) -> tuple[float, pd.DataFrame]:
    yb = np.asarray(y) == pos
    filas = []
    for u in np.round(np.arange(0.05, 0.951, 0.01), 2):
        p = prob >= u
        tp, fp, fn = int((p & yb).sum()), int((p & ~yb).sum()), int((~p & yb).sum())
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        filas.append({"umbral": float(u), "precision": prec, "recall": rec, "f1": f1, "marcados": float(p.mean())})
    t = pd.DataFrame(filas)
    if criterio == "recall" and (t["recall"] >= recall_minimo).any():
        u = t[t["recall"] >= recall_minimo].sort_values(["precision", "umbral"], ascending=False).iloc[0]["umbral"]
    else:
        u = t.sort_values(["f1", "umbral"], ascending=[False, True]).iloc[0]["umbral"]
    return float(u), t


# ── Figuras ─────────────────────────────────────────────────────────────────
def guardar(fig, nombre: str) -> str:
    C.FIGURAS.mkdir(parents=True, exist_ok=True)
    ruta = C.FIGURAS / nombre
    fig.tight_layout()
    fig.savefig(ruta, bbox_inches="tight")
    plt.close(fig)
    return ruta.name


def fig_comparacion(tabla: pd.DataFrame, metrica: str) -> str:
    t = tabla.sort_values("cv_media")
    fig, ax = plt.subplots(figsize=(7, 0.55 * len(t) + 1.2))
    colores = [AMARILLO if e else AZUL for e in t["elegido"]]
    ax.barh(t["modelo"], t["cv_media"], xerr=t["cv_desv"], color=colores, ecolor=NOCHE, capsize=3)
    ax.set_xlabel(f"{metrica} en validación cruzada (media ± desv.)")
    ax.set_title("Comparación de modelos")
    return guardar(fig, "01_comparacion_modelos.png")


def figs_binaria(y, prob, pos, umbral, tabla_umbral) -> list[str]:
    yb = np.asarray(y) == pos
    salida = []
    fpr, tpr, _ = roc_curve(yb, prob)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    ax.plot(fpr, tpr, color=AZUL, lw=2, label=f"AUC = {roc_auc_score(yb, prob):.3f}")
    ax.plot([0, 1], [0, 1], "--", color=GRIS)
    ax.set(xlabel="Tasa de falsos positivos", ylabel="Tasa de verdaderos positivos (recall)", title="Curva ROC")
    ax.legend(loc="lower right")
    salida.append(guardar(fig, "02_roc.png"))
    prec, rec, _ = precision_recall_curve(yb, prob)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    ax.plot(rec, prec, color=TURQUESA, lw=2, label=f"AUC-PR = {average_precision_score(yb, prob):.3f}")
    ax.axhline(yb.mean(), ls="--", color=GRIS, label=f"Azar = {yb.mean():.3f}")
    ax.set(xlabel="Recall", ylabel="Precisión", title="Curva precisión-recall")
    ax.legend()
    salida.append(guardar(fig, "03_precision_recall.png"))
    fig, ax = plt.subplots(figsize=(6.5, 4))
    for col, color in (("precision", AZUL), ("recall", TURQUESA), ("f1", NOCHE)):
        ax.plot(tabla_umbral["umbral"], tabla_umbral[col], color=color, lw=2, label=col)
    ax.axvline(umbral, color=ROJO, ls="--", label=f"umbral elegido = {umbral:.2f}")
    ax.set(xlabel="Umbral de probabilidad", ylabel="Valor (validación cruzada)", title="Cómo cambia el resultado con el umbral")
    ax.legend()
    salida.append(guardar(fig, "04_umbral.png"))
    frac, media = calibration_curve(yb, prob, n_bins=10, strategy="quantile")
    fig, ax = plt.subplots(figsize=(5, 4.5))
    ax.plot([0, 1], [0, 1], "--", color=GRIS, label="Calibración perfecta")
    ax.plot(media, frac, "o-", color=AZUL, lw=2, label="Modelo")
    ax.set(xlabel="Probabilidad predicha", ylabel="Proporción real de positivos", title="Calibración")
    ax.legend()
    salida.append(guardar(fig, "05_calibracion.png"))
    return salida


def fig_matriz(y, pred, clases) -> str:
    m = confusion_matrix(y, pred, labels=clases)
    fig, ax = plt.subplots(figsize=(1.1 * len(clases) + 2.5, 1.0 * len(clases) + 2))
    ax.imshow(m, cmap="Blues")
    ax.set_xticks(range(len(clases)), clases, rotation=30, ha="right")
    ax.set_yticks(range(len(clases)), clases)
    for i in range(len(clases)):
        for j in range(len(clases)):
            ax.text(j, i, m[i, j], ha="center", va="center", color="white" if m[i, j] > m.max() / 2 else NOCHE)
    ax.set(xlabel="Predicción", ylabel="Real", title="Matriz de confusión (prueba)")
    return guardar(fig, "06_matriz_confusion.png")


def figs_regresion(y, pred) -> list[str]:
    y, pred = np.asarray(y, float), np.asarray(pred, float)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    ax.scatter(y, pred, s=12, alpha=0.5, color=AZUL)
    lo, hi = float(min(y.min(), pred.min())), float(max(y.max(), pred.max()))
    ax.plot([lo, hi], [lo, hi], "--", color=ROJO)
    ax.set(xlabel="Valor real", ylabel="Predicción", title="Real frente a predicción (prueba)")
    a = guardar(fig, "02_real_vs_prediccion.png")
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.scatter(pred, y - pred, s=12, alpha=0.5, color=TURQUESA)
    ax.axhline(0, color=ROJO, ls="--")
    ax.set(xlabel="Predicción", ylabel="Residuo (real − predicción)", title="Residuos")
    b = guardar(fig, "03_residuos.png")
    return [a, b]


def fig_importancia(imp: pd.DataFrame) -> str:
    t = imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.42 * len(t) + 1.2))
    ax.barh(t["variable"], t["importancia"], xerr=t["desv"], color=AZUL, ecolor=NOCHE, capsize=2)
    ax.set(xlabel="Caída del puntaje al mezclar la variable", title="Importancia por permutación (prueba)")
    return guardar(fig, "07_importancia.png")


def fig_dependencia(modelo, X, variables, tarea, pos) -> str | None:
    if not variables:
        return None
    kw = {"target": pos} if tarea == "clasificacion" and pos is not None else {}
    try:
        fig, ax = plt.subplots(1, len(variables), figsize=(4.2 * len(variables), 3.6), squeeze=False)
        PartialDependenceDisplay.from_estimator(modelo, X, variables, ax=ax[0], kind="average",
                                                line_kw={"color": AZUL, "lw": 2}, **kw)
        etiqueta = "Probabilidad promedio" if tarea == "clasificacion" else "Predicción promedio"
        for eje in fig.axes:
            if eje.get_ylabel():
                eje.set_ylabel(etiqueta)
        fig.suptitle("Dependencia parcial: cómo cambia la predicción con cada variable", fontweight="bold")
        return guardar(fig, "08_dependencia_parcial.png")
    except Exception as e:  # algunos modelos o datos no lo permiten
        plt.close("all")
        print(f"  (sin dependencia parcial: {e})")
        return None


def fig_aprendizaje(modelo, X, y, cv, scoring, metrica) -> str | None:
    try:
        tam, tr, va = learning_curve(modelo, X, y, cv=cv, scoring=scoring, train_sizes=np.linspace(0.2, 1.0, 5), n_jobs=-1)
    except Exception as e:
        print(f"  (sin curva de aprendizaje: {e})")
        return None
    fig, ax = plt.subplots(figsize=(6, 4))
    for v, color, etq in ((tr, AZUL, "Entrenamiento"), (va, TURQUESA, "Validación")):
        ax.plot(tam, v.mean(1), "o-", color=color, lw=2, label=etq)
        ax.fill_between(tam, v.mean(1) - v.std(1), v.mean(1) + v.std(1), color=color, alpha=0.15)
    ax.set(xlabel="Filas de entrenamiento", ylabel=metrica, title="Curva de aprendizaje")
    ax.legend()
    return guardar(fig, "09_curva_aprendizaje.png")


# ── Análisis por segmento ───────────────────────────────────────────────────
def segmentos(df_prueba, y, pred, prob, cfg, pos) -> pd.DataFrame:
    filas = []
    cols = [c for c in cfg["categoricas"] if 2 <= df_prueba[c].nunique() <= 15][:4]
    for c in cols:
        for nivel, idx in df_prueba.groupby(df_prueba[c].fillna("(vacío)")).groups.items():
            i = df_prueba.index.get_indexer(idx)
            if len(i) < 20:
                continue
            yi, pi = np.asarray(y)[i], np.asarray(pred)[i]
            fila = {"variable": c, "nivel": nivel, "filas": len(i)}
            if cfg["tarea"] == "regresion":
                fila.update(mae=mean_absolute_error(yi, pi), real_promedio=float(np.mean(yi)), prediccion_promedio=float(np.mean(pi)))
            elif pos is not None:
                fila.update(tasa_real=float(np.mean(yi == pos)), tasa_predicha=float(np.mean(pi == pos)),
                            recall=recall_score(yi, pi, pos_label=pos, zero_division=0),
                            precision=precision_score(yi, pi, pos_label=pos, zero_division=0))
            else:
                fila.update(exactitud=accuracy_score(yi, pi))
            filas.append(fila)
    return pd.DataFrame(filas, columns=None if filas else ["variable", "nivel", "filas"])


# ── Tarjeta del modelo ──────────────────────────────────────────────────────
def _f(v, d=3):
    return "—" if v is None or (isinstance(v, float) and np.isnan(v)) else f"{v:.{d}f}"


def tarjeta(cfg, meta, tabla, imp, seg) -> str:
    m, ic = meta["metricas_prueba"], meta["intervalos_95"]
    lineas = [f"# Tarjeta del modelo · {cfg['nombre']}", "",
              f"Generada el {meta['entrenado'][:16].replace('T', ' ')} con scikit-learn {meta['sklearn']}.", "",
              "## Qué predice", "",
              f"- **Objetivo:** `{cfg['objetivo']}` ({'clasificación' if cfg['tarea'] == 'clasificacion' else 'regresión'})."]
    if meta.get("positivo"):
        lineas.append(f"- **Clase positiva:** `{meta['positivo']}`. Se marca un caso cuando su probabilidad llega a **{meta['umbral']:.2f}** "
                      f"(criterio: {'máximo F1' if cfg['criterio_umbral'] != 'recall' else 'recall mínimo de ' + str(cfg['recall_minimo'])}).")
    lineas += [f"- **Modelo elegido:** {meta['modelo']}, por su puntaje en validación cruzada ({meta['metrica_cv']}).",
               f"- **Datos:** {meta['filas_entrenamiento']:,} filas de entrenamiento y {meta['filas_prueba']:,} de prueba "
               f"(partición {cfg['particion']}).".replace(",", "."),
               f"- **Variables de entrada:** {len(meta['entradas'])} ({', '.join('`' + v + '`' for v in meta['entradas'][:12])}"
               f"{'…' if len(meta['entradas']) > 12 else ''}).", "",
               "## Resultado en prueba", "", "| Métrica | Valor | Intervalo 95 % |", "|---|---|---|"]
    for k, v in m.items():
        lo, hi = ic.get(k, (None, None))
        lineas.append(f"| {k} | {_f(v)} | {_f(lo)} – {_f(hi)} |" if lo is not None else f"| {k} | {_f(v)} | — |")
    ref = meta.get("referencia_prueba")
    if ref:
        lineas += ["", f"El modelo de referencia (sin aprender nada) obtiene {ref}."]
    lineas += ["", "## Comparación de modelos (validación cruzada)", "", "| Modelo | Media | Desv. |", "|---|---|---|"]
    for _, r in tabla.sort_values("cv_media", ascending=False).iterrows():
        lineas.append(f"| {r['modelo']}{' ✔' if r['elegido'] else ''} | {_f(r['cv_media'])} | {_f(r['cv_desv'])} |")
    lineas += ["", "## Variables que más pesan", ""]
    for _, r in imp.head(8).iterrows():
        lineas.append(f"- `{r['variable']}`: {_f(r['importancia'], 4)}")
    if seg is not None and not seg.empty:
        lineas += ["", "## Desempeño por segmento", "",
                   "Revisa estas diferencias antes de usar el modelo: un segmento con mucho peor resultado necesita más datos o un trato aparte. "
                   "La tabla completa está en `reportes/segmentos.csv`."]
    lineas += ["", "## Límites y uso responsable", "",
               "- Las métricas vienen de una sola partición de prueba; el intervalo muestra cuánto pueden variar.",
               "- La limpieza de la capa plata (acotar extremos, rellenar vacíos) usó todo el archivo; el modelo vuelve a imputar solo con entrenamiento.",
               "- Una buena métrica no prueba causalidad: el modelo encuentra asociaciones en estos datos.",
               "- Vigila la deriva con `python ml/src/monitoreo.py nuevos.csv` y vuelve a entrenar si una variable importante cambia fuerte.",
               "- Revisa que ninguna variable de entrada se conozca solo después del resultado (fuga de información)."]
    return "\n".join(lineas) + "\n"


# ── Principal ───────────────────────────────────────────────────────────────
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Entrena y evalúa el modelo del proyecto.")
    ap.add_argument("--iteraciones", type=int, help="combinaciones a probar por modelo")
    ap.add_argument("--particion", choices=["aleatoria", "temporal"])
    ap.add_argument("--rapido", action="store_true", help="menos búsqueda y sin curva de aprendizaje")
    a = ap.parse_args(argv)
    t0 = time.time()
    cfg = C.leer_config()
    if a.iteraciones:
        cfg["busqueda_iteraciones"] = a.iteraciones
    if a.particion:
        cfg["particion"] = a.particion
    if a.rapido:
        cfg["busqueda_iteraciones"], cfg["curva_aprendizaje"] = min(cfg["busqueda_iteraciones"], 4), False
    semilla, tarea = cfg["semilla"], cfg["tarea"]
    for d in (C.MODELOS, C.REPORTES, C.FIGURAS, C.EXPERIMENTOS):
        d.mkdir(parents=True, exist_ok=True)

    print("1. Leyendo datos")
    df = C.leer_datos(cfg)
    ruta_datos = C.RAIZ / cfg["datos"]
    huella = hashlib.sha256(ruta_datos.read_bytes()).hexdigest()[:12]
    y_all = C.preparar_y(df, cfg)
    df = df[y_all.notna()].reset_index(drop=True)
    y_all = y_all[y_all.notna()].reset_index(drop=True)
    if tarea == "clasificacion" and y_all.nunique() > 10:
        top = y_all.value_counts().index[:9]
        y_all = y_all.where(y_all.isin(top), "Otros")
    if cfg.get("max_filas") and len(df) > cfg["max_filas"]:
        i = df.sample(cfg["max_filas"], random_state=semilla).index
        df, y_all = df.loc[i].reset_index(drop=True), y_all.loc[i].reset_index(drop=True)
    X_all = C.preparar_X(df, cfg)
    X_all = X_all.loc[:, X_all.notna().any()]
    num = [c for c in C.columnas_modelo(cfg)[0] if c in X_all]
    cat = [c for c in C.columnas_modelo(cfg)[1] if c in X_all]
    print(f"   {len(df):,} filas · {len(num)} numéricas · {len(cat)} categóricas".replace(",", "."))

    print("2. Separando entrenamiento y prueba")
    clases = sorted(y_all.unique()) if tarea == "clasificacion" else None
    binaria = tarea == "clasificacion" and len(clases) == 2
    pos = cfg.get("positivo") if binaria else None
    if binaria and pos not in clases:
        pos = y_all.value_counts().index[-1]
    fecha = cfg["fechas"][0] if cfg["fechas"] else None
    if cfg["particion"] == "temporal" and fecha:
        orden = df[fecha].sort_values(kind="stable").index
        corte = int(len(orden) * (1 - cfg["prueba"]))
        i_tr, i_te = orden[:corte], orden[corte:]
    else:
        estr = y_all if tarea == "clasificacion" and y_all.value_counts().min() >= 2 else None
        i_tr, i_te = train_test_split(df.index, test_size=cfg["prueba"], random_state=semilla, stratify=estr)
    X_tr, X_te, y_tr, y_te = X_all.loc[i_tr], X_all.loc[i_te], y_all.loc[i_tr], y_all.loc[i_te]
    print(f"   entrenamiento {len(X_tr):,} · prueba {len(X_te):,}".replace(",", "."))

    if tarea == "clasificacion":
        k = int(max(2, min(cfg["cv"], y_tr.value_counts().min())))
        cv = StratifiedKFold(n_splits=k, shuffle=True, random_state=semilla)
        scoring = "roc_auc" if binaria else "f1_macro"
        base = DummyClassifier(strategy="prior")
    else:
        cv = KFold(n_splits=cfg["cv"], shuffle=True, random_state=semilla)
        scoring, base = "r2", DummyRegressor()
    nombre_metrica = {"roc_auc": "AUC", "f1_macro": "F1 macro", "r2": "R²"}[scoring]
    y_cv = (y_tr == pos).astype(int) if binaria else y_tr  # roc_auc con etiquetas 0/1 sin ambigüedad

    print(f"3. Buscando hiperparámetros ({cfg['busqueda_iteraciones']} combinaciones por modelo, CV de {cv.get_n_splits()} pliegues)")
    n_busq = min(len(X_tr), cfg.get("max_filas_busqueda") or len(X_tr))
    i_busq = X_tr.sample(n_busq, random_state=semilla).index if n_busq < len(X_tr) else X_tr.index
    filas, mejores = [], {}
    prep = preprocesador(num, cat)
    r = cross_validate(Pipeline([("prep", prep), ("modelo", base)]), X_tr, y_cv, cv=cv, scoring=scoring)
    filas.append({"modelo": "Referencia", "cv_media": float(np.mean(r["test_score"])), "cv_desv": float(np.std(r["test_score"])),
                  "parametros": "{}", "segundos": 0.0})
    for nombre, (est, espacio) in candidatos(tarea, semilla).items():
        t = time.time()
        busq = RandomizedSearchCV(Pipeline([("prep", clone(prep)), ("modelo", est)]), espacio,
                                  n_iter=cfg["busqueda_iteraciones"], cv=cv, scoring=scoring,
                                  random_state=semilla, n_jobs=-1, refit=False, error_score=np.nan)
        busq.fit(X_tr.loc[i_busq], y_cv.loc[i_busq])
        res = pd.DataFrame(busq.cv_results_)
        j = int(res["mean_test_score"].fillna(-np.inf).idxmax())
        mejores[nombre] = Pipeline([("prep", clone(prep)), ("modelo", clone(est))]).set_params(**res.loc[j, "params"])
        params = {k.replace("modelo__", ""): (v if isinstance(v, (int, str, type(None))) else round(float(v), 5))
                  for k, v in res.loc[j, "params"].items()}
        filas.append({"modelo": nombre, "cv_media": float(res.loc[j, "mean_test_score"]),
                      "cv_desv": float(res.loc[j, "std_test_score"]), "parametros": json.dumps(params, ensure_ascii=False),
                      "segundos": round(time.time() - t, 1)})
        print(f"   {nombre:<22} {nombre_metrica} {filas[-1]['cv_media']:.4f} ± {filas[-1]['cv_desv']:.4f}")
    tabla = pd.DataFrame(filas)
    elegido = tabla.iloc[1:].sort_values("cv_media", ascending=False).iloc[0]["modelo"]
    tabla["elegido"] = tabla["modelo"] == elegido
    print(f"   Elegido: {elegido}")

    print("4. Entrenando el modelo elegido con todo el entrenamiento")
    modelo = mejores[elegido]
    umbral, tabla_umbral = None, None
    if binaria:
        prob_oof = cross_val_predict(clone(modelo), X_tr, y_tr, cv=cv, method="predict_proba", n_jobs=-1)
        clases_m = sorted(y_tr.unique())
        prob_oof = prob_oof[:, clases_m.index(pos)]
        umbral, tabla_umbral = elegir_umbral(y_tr, prob_oof, pos, cfg["criterio_umbral"], cfg["recall_minimo"])
        print(f"   Umbral elegido con predicciones fuera de pliegue: {umbral:.2f}")
    modelo.fit(X_tr, y_tr)

    print("5. Evaluando en prueba")
    prob_te = None
    if binaria:
        prob_te = modelo.predict_proba(X_te)[:, list(modelo.classes_).index(pos)]
        neg = [c for c in modelo.classes_ if c != pos][0]
        pred_te = np.where(prob_te >= umbral, pos, neg)
    else:
        pred_te = modelo.predict(X_te)
    m_te = metricas(tarea, y_te, pred_te, prob_te, pos)
    claves = ["auc", "auc_pr", "f1", "recall", "precision"] if binaria else (["f1_macro", "exactitud_balanceada"] if tarea == "clasificacion" else ["r2", "mae", "rmse"])
    ic = bootstrap(tarea, y_te, pred_te, prob_te, pos, claves, semilla=semilla)
    base_fit = clone(base).fit(X_tr, y_tr)
    m_base = metricas(tarea, y_te, base_fit.predict(X_te), None, pos)
    texto_base = (f"F1 macro {m_base['f1_macro']:.3f}" if tarea == "clasificacion" else f"R² {m_base['r2']:.3f} y MAE {m_base['mae']:.3f}")
    for k, v in m_te.items():
        print(f"   {k:<22} {v:.4f}" + (f"  (IC95 {ic[k][0]:.3f}–{ic[k][1]:.3f})" if k in ic else ""))

    print("6. Explicando el modelo")
    imp = permutation_importance(modelo, X_te, (y_te == pos).astype(int) if binaria else y_te,
                                 scoring=_scorer_binario(pos) if binaria else scoring,
                                 n_repeats=10, random_state=semilla, n_jobs=1)
    imp = (pd.DataFrame({"variable": X_te.columns, "importancia": imp.importances_mean, "desv": imp.importances_std})
           .sort_values("importancia", ascending=False, ignore_index=True))
    figuras = [fig_comparacion(tabla, nombre_metrica)]
    if binaria:
        figuras += figs_binaria(y_te, prob_te, pos, umbral, tabla_umbral)
    if tarea == "clasificacion":
        figuras.append(fig_matriz(y_te, pred_te, list(modelo.classes_)))
    else:
        figuras += figs_regresion(y_te, pred_te)
    figuras.append(fig_importancia(imp))
    top_num = [v for v in imp["variable"] if v in num and X_te[v].nunique() > 5][:3]
    if tarea == "regresion" or binaria:
        f = fig_dependencia(modelo, X_te, top_num, tarea, pos)
        if f:
            figuras.append(f)
    if cfg.get("curva_aprendizaje", True):
        n_lc = min(len(X_tr), 20000)
        Xl, yl = X_tr.sample(n_lc, random_state=semilla), None
        yl = y_cv.loc[Xl.index]
        f = fig_aprendizaje(clone(modelo), Xl, yl, cv, scoring, nombre_metrica)
        if f:
            figuras.append(f)
    seg = segmentos(df.loc[i_te].reset_index(drop=True), y_te.to_numpy(), pred_te, prob_te, cfg, pos)

    print("7. Guardando el modelo y los reportes")
    entradas = cfg["numericas"] + cfg["categoricas"] + cfg["fechas"]
    meta = {"proyecto": cfg["nombre"], "objetivo": cfg["objetivo"], "tarea": tarea, "modelo": elegido,
            "metrica_cv": nombre_metrica, "cv_media": float(tabla.loc[tabla["elegido"], "cv_media"].iloc[0]),
            "clases": [str(c) for c in modelo.classes_] if tarea == "clasificacion" else None,
            "positivo": pos, "umbral": umbral, "entradas": entradas, "columnas_modelo": list(X_tr.columns),
            "metricas_prueba": m_te, "intervalos_95": ic, "referencia_prueba": texto_base,
            "filas_entrenamiento": int(len(X_tr)), "filas_prueba": int(len(X_te)),
            "datos": cfg["datos"], "huella_datos": huella, "sklearn": sklearn.__version__,
            "python": sys.version.split()[0], "entrenado": datetime.now().isoformat(timespec="seconds"),
            "segundos": round(time.time() - t0, 1)}
    joblib.dump(modelo, C.MODELOS / "modelo.joblib")
    (C.MODELOS / "metadatos.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (C.MODELOS / "referencia.json").write_text(json.dumps(C.referencia(df.loc[i_tr], cfg), ensure_ascii=False), encoding="utf-8")
    tabla.to_csv(C.REPORTES / "comparacion_modelos.csv", index=False, encoding="utf-8-sig")
    imp.to_csv(C.REPORTES / "importancia.csv", index=False, encoding="utf-8-sig")
    seg.to_csv(C.REPORTES / "segmentos.csv", index=False, encoding="utf-8-sig")
    if tabla_umbral is not None:
        tabla_umbral.to_csv(C.REPORTES / "umbral.csv", index=False, encoding="utf-8-sig")
    pp = df.loc[i_te, [c for c in entradas if c in df]].copy()
    pp["real"] = y_te.to_numpy()
    pp["prediccion"] = pred_te
    if prob_te is not None:
        pp[f"probabilidad_{pos}"] = prob_te.round(4)
    pp.to_csv(C.REPORTES / "predicciones_prueba.csv", index=False, encoding="utf-8-sig")
    (C.REPORTES / "metricas.json").write_text(json.dumps({"prueba": m_te, "intervalos_95": ic, "referencia": m_base,
                                                          "figuras": figuras}, ensure_ascii=False, indent=2), encoding="utf-8")
    (C.MODELOS / "TARJETA_MODELO.md").write_text(tarjeta(cfg, meta, tabla, imp, seg), encoding="utf-8")
    registro = C.EXPERIMENTOS / "registro.csv"
    nuevo = not registro.exists()
    with registro.open("a", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        if nuevo:
            w.writerow(["fecha", "modelo", "metrica_cv", "cv_media", "metricas_prueba", "umbral", "parametros",
                        "iteraciones", "particion", "huella_datos", "segundos"])
        w.writerow([meta["entrenado"], elegido, nombre_metrica, round(meta["cv_media"], 5),
                    json.dumps({k: round(v, 5) for k, v in m_te.items()}), umbral,
                    tabla.loc[tabla["elegido"], "parametros"].iloc[0], cfg["busqueda_iteraciones"],
                    cfg["particion"], huella, meta["segundos"]])
    print(f"Listo en {meta['segundos']} s. Modelo: ml/modelos/modelo.joblib · Tarjeta: ml/modelos/TARJETA_MODELO.md")
    return 0


def _scorer_binario(pos):
    """AUC con la probabilidad de la clase positiva, para la importancia por permutación."""
    def puntaje(est, X, y01):
        p = est.predict_proba(X)[:, list(est.classes_).index(pos)]
        return roc_auc_score(y01, p)
    return puntaje


if __name__ == "__main__":
    sys.exit(main())
