# Proyecto de datos: clientes_credito_ejemplo

Generado con DD Insight el 14/12/2026. Parte de `datos/bronce/clientes_credito_ejemplo.csv` (1.215 filas y 15 columnas) y llega a un modelo estrella, un reporte en Excel, un kit para Power BI, un notebook de EDA y un informe HTML.

## Resultados principales

- La calidad inicial de los datos es **98/100**; tras la limpieza queda en **100/100**.
- Faltan datos sobre todo en **ingreso_mensual** (6,0 %), **puntaje_buro** (3,5 %).
- Había **15 filas duplicadas** (1,2 %).
- **ingreso_mensual** está muy sesgada (asimetría 1,58); la mediana (987,00) la describe mejor que el promedio (1 104,85).
- Lo que más se relaciona con **mora**: **puntaje_buro** (-0,43), **antiguedad_laboral_anios** (-0,17), **plazo_meses** (-0,15).
- El mejor modelo es **Regresión logística**, con AUC de **0,818** y recall de 80,8 % para «Sí» en 240 filas de prueba.
- Para ese modelo pesan más **puntaje_buro**, **monto_prestamo**, **ingreso_mensual**.

## Estructura

```
datos/bronce/           archivo original, sin tocar
datos/plata/            datos tipados y limpios
datos/oro/              modelo estrella en CSV (para Power BI)
datos/almacen.sqlite    el mismo modelo estrella en SQL
ingenieria/             canalización ETL, reglas, esquema, consultas y validaciones
excel/reporte.xlsx      reporte con fórmulas y gráficos
powerbi/                guía, consultas Power Query, medidas DAX y tema
python/eda.ipynb        análisis exploratorio explicado paso a paso
informe/informe.html    informe automático
ml/                    proyecto de machine learning: entrenamiento, predicción, API, pruebas y monitoreo
```

## 1. Ingeniería de datos

La canalización sigue la arquitectura medallón: **bronce** guarda el archivo tal como llegó, **plata** tiene los datos tipados y limpios, y **oro** organiza todo en un modelo estrella.

- Tabla de hechos `hechos` (1.200 filas), con llave `id_cliente`.
- Dimensión `dim_provincia` (7 valores).
- Dimensión `dim_estado_civil` (4 valores).
- Dimensión `dim_tipo_vivienda` (3 valores).
- Dimensión `dim_canal` (3 valores).
- Dimensión `dim_mora` (2 valores).
- Calendario `dim_fecha` (520 días) a partir de `fecha_solicitud`.
- 9 de 9 validaciones pasaron en la última corrida (ver `ingenieria/calidad.json`).

Para volver a correrla, desde esta carpeta:

```bash
pip install -r requirements.txt
python ingenieria/etl.py
```

Las reglas de tipos y limpieza están en `ingenieria/config.json`. Si reemplazas el archivo de bronce por una versión nueva con las mismas columnas, la canalización la procesa igual.

Limpieza aplicada:

- Filas duplicadas quitadas: 15
- ingreso_mensual: 24 valores acotados entre 334.1 y 3282.99
- monto_prestamo: 24 valores acotados entre 1000 y 17316
- ingreso_mensual: 71 vacíos rellenados con la mediana (987.0)
- puntaje_buro: 42 vacíos rellenados con la mediana (655.0)
- Columnas quitadas: pais

## 2. Excel

`excel/reporte.xlsx` trae los datos limpios en una tabla con filtros, el diccionario de datos, indicadores y segmentos calculados con fórmulas (cambian si editas la hoja Datos), correlaciones y el resumen del modelo.

## 3. Power BI

Abre `powerbi/GUIA_POWERBI.md` y sigue los pasos: cargas las tablas de `datos/oro`, revisas las relaciones, pegas las medidas de `medidas.dax` e importas el tema `tema_dd.json`. Toma unos diez minutos.

## 4. Python (EDA)

`python/eda.ipynb` explica cada paso en markdown: calidad, limpieza, análisis univariado y bivariado, correlaciones, tendencia, modelo base y conclusiones. Ya viene ejecutado; para correrlo de nuevo:

```bash
jupyter notebook python/eda.ipynb
```

## Objetivo del análisis

Se analizó `mora` como variable objetivo (clasificacion). El mejor modelo fue **Regresión logística**.

## 5. Machine learning

`ml/` es un proyecto de machine learning completo para predecir `mora`: búsqueda de hiperparámetros con validación cruzada, umbral elegido sin tocar la prueba, intervalos de confianza, explicación del modelo, análisis por segmento, scripts de entrenamiento y predicción, API con FastAPI, pruebas, Docker y monitoreo de deriva.

- Modelo elegido: **Regresión logística**.
- auc en prueba: 0,820
- f1 en prueba: 0,619
- recall en prueba: 0,767

Empieza por `ml/README_ML.md` y `ml/notebooks/modelado.ipynb`.

Calidad de datos: 98/100 al inicio y 100/100 después de la limpieza.
