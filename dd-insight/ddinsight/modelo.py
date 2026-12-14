"""Entrenamiento y evaluación de modelos base con scikit-learn."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import (HistGradientBoostingClassifier, HistGradientBoostingRegressor,
                              RandomForestClassifier, RandomForestRegressor)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score,
                             mean_absolute_error, mean_squared_error, precision_score, r2_score,
                             recall_score, roc_auc_score, roc_curve)
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


@dataclass
class Resultado:
    tarea: str
    objetivo: str
    variables: list[str]
    excluidas: list[str]
    n_train: int
    n_test: int
    tabla: pd.DataFrame
    mejor: str
    pipeline: Pipeline
    importancia: pd.DataFrame
    extra: dict = field(default_factory=dict)


def tipo_tarea(serie: pd.Series, tipo: str) -> str | None:
    if tipo == "cat":
        return "clasificacion"
    if tipo == "num":
        s = serie.dropna()
        return "clasificacion" if s.nunique() <= 10 and np.all(np.mod(s, 1) == 0) else "regresion"
    return None


def _preparador(X: pd.DataFrame, num: list[str], cat: list[str]) -> ColumnTransformer:
    return ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("esc", StandardScaler())]), num),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="constant", fill_value="(vacío)")),
                          ("ohe", OneHotEncoder(handle_unknown="ignore", max_categories=13))]), cat),
    ])


def entrenar(df: pd.DataFrame, tipos: dict[str, str], objetivo: str, semilla: int = 42,
             muestra: int | None = 50000, cv: int = 5) -> Resultado:
    tarea = tipo_tarea(df[objetivo], tipos[objetivo])
    if tarea is None:
        raise ValueError("La columna objetivo debe ser numérica o categórica.")
    d = df[df[objetivo].notna()]
    if muestra and len(d) > muestra:
        d = d.sample(muestra, random_state=semilla)
    variables = [c for c in d.columns if c != objetivo and tipos.get(c) in ("num", "cat")]
    excluidas = [c for c in d.columns if c != objetivo and c not in variables]
    num = [c for c in variables if tipos[c] == "num"]
    cat = [c for c in variables if tipos[c] == "cat"]
    X = d[variables].copy()
    for c in cat:
        X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
    y = d[objetivo]
    if tarea == "clasificacion":
        y = y.astype(str)
        top = y.value_counts().index[:9]
        if y.nunique() > 10:
            y = y.where(y.isin(top), "Otros")
    if len(d) < 30 or not variables:
        raise ValueError("Hay muy pocas filas o columnas útiles para entrenar un modelo.")
    estrat = y if tarea == "clasificacion" and y.value_counts().min() >= 2 else None
    X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, random_state=semilla, stratify=estrat)

    if tarea == "clasificacion":
        binaria = y.nunique() == 2
        pos = y.value_counts().index[-1] if binaria else None
        modelos = {
            "Referencia (clase más frecuente)": DummyClassifier(strategy="most_frequent"),
            "Regresión logística": LogisticRegression(max_iter=2000, class_weight="balanced"),
            "Bosque aleatorio": RandomForestClassifier(n_estimators=300, min_samples_leaf=2, class_weight="balanced_subsample",
                                                       n_jobs=-1, random_state=semilla),
            "Gradient boosting": HistGradientBoostingClassifier(random_state=semilla),
        }
        scoring = "roc_auc" if binaria else "f1_macro"
        kf = StratifiedKFold(n_splits=min(cv, int(y_tr.value_counts().min())) if y_tr.value_counts().min() >= 2 else 2,
                             shuffle=True, random_state=semilla)
    else:
        binaria, pos = False, None
        modelos = {
            "Referencia (promedio)": DummyRegressor(),
            "Regresión lineal (Ridge)": Ridge(alpha=1.0),
            "Bosque aleatorio": RandomForestRegressor(n_estimators=300, min_samples_leaf=2, n_jobs=-1, random_state=semilla),
            "Gradient boosting": HistGradientBoostingRegressor(random_state=semilla),
        }
        scoring = "r2"
        kf = KFold(n_splits=cv, shuffle=True, random_state=semilla)

    filas, ajustados = [], {}
    for nombre, est in modelos.items():
        pipe = Pipeline([("prep", _preparador(X, num, cat)), ("modelo", est)])
        cv_scores = cross_val_score(pipe, X_tr, y_tr, cv=kf, scoring=scoring)
        pipe.fit(X_tr, y_tr)
        ajustados[nombre] = pipe
        pred = pipe.predict(X_te)
        fila = {"modelo": nombre, f"cv_{scoring}": float(np.mean(cv_scores)), "cv_desv": float(np.std(cv_scores))}
        if tarea == "clasificacion":
            fila.update(exactitud=accuracy_score(y_te, pred), exactitud_balanceada=balanced_accuracy_score(y_te, pred),
                        f1_macro=f1_score(y_te, pred, average="macro"))
            if binaria:
                prob = pipe.predict_proba(X_te)[:, list(pipe.classes_).index(pos)]
                fila.update(auc=roc_auc_score(y_te == pos, prob), precision=precision_score(y_te, pred, pos_label=pos, zero_division=0),
                            recall=recall_score(y_te, pred, pos_label=pos), f1=f1_score(y_te, pred, pos_label=pos))
        else:
            fila.update(r2=r2_score(y_te, pred), mae=mean_absolute_error(y_te, pred),
                        rmse=float(np.sqrt(mean_squared_error(y_te, pred))))
        filas.append(fila)
    tabla = pd.DataFrame(filas)
    candidatos = tabla.iloc[1:]
    mejor = candidatos.sort_values(f"cv_{scoring}", ascending=False).iloc[0]["modelo"]
    pipe = ajustados[mejor]

    imp = permutation_importance(pipe, X_te, y_te, scoring=scoring,
                                 n_repeats=5, random_state=semilla, n_jobs=1)
    importancia = (pd.DataFrame({"variable": variables, "importancia": imp.importances_mean, "desv": imp.importances_std})
                   .sort_values("importancia", ascending=False).reset_index(drop=True))
    extra: dict = {"scoring": scoring, "binaria": binaria, "positiva": pos, "y_test": y_te, "pred": pipe.predict(X_te)}
    if tarea == "clasificacion":
        clases = list(pipe.classes_)
        extra["clases"] = clases
        extra["matriz"] = confusion_matrix(y_te, extra["pred"], labels=clases)
        if binaria:
            prob = pipe.predict_proba(X_te)[:, clases.index(pos)]
            fpr, tpr, _ = roc_curve(y_te == pos, prob)
            extra.update(fpr=fpr, tpr=tpr, auc=roc_auc_score(y_te == pos, prob))
    return Resultado(tarea, objetivo, variables, excluidas, len(X_tr), len(X_te), tabla, mejor, pipe, importancia, extra)
