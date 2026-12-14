"""Pruebas del modelo. Correr desde la carpeta del proyecto: python -m pytest ml/tests -q
Generado por DD Insight; puedes editarlo.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
import comun as C  # noqa: E402
from predecir import cargar, predecir  # noqa: E402


@pytest.fixture(scope="module")
def muestra():
    cfg = C.leer_config()
    df = C.leer_datos(cfg)
    return df.sample(min(50, len(df)), random_state=0).reset_index(drop=True)


def test_artefactos_existen():
    for archivo in ("modelo.joblib", "metadatos.json", "referencia.json", "TARJETA_MODELO.md"):
        assert (C.MODELOS / archivo).exists(), archivo


def test_supera_a_la_referencia():
    meta = json.loads((C.MODELOS / "metadatos.json").read_text(encoding="utf-8"))
    tabla = pd.read_csv(C.REPORTES / "comparacion_modelos.csv")
    ref = tabla.loc[tabla["modelo"] == "Referencia", "cv_media"].iloc[0]
    assert meta["cv_media"] > ref, "El modelo no supera al modelo de referencia"


def test_predice_una_fila_por_registro(muestra):
    entrada = muestra.drop(columns=[C.leer_config()["objetivo"]])
    res = predecir(entrada)
    assert len(res) == len(entrada)
    assert res["prediccion"].notna().all()


def test_probabilidades_validas(muestra):
    _, meta, _ = cargar()
    if not meta.get("positivo"):
        pytest.skip("no es clasificación binaria")
    res = predecir(muestra)
    p = res[f"probabilidad_{meta['positivo']}"]
    assert p.between(0, 1).all()
    assert set(res["prediccion"]) <= set(meta["clases"])


def test_es_determinista(muestra):
    a, b = predecir(muestra), predecir(muestra)
    pd.testing.assert_frame_equal(a, b)


def test_tolera_vacios_y_categorias_nuevas(muestra):
    cfg = C.leer_config()
    raro = muestra.head(3).copy()
    for c in cfg["categoricas"]:
        raro[c] = "valor_que_nunca_vimos"
    for c in cfg["numericas"][:2]:
        raro[c] = np.nan
    res = predecir(raro)
    assert len(res) == 3


def test_rechaza_columnas_faltantes(muestra):
    cfg = C.leer_config()
    entradas = cfg["numericas"] + cfg["categoricas"]
    with pytest.raises(ValueError, match="Faltan columnas"):
        predecir(muestra.drop(columns=entradas[:1]))


def test_deriva_cero_con_los_mismos_datos():
    cfg = C.leer_config()
    df = C.leer_datos(cfg)
    ref = C.referencia(df, cfg)
    tabla = C.deriva(df, ref)
    assert (tabla["psi"] < 0.01).all()


def test_api(muestra):
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient
    from api import app
    cli = TestClient(app)
    assert cli.get("/salud").json()["estado"] == "ok"
    registros = json.loads(muestra.head(3).to_json(orient="records", date_format="iso"))
    r = cli.post("/predecir", json={"registros": registros})
    assert r.status_code == 200, r.text
    assert len(r.json()["predicciones"]) == 3
    assert cli.post("/predecir", json={"registros": [{"columna_rara": 1}]}).status_code == 422
