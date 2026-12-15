"""Pruebas del equipo de IA con un servidor local que imita las APIs de OpenAI y Gemini (no gasta créditos)."""
from __future__ import annotations

import json
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ddinsight import ia

EJEMPLO = Path(__file__).resolve().parents[1] / "ejemplos/proyecto_ejemplo"

INFORME = """# Informe del equipo de IA: prueba
## Resumen ejecutivo
El modelo logra un AUC de **0,82** y detecta el 77 % de la mora.
## Hallazgos principales
- La tasa de mora es 30,58 %.
- Una cifra inventada: 4.321 clientes.
"""


class _Mock(BaseHTTPRequestHandler):
    llamadas: list = []

    def log_message(self, *a):
        pass

    def _enviar(self, codigo, datos):
        cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _texto(self, sistema, usuario):
        if "respondes preguntas" in sistema:
            if "RESULTADO" in usuario:
                return json.dumps({"respuesta": "Santa Elena tiene la tasa más alta: 36,6 %."})
            return json.dumps({"sql": "SELECT provincia, AVG(mora='Sí')*100 AS tasa FROM vista_analitica "
                                      "GROUP BY 1 ORDER BY 2 DESC LIMIT 3"})
        if "informe final" in sistema:
            return INFORME
        if "revisor" in sistema:
            return "## Veredicto\n8/10. Bien respaldado."
        return "## Resumen ejecutivo\nAUC 0,82."

    def do_GET(self):
        _Mock.llamadas.append(("GET", self.path, dict(self.headers)))
        if self.path.startswith("/openai/models"):
            if self.headers.get("Authorization") != "Bearer sk-prueba":
                return self._enviar(401, {"error": {"message": "Incorrect API key"}})
            return self._enviar(200, {"data": [
                {"id": "gpt-9-audio", "created": 30}, {"id": "gpt-9-sol", "created": 20},
                {"id": "gpt-9-sol-2026-11-01", "created": 25}, {"id": "text-embedding-9", "created": 40},
                {"id": "gpt-8", "created": 10}]})
        if self.path.startswith("/gemini/models"):
            return self._enviar(200, {"models": [
                {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.6-flash", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-4-pro-preview", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/gemini-3.9-flash-lite", "supportedGenerationMethods": ["generateContent"]},
                {"name": "models/text-embedding-5", "supportedGenerationMethods": ["embedContent"]}]})
        self._enviar(404, {"error": {"message": "no existe"}})

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        cuerpo = json.loads(self.rfile.read(n) or b"{}")
        _Mock.llamadas.append(("POST", self.path, cuerpo))
        if self.path == "/openai/responses":
            texto = self._texto(cuerpo["instructions"], cuerpo["input"])
            return self._enviar(200, {"status": "completed", "output": [
                {"type": "reasoning", "summary": []},
                {"type": "message", "content": [{"type": "output_text", "text": texto}]}],
                "usage": {"input_tokens": 100, "output_tokens": 20}})
        if self.path.startswith("/gemini/models/") and self.path.endswith(":generateContent"):
            if self.headers.get("x-goog-api-key") != "gm-prueba":
                return self._enviar(400, {"error": {"message": "API key not valid. Please pass a valid API key."}})
            texto = self._texto(cuerpo["systemInstruction"]["parts"][0]["text"], cuerpo["contents"][0]["parts"][0]["text"])
            return self._enviar(200, {"candidates": [{"content": {"parts": [{"text": "pensando", "thought": True},
                                                                           {"text": texto}]}}],
                                      "usageMetadata": {"promptTokenCount": 90, "candidatesTokenCount": 15}})
        self._enviar(404, {"error": {"message": "no existe"}})


@pytest.fixture()
def servidor(monkeypatch):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Mock)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    for var in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "DDINSIGHT_OPENAI_MODEL", "DDINSIGHT_GEMINI_MODEL"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("DDINSIGHT_OPENAI_URL", url + "/openai")
    monkeypatch.setenv("DDINSIGHT_GEMINI_URL", url + "/gemini")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    _Mock.llamadas = []
    yield url
    srv.shutdown()


@pytest.fixture()
def proyecto(tmp_path):
    destino = tmp_path / "proyecto"
    shutil.copytree(EJEMPLO, destino, ignore=shutil.ignore_patterns("ia", "__pycache__"))
    return destino


