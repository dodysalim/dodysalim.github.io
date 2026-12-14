# Machine learning: clientes_credito_ejemplo

Generado con DD Insight el 14/12/2026. Predice **`mora`**
(clasificación, clase positiva `Sí`).

## Resultado

Modelo elegido: **Regresión logística**, con AUC de 0,808 en validación cruzada.
En la partición de prueba (240 filas que el modelo nunca vio):

| Métrica | Valor | Intervalo 95 % |
|---|---|---|
| auc | 0,820 | 0,758 – 0,877 |
| auc_pr | 0,692 | 0,582 – 0,798 |
| f1 | 0,619 | 0,519 – 0,696 |
| recall | 0,767 | 0,669 – 0,857 |
| precision | 0,519 | 0,419 – 0,607 |

El modelo de referencia, que no aprende nada, obtiene F1 macro 0,410.

El umbral de **0,51** se eligió con predicciones fuera de pliegue (sin mirar la prueba). Para cambiarlo sin reentrenar: `python ml/src/predecir.py nuevos.csv --umbral 0.4`. La tabla `reportes/umbral.csv` muestra precisión, recall y casos marcados para cada umbral.

La tarjeta completa del modelo está en [`modelos/TARJETA_MODELO.md`](modelos/TARJETA_MODELO.md) y el análisis
explicado paso a paso en [`notebooks/modelado.ipynb`](notebooks/modelado.ipynb).

## Cómo está hecho

1. **Datos:** parte de la capa plata (`datos/plata/datos_limpios.csv`). Las fechas se convierten en año, mes, día de la semana
   y días transcurridos. Variables excluidas: `id_cliente` (identificador).
2. **Partición:** 20 % para prueba, separado antes de todo lo demás (aleatoria).
3. **Preprocesamiento dentro del pipeline:** imputación (mediana con indicador de vacío, o categoría "(vacío)"),
   escalado y one-hot con categorías raras agrupadas. Se ajusta solo con entrenamiento, así no hay fuga de información.
4. **Modelos:** referencia, regresión logística, bosque aleatorio y gradient boosting,
   cada uno con búsqueda aleatoria de 12 combinaciones de hiperparámetros y validación cruzada de 5 pliegues.
   Las clases desbalanceadas se compensan con pesos.
5. **Elección:** gana el mejor puntaje en validación cruzada; la prueba se usa una sola vez, al final.
6. **Evaluación:** métricas en prueba con intervalos de confianza por bootstrap, curvas ROC y precisión-recall, calibración, matriz de confusión y curva de aprendizaje.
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
docker build -f ml/Dockerfile -t modelo-clientes-credito-ejemplo .
docker run -p 8000:8000 modelo-clientes-credito-ejemplo
```

Ejemplo de llamada a la API:

```bash
curl -X POST http://localhost:8000/predecir -H "Content-Type: application/json" \
     -d '{"registros": [{"edad": ..., "ingreso_mensual": ..., "antiguedad_laboral_anios": ...}]}'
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
