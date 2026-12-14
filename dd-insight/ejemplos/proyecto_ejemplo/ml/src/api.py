"""API para servir el modelo con FastAPI.

Uso (desde la carpeta del proyecto):
    pip install fastapi uvicorn
    uvicorn api:app --app-dir ml/src --port 8000
Luego abre http://localhost:8000/docs para probarla desde el navegador.

Rutas:
    GET  /salud     estado del servicio y del modelo
    GET  /modelo    metadatos, métricas y columnas de entrada
    POST /predecir  {"registros": [{...}, {...}]} → una predicción por registro
Generado por DD Insight; puedes editarlo.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))
from predecir import cargar, predecir  # noqa: E402

app = FastAPI(title="Modelo de DD Insight", version="1.0",
              description="Predicciones del modelo entrenado con ml/src/entrenar.py")


class Solicitud(BaseModel):
    registros: list[dict[str, Any]] = Field(..., min_length=1, max_length=10000)
    umbral: float | None = Field(None, ge=0, le=1, description="Solo clasificación binaria")


@app.get("/salud")
def salud():
    try:
        _, meta, _ = cargar()
        return {"estado": "ok", "modelo": meta["modelo"], "entrenado": meta["entrenado"]}
    except FileNotFoundError as e:
        raise HTTPException(503, str(e))


@app.get("/modelo")
def info_modelo():
    _, meta, _ = cargar()
    campos = ("proyecto", "objetivo", "tarea", "modelo", "positivo", "umbral", "clases", "entradas",
              "metricas_prueba", "intervalos_95", "entrenado")
    return {k: meta.get(k) for k in campos}


@app.post("/predecir")
def predecir_api(s: Solicitud):
    df = pd.DataFrame(s.registros)
    try:
        res = predecir(df, s.umbral)
    except ValueError as e:
        raise HTTPException(422, str(e))
    _, meta, _ = cargar()
    nuevas = [c for c in res.columns if c not in df.columns]
    return {"modelo": meta["modelo"], "predicciones": res[nuevas].to_dict("records")}
