# Tarjeta del modelo · clientes_credito_ejemplo

Generada el 2026-12-14 14:39 con scikit-learn 1.10.0.

## Qué predice

- **Objetivo:** `mora` (clasificación).
- **Clase positiva:** `Sí`. Se marca un caso cuando su probabilidad llega a **0.51** (criterio: máximo F1).
- **Modelo elegido:** Regresión logística, por su puntaje en validación cruzada (AUC).
- **Datos:** 960 filas de entrenamiento y 240 de prueba (partición aleatoria).
- **Variables de entrada:** 12 (`edad`, `ingreso_mensual`, `antiguedad_laboral_anios`, `monto_prestamo`, `plazo_meses`, `puntaje_buro`, `num_tarjetas`, `provincia`, `estado_civil`, `tipo_vivienda`, `canal`, `fecha_solicitud`).

## Resultado en prueba

| Métrica | Valor | Intervalo 95 % |
|---|---|---|
| auc | 0.820 | 0.758 – 0.877 |
| auc_pr | 0.692 | 0.582 – 0.798 |
| f1 | 0.619 | 0.519 – 0.696 |
| recall | 0.767 | 0.669 – 0.857 |
| precision | 0.519 | 0.419 – 0.607 |
| exactitud_balanceada | 0.728 | — |
| exactitud | 0.713 | — |
| f1_macro | 0.694 | — |
| brier | 0.183 | — |

El modelo de referencia (sin aprender nada) obtiene F1 macro 0.410.

## Comparación de modelos (validación cruzada)

| Modelo | Media | Desv. |
|---|---|---|
| Regresión logística ✔ | 0.808 | 0.025 |
| Bosque aleatorio | 0.793 | 0.034 |
| Gradient boosting | 0.778 | 0.023 |
| Referencia | 0.500 | 0.000 |

## Variables que más pesan

- `puntaje_buro`: 0.2029
- `monto_prestamo`: 0.0546
- `plazo_meses`: 0.0407
- `ingreso_mensual`: 0.0377
- `antiguedad_laboral_anios`: 0.0120
- `num_tarjetas`: 0.0080
- `estado_civil`: 0.0024
- `fecha_solicitud__dias`: 0.0019

## Desempeño por segmento

Revisa estas diferencias antes de usar el modelo: un segmento con mucho peor resultado necesita más datos o un trato aparte. La tabla completa está en `reportes/segmentos.csv`.

## Límites y uso responsable

- Las métricas vienen de una sola partición de prueba; el intervalo muestra cuánto pueden variar.
- La limpieza de la capa plata (acotar extremos, rellenar vacíos) usó todo el archivo; el modelo vuelve a imputar solo con entrenamiento.
- Una buena métrica no prueba causalidad: el modelo encuentra asociaciones en estos datos.
- Vigila la deriva con `python ml/src/monitoreo.py nuevos.csv` y vuelve a entrenar si una variable importante cambia fuerte.
- Revisa que ninguna variable de entrada se conozca solo después del resultado (fuga de información).
