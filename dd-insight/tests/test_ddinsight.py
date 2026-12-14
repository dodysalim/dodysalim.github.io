import json

import pandas as pd
import pytest

import ddinsight as dd
from ddinsight.cli import main
from ddinsight.perfil import a_numero, perfilar


@pytest.fixture(scope="module")
def ejemplo():
    return dd.datos_ejemplo(500, semilla=1)


def test_conversion_de_numeros():
    s = pd.Series(["1.234.567", "1.234,5", "1,234.5", "3,5", "$ 20", "15%", "abc"])
    out = a_numero(s).tolist()
    assert out[:6] == [1234567, 1234.5, 1234.5, 3.5, 20, 0.15]
    assert pd.isna(out[6])


def test_perfil_detecta_tipos(ejemplo):
    p, df = perfilar(ejemplo.astype(str).replace("nan", ""))
    tipos = {c.nombre: c.tipo for c in p.columnas}
    assert tipos["id_cliente"] == "id"
    assert tipos["fecha_solicitud"] == "fecha"
    assert tipos["edad"] == "num"
    assert tipos["ingreso_mensual"] == "num"
    assert tipos["provincia"] == "cat"
    assert tipos["pais"] == "const"
    assert p.duplicados == 15
    assert 0 <= p.calidad <= 100


def test_clasificacion_completa(ejemplo, tmp_path):
    res = dd.analizar(ejemplo, objetivo="auto", salida=tmp_path)
    assert res["objetivo"] == "mora"
    m = res["modelo"]
    assert m.tarea == "clasificacion"
    auc = m.tabla.set_index("modelo").loc[m.mejor, "auc"]
    assert auc > 0.65
    assert "pais" not in res["datos"].columns
    assert res["datos"].duplicated().sum() == 0
    for f in ("informe.html", "datos_limpios.csv", "resumen.json", "modelo.joblib"):
        assert (tmp_path / f).exists()
    resumen = json.loads((tmp_path / "resumen.json").read_text(encoding="utf-8"))
    assert resumen["modelo"]["mejor"] == m.mejor
    html = (tmp_path / "informe.html").read_text(encoding="utf-8")
    assert html.startswith("<!DOCTYPE html>") and "Modelo: gana" in html


def test_regresion(ejemplo, tmp_path):
    res = dd.analizar(ejemplo, objetivo="monto_prestamo", salida=tmp_path)
    assert res["modelo"].tarea == "regresion"
    assert res["modelo"].tabla.set_index("modelo").loc[res["modelo"].mejor, "r2"] > 0.2


def test_sin_objetivo_y_cli(tmp_path):
    csv = tmp_path / "e.csv"
    assert main(["ejemplo", "-s", str(csv), "-n", "300"]) == 0
    assert main(["analizar", str(csv), "-o", "ninguno", "-s", str(tmp_path / "r")]) == 0
    assert not (tmp_path / "r" / "modelo.joblib").exists()
    assert main(["analizar", str(csv), "-o", "no_existe", "-s", str(tmp_path / "r2")]) == 1


def test_html_escapa_nombres(tmp_path):
    df = pd.DataFrame({"<b>x</b>": range(60), "clase": ["a", "b"] * 30})
    res = dd.analizar(df, objetivo="clase", salida=None)
    assert "<b>x</b>" not in res["html"].split("<style>")[1].split("</style>")[1].replace("<b>x</b></", "")


def test_proyecto_completo(tmp_path):
    import sqlite3

    from openpyxl import load_workbook

    from ddinsight.proyecto import crear_proyecto, leer_plata

    fuente = tmp_path / "clientes.csv"
    dd.datos_ejemplo(400, semilla=3).to_csv(fuente, index=False)
    r = crear_proyecto(fuente, tmp_path / "proy", objetivo="mora", ejecutar_notebook=False, ml_rapido=True)
    raiz = r["carpeta"]
    assert all(v["ok"] for v in r["calidad"]["validaciones"])
    plata = leer_plata(raiz, r["config"])
    assert len(plata) == len(r["resultado"]["datos"])
    con = sqlite3.connect(raiz / "datos/almacen.sqlite")
    assert con.execute("SELECT COUNT(*) FROM vista_analitica").fetchone()[0] == len(plata)
    assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    wb = load_workbook(raiz / "excel/reporte.xlsx")
    assert {"Datos", "Resumen", "Tendencia", "Correlaciones", "Modelo"} <= set(wb.sheetnames)
    for f in ("powerbi/GUIA_POWERBI.md", "powerbi/medidas.dax", "powerbi/consultas_power_query.pq",
              "powerbi/tema_dd.json", "python/eda.ipynb", "informe/informe.html", "README.md"):
        assert (raiz / f).exists(), f
    assert "Tasa mora = DIVIDE" in (raiz / "powerbi/medidas.dax").read_text(encoding="utf-8")
    json.loads((raiz / "powerbi/tema_dd.json").read_text(encoding="utf-8"))


def test_etl_es_reproducible(tmp_path):
    import subprocess
    import sys

    from ddinsight.proyecto import crear_proyecto

    fuente = tmp_path / "datos.csv"
    dd.datos_ejemplo(300, semilla=5).to_csv(fuente, index=False)
    r = crear_proyecto(fuente, tmp_path / "p", objetivo="ingreso_mensual", ejecutar_notebook=False, ml=False)
    antes = (r["carpeta"] / "datos/oro/hechos.csv").read_text(encoding="utf-8")
    corrida = subprocess.run([sys.executable, str(r["carpeta"] / "ingenieria/etl.py")], capture_output=True, text=True)
    assert corrida.returncode == 0, corrida.stderr
    assert (r["carpeta"] / "datos/oro/hechos.csv").read_text(encoding="utf-8") == antes


def test_proyecto_ml(tmp_path):
    """La carpeta ml/ entrena, supera a la referencia, predice y pasa sus propias pruebas."""
    import json
    import subprocess
    import sys

    from ddinsight import datos_ejemplo
    from ddinsight.proyecto import crear_proyecto

    fuente = tmp_path / "creditos.csv"
    datos_ejemplo(600).to_csv(fuente, index=False)
    r = crear_proyecto(fuente, tmp_path / "ml_proy", objetivo="mora", ejecutar_notebook=False, ml_rapido=True)
    ml = r["carpeta"] / "ml"
    meta = json.loads((ml / "modelos/metadatos.json").read_text(encoding="utf-8"))
    assert meta["tarea"] == "clasificacion" and meta["umbral"] is not None
    assert meta["metricas_prueba"]["auc"] > 0.6
    for archivo in ("README_ML.md", "Dockerfile", "src/api.py", "modelos/TARJETA_MODELO.md",
                    "reportes/umbral.csv", "experimentos/registro.csv", "notebooks/modelado.ipynb"):
        assert (ml / archivo).exists(), archivo
    pruebas = subprocess.run([sys.executable, "-m", "pytest", "ml/tests", "-q", "-p", "no:cacheprovider"],
                             capture_output=True, text=True, cwd=r["carpeta"])
    assert pruebas.returncode == 0, pruebas.stdout[-2000:]
