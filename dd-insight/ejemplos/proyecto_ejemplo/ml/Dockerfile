# Imagen para servir el modelo con la API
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
