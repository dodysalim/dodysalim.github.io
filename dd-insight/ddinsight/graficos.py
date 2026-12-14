"""Gráficos con la identidad DD, devueltos como SVG en texto para incrustar en el informe."""
from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

NOCHE, PANEL, LINEA = "#0b1433", "#121f4d", "#26347a"
TINTA, SUAVE, TENUE = "#f3f5ff", "#b9c1e6", "#8d97c7"
AZUL, TURQUESA, AMARILLO, ROJO = "#3b4fd8", "#4fc1c6", "#f7e463", "#e8452c"

plt.rcParams.update({
    "figure.facecolor": PANEL, "axes.facecolor": PANEL, "savefig.facecolor": PANEL,
    "axes.edgecolor": LINEA, "axes.labelcolor": SUAVE, "xtick.color": TENUE, "ytick.color": TENUE,
    "text.color": TINTA, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": False, "svg.fonttype": "none", "font.family": "sans-serif",
})


def _svg(fig) -> str:
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    s = buf.getvalue()
    s = s[s.find("<svg"):]
    return s.replace("<svg ", '<svg class="ch" preserveAspectRatio="xMidYMid meet" ', 1)


def histograma(s: pd.Series, color: str = TURQUESA) -> str:
    a = s.dropna()
    lo, hi = a.quantile([0.005, 0.995])
    a = a[(a >= lo) & (a <= hi)] if hi > lo else a
    fig, ax = plt.subplots(figsize=(3.4, 1.6))
    ax.hist(a, bins=min(24, max(2, a.nunique())), color=color, edgecolor=PANEL)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    return _svg(fig)


def barras(etiquetas, valores, color: str = AMARILLO, formato: str = "{:.0f}", ancho: float = 3.4) -> str:
    etiquetas = [str(e)[:24] for e in etiquetas][::-1]
    valores = list(valores)[::-1]
    fig, ax = plt.subplots(figsize=(ancho, 0.32 * len(valores) + 0.4))
    cols = [color if v >= 0 else ROJO for v in valores] if not isinstance(color, list) else color[::-1]
    ax.barh(etiquetas, np.abs(valores), color=cols, height=0.62)
    for i, v in enumerate(valores):
        ax.text(abs(v), i, " " + formato.format(v), va="center", color=SUAVE, fontsize=8.5)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.margins(x=0.22)
    return _svg(fig)


def por_mes(s: pd.Series) -> str:
    c = s.dropna().dt.to_period("M").value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(3.4, 1.6))
    ax.bar(range(len(c)), c.values, color=AZUL)
    if len(c):
        ax.set_xticks([0, len(c) - 1], [str(c.index[0]), str(c.index[-1])])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    return _svg(fig)


def mapa_calor(corr: pd.DataFrame) -> str:
    n = len(corr)
    fig, ax = plt.subplots(figsize=(0.55 * n + 2.2, 0.5 * n + 1.4))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("dd", [ROJO, PANEL, TURQUESA])
    ax.imshow(corr.values, cmap=cmap, vmin=-1, vmax=1)
    ax.set_xticks(range(n), [c[:16] for c in corr.columns], rotation=60, ha="right")
    ax.set_yticks(range(n), [c[:16] for c in corr.index])
    for i in range(n):
        for j in range(n):
            v = corr.values[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=7.5,
                    color=NOCHE if abs(v) > 0.6 else TINTA)
    for s in ax.spines.values():
        s.set_visible(False)
    return _svg(fig)


def roc(fpr, tpr, auc: float) -> str:
    fig, ax = plt.subplots(figsize=(3.6, 3.2))
    ax.plot([0, 1], [0, 1], ls="--", color=TENUE, lw=1)
    ax.plot(fpr, tpr, color=AMARILLO, lw=2.5)
    ax.set_xlabel("Tasa de falsos positivos")
    ax.set_ylabel("Tasa de verdaderos positivos")
    ax.text(0.55, 0.12, f"AUC {auc:.3f}", color=AMARILLO, fontsize=13, fontweight="bold")
    return _svg(fig)


def confusion(m, clases) -> str:
    k = len(clases)
    fig, ax = plt.subplots(figsize=(0.7 * k + 1.8, 0.6 * k + 1.4))
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("dd", [PANEL, TURQUESA])
    ax.imshow(m, cmap=cmap)
    ax.set_xticks(range(k), [str(c)[:12] for c in clases], rotation=30, ha="right")
    ax.set_yticks(range(k), [str(c)[:12] for c in clases])
    ax.set_xlabel("Predicho")
    ax.set_ylabel("Real")
    for i in range(k):
        for j in range(k):
            ax.text(j, i, str(m[i, j]), ha="center", va="center", color=NOCHE if m[i, j] > m.max() * 0.6 else TINTA)
    for s in ax.spines.values():
        s.set_visible(False)
    return _svg(fig)


def real_vs_pred(y, p) -> str:
    y, p = np.asarray(y, float), np.asarray(p, float)
    idx = np.arange(len(y))[:: max(1, len(y) // 800)]
    fig, ax = plt.subplots(figsize=(3.8, 3.2))
    lo, hi = np.nanmin([y.min(), p.min()]), np.nanmax([y.max(), p.max()])
    ax.plot([lo, hi], [lo, hi], ls="--", color=AMARILLO, lw=1.5)
    ax.scatter(y[idx], p[idx], s=10, color=TURQUESA, alpha=0.55, linewidths=0)
    ax.set_xlabel("Valor real")
    ax.set_ylabel("Predicción")
    return _svg(fig)