def test_eleccion_de_modelos(servidor, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-prueba")
    monkeypatch.setenv("GEMINI_API_KEY", "gm-prueba")
    assert ia.ChatGPT().modelo == "gpt-9-sol"          # sin audio, embeddings ni versiones con fecha
    assert ia.Gemini().modelo == "gemini-3.8-flash"    # Flash estable más nuevo, sin lite ni preview
    assert ia.ChatGPT("gpt-8").modelo == "gpt-8"


def test_errores_claros(servidor, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-mala")
    with pytest.raises(ia.ErrorIA, match="no es válida"):
        ia.ChatGPT().modelo
    with pytest.raises(ia.ErrorIA, match="GEMINI_API_KEY"):
        ia.Gemini()


def test_env_no_pisa_variables(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "ya-definida")
    (tmp_path / ".env").write_text("OPENAI_API_KEY=del-archivo\nGEMINI_API_KEY='gm-archivo'\nOTRA=x\n", encoding="utf-8")
    ia.cargar_env(tmp_path)
    assert ia.clave("chatgpt") == "ya-definida" and ia.clave("gemini") == "gm-archivo"
    assert "OTRA" not in __import__("os").environ


def test_expediente_sin_filas(proyecto):
    exp = ia.expediente(proyecto)
    texto = json.dumps(exp, ensure_ascii=False)
    assert exp["machine_learning"]["modelo"] and exp["objetivo"]["columna"] == "mora"
    assert "C10001" not in texto  # ningún valor de identificador
    assert len(texto) < 40000


def test_verificacion_de_cifras(proyecto):
    ver = ia.verificar_cifras(INFORME, ia.expediente(proyecto))
    assert [x["cifra"] for x in ver["sin_respaldo"]] == ["4.321"]


def test_equipo_completo(servidor, proyecto, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-prueba")
    monkeypatch.setenv("GEMINI_API_KEY", "gm-prueba")
    r = ia.equipo_ia(proyecto, log=lambda *a: None)
    carpeta = proyecto / "ia"
    for f in ("expediente.json", "analisis_chatgpt.md", "analisis_gemini.md", "revision_chatgpt_a_gemini.md",
              "revision_gemini_a_chatgpt.md", "informe_ia.md", "informe_ia.html", "verificacion_cifras.json",
              "registro_ia.json", "LEEME.md"):
        assert (carpeta / f).exists(), f
    assert "4.321" in r["informe"] and "Verificación automática" in r["informe"]
    assert r["registro"]["proveedores"]["chatgpt"]["llamadas"] == 2
    assert r["registro"]["proveedores"]["gemini"]["llamadas"] == 3  # analiza, revisa y escribe el final
    enviado = json.dumps([c for c in _Mock.llamadas if c[0] == "POST"], ensure_ascii=False)
    assert "sk-prueba" not in enviado and "C10001" not in enviado   # ni claves en el cuerpo ni filas de datos
    assert "<h1>" in (carpeta / "informe_ia.html").read_text(encoding="utf-8")


def test_una_sola_ia(servidor, proyecto, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gm-prueba")
    r = ia.equipo_ia(proyecto, log=lambda *a: None)
    assert list(r["registro"]["proveedores"]) == ["gemini"]
    assert (proyecto / "ia/revision_gemini_a_gemini.md").exists()


def test_preguntar_con_sql(servidor, proyecto, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-prueba")
    r = ia.preguntar(proyecto, "¿Qué provincia tiene más mora?", "chatgpt")
    assert "Santa Elena" in r["respuesta"] and r["consultas"][0]["filas"] == 3


def test_sql_solo_lectura(proyecto):
    base = proyecto / "datos/almacen.sqlite"
    for sql in ("DELETE FROM hechos", "SELECT 1; DROP TABLE hechos", "ATTACH DATABASE 'x' AS x",
                "WITH a AS (SELECT 1) INSERT INTO dim_canal VALUES (99, 'x')"):
        with pytest.raises(ia.ErrorIA):
            ia.consultar(base, sql)
    assert len(ia.consultar(base, "SELECT * FROM hechos")) == 200


def test_markdown_a_html():
    h = ia.md_a_html("# T\n\nHola **x** <script>\n\n- a\n- b\n\n| a | b |\n|---|---|\n| 1 | 2 |\n", "t")
    assert "<h1>T</h1>" in h and "<b>x</b>" in h and "&lt;script&gt;" in h and "<td>1</td>" in h
