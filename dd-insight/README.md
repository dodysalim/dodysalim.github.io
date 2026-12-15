# DD Insight · ciencia de datos automática

Subes un archivo de datos y obtienes un proyecto de ciencia de datos completo: perfil de columnas, limpieza explicada, análisis exploratorio, correlaciones, relación con la variable objetivo, modelos de clasificación o regresión comparados en datos de prueba y un informe HTML listo para entregar.

Con un solo comando también arma un **proyecto completo de portafolio**: ingeniería de datos por capas con base SQL, reporte en Excel, kit para Power BI y notebook de EDA explicado (ver [Proyecto completo](#proyecto-completo-etl-excel-power-bi-y-eda)).

Viene en dos versiones:

| | Versión web (`web/index.html`) | Paquete de Python (`ddinsight`) |
|---|---|---|
| Para qué | Explorar rápido un archivo sin instalar nada | Proyectos, notebooks y procesos repetibles |
| Dónde corre | En tu navegador; los datos no salen de tu equipo | En tu computadora o servidor |
| Modelos | Referencia, regresión logística o Ridge, bosque aleatorio | Referencia, logística o Ridge, bosque aleatorio, gradient boosting, con validación cruzada |
| Salida | Informe HTML, CSV limpio y script de Python | Informe HTML, CSV limpio, `resumen.json` y `modelo.joblib` |

## Qué hace, paso a paso

1. **Lectura**: CSV, TSV, Excel, JSON o Parquet. Detecta el separador, la codificación (UTF-8 o Windows-1252), los formatos de número (`1.234,56`, `1,234.56`, `$`, `%`) y las fechas (`2025-03-01`, `01/03/2025`).
2. **Perfil**: tipo de cada columna (numérica, categórica, fecha, identificador, texto libre o constante), vacíos, valores distintos, estadísticos, asimetría y atípicos por rango intercuartílico. Calcula una **nota de calidad de 0 a 100** (completitud 45 %, unicidad 25 %, validez 20 %, consistencia 10 %).
3. **Limpieza** con su razón: quitar duplicados, columnas constantes o con más del 60 % vacío, filas sin objetivo; acotar valores extremos a los percentiles 1 y 99; rellenar vacíos con la mediana o la moda. Todo queda registrado.
4. **Exploración**: distribución de cada variable, matriz de correlación y pares más relacionados.
5. **Objetivo**: lo detecta por el nombre (`mora`, `churn`, `precio`, `target`…) o lo eliges tú. Mide la fuerza de relación con la medida adecuada a cada par de tipos (Pearson, punto-biserial, η o V de Cramér).
6. **Modelo**: división 80/20 estratificada, preprocesamiento ajustado solo con entrenamiento, comparación contra un modelo de referencia, métricas (AUC, recall, F1, exactitud balanceada, R², MAE, RMSE), curva ROC o real frente a predicción, matriz de confusión e importancia de variables por permutación.
7. **Informe**: hallazgos en lenguaje claro y todos los gráficos en un solo archivo HTML.

## Versión web

Úsala en línea en [dodysalim.github.io/dd-insight](https://dodysalim.github.io/dd-insight/) o abre `web/index.html` en el navegador, pulsa **Elegir archivo** o **Probar con datos de ejemplo**. Puedes quitar pasos de limpieza, cambiar la variable objetivo y descargar el informe, el CSV limpio y el código en Python.

## Versión en Python

```bash
pip install "git+https://github.com/dodysalim/dodysalim.github.io.git#subdirectory=dd-insight"
# o, desde una copia local:
pip install -e .
```

Desde la terminal:

```bash
ddinsight ejemplo                                   # crea clientes_credito_ejemplo.csv (datos inventados)
ddinsight analizar clientes_credito_ejemplo.csv     # adivina el objetivo
ddinsight analizar ventas.xlsx --objetivo precio --salida resultados_ventas
ddinsight analizar datos.csv --objetivo ninguno     # solo perfil y exploración
```

Opciones de `analizar`: `--objetivo`, `--salida`, `--sin-limpieza`, `--sin-modelo`, `--semilla`, `--muestra` (máximo de filas para entrenar; 0 = todas).

Desde Python o un notebook:

```python
import ddinsight as dd

res = dd.analizar("clientes.csv", objetivo="mora", salida="resultados")
res["perfil"].tabla()          # perfil de columnas como DataFrame
res["registro"]                # pasos de limpieza aplicados
res["modelo"].tabla            # métricas de cada modelo
res["modelo"].importancia      # importancia de variables
modelo = res["modelo"].pipeline  # Pipeline de scikit-learn listo para .predict()
```

Archivos que deja en la carpeta de salida:

- `informe.html`: el informe completo.
- `datos_limpios.csv`: los datos después de la limpieza.
- `resumen.json`: perfil, limpieza y métricas en formato máquina.
- `modelo.joblib`: el mejor modelo con su preprocesamiento (`joblib.load(...)`).

## Proyecto completo: ETL, Excel, Power BI y EDA

```bash
pip install -e ".[notebook]"          # agrega lo necesario para ejecutar el notebook
ddinsight proyecto clientes_credito_ejemplo.csv --objetivo mora --salida proyecto_credito
```

En unos 20 segundos crea esta carpeta:

```
proyecto_credito/
├── README.md                     resultados y cómo usar cada parte
├── datos/
│   ├── bronce/                   archivo original, sin tocar
│   ├── plata/datos_limpios.csv   datos tipados y limpios
│   ├── oro/                      modelo estrella: hechos.csv + dim_*.csv + dim_fecha.csv
│   └── almacen.sqlite            el mismo modelo estrella con llaves y una vista analítica
├── ingenieria/
│   ├── etl.py                    canalización autocontenida (solo pandas): extraer, tipar, limpiar, modelar, cargar, validar
│   ├── config.json               tipos y reglas de limpieza, editables
│   ├── esquema.sql               tablas, llaves primarias y foráneas, vista
│   ├── consultas.sql             consultas SQL de ejemplo
│   └── calidad.json              validaciones de la última corrida
├── excel/reporte.xlsx            datos en tabla, diccionario, indicadores, segmentos, tendencia y correlaciones con fórmulas y gráficos
├── powerbi/
│   ├── GUIA_POWERBI.md           guía paso a paso para armar el tablero en unos diez minutos
│   ├── consultas_power_query.pq  una consulta M por tabla, con tipos y configuración regional
│   ├── medidas.dax               medidas DAX con formato (tasas, promedios, variación mensual, acumulado del año)
│   └── tema_dd.json              tema de colores DD
├── python/eda.ipynb              EDA con markdown en cada paso, ya ejecutado
├── ml/                           proyecto de machine learning listo para producción (ver abajo)
└── informe/informe.html          informe automático
```

- **Ingeniería de datos**: arquitectura medallón (bronce, plata, oro). `python ingenieria/etl.py` reproduce todo desde el archivo original y corre validaciones (llave única, integridad referencial, sin duplicados, rangos, calendario); si una falla, termina con error. Si reemplazas el archivo de bronce por uno nuevo con las mismas columnas, lo procesa igual.
- **Excel**: las cifras son fórmulas (`COUNTIF`, `AVERAGEIF`, `COUNTIFS`, `CORREL`) sobre la hoja Datos, así que se recalculan si editas los datos.
- **Power BI**: no se puede crear un `.pbix` fuera de Power BI Desktop, por eso el kit deja todo listo para pegar: consultas, relaciones, medidas, tema y páginas sugeridas según tus datos.
- **Notebook**: calidad, limpieza explicada, análisis univariado y bivariado, correlaciones, tendencia, modelo base con importancia por permutación y conclusiones.

Desde Python: `dd.crear_proyecto("clientes.csv", "proyecto_credito", objetivo="mora")`.

`ejemplos/proyecto_ejemplo/` es el resultado de este comando con los datos de ejemplo.

## Machine learning completo

Si indicas `--objetivo`, el proyecto trae una carpeta `ml/` con todo el ciclo de un modelo:

```bash
pip install "ddinsight[notebook,api] @ git+https://github.com/dodysalim/dodysalim.github.io.git#subdirectory=dd-insight"
ddinsight proyecto clientes.csv --objetivo mora --salida proyecto_credito
```

```
ml/
├── README_ML.md                  resultados explicados y cómo usar cada parte
├── config_ml.json                objetivo, variables, partición, búsqueda y umbral (editable)
├── src/entrenar.py               búsqueda de hiperparámetros con validación cruzada y comparación de modelos
├── src/predecir.py               predicción para datos nuevos, con validación de columnas
├── src/monitoreo.py              deriva de datos (PSI) y métricas actuales
├── src/api.py                    API con FastAPI: /salud, /modelo y /predecir
├── tests/test_modelo.py          pruebas automáticas del modelo y la API
├── notebooks/modelado.ipynb      notebook del modelado con markdown, ya ejecutado
├── modelos/                      modelo.joblib, metadatos, referencia y TARJETA_MODELO.md
├── reportes/                     comparación, métricas con intervalos, importancia, segmentos, umbral y predicciones
├── figuras/                      nueve gráficos: ROC, PR, calibración, matriz, importancia, dependencia parcial, curva de aprendizaje y más
├── experimentos/registro.csv     una fila por entrenamiento, para comparar corridas
├── Dockerfile                    para desplegar la API
└── requirements_ml.txt
```

- **Modelado**: detecta si es clasificación binaria, multiclase o regresión. Compara un modelo lineal, bosque aleatorio y gradient boosting con búsqueda aleatoria de hiperparámetros y validación cruzada contra una línea base, y elige por validación cruzada, no por la prueba.
- **Umbral**: en clasificación binaria lo elige con predicciones fuera de muestra (por F1 o por recall mínimo).
- **Evaluación honesta**: métricas de prueba con intervalos de confianza del 95 % por remuestreo, calibración y errores por segmento.
- **Explicación**: importancia por permutación, dependencia parcial y curva de aprendizaje.
- **Producción**: `python ml/src/predecir.py nuevos.csv`, `python ml/src/monitoreo.py nuevos.csv`, `uvicorn api:app --app-dir ml/src` y `pytest ml/tests`. Para reentrenar: `python ml/src/entrenar.py` (opciones `--particion temporal` y `--rapido`).

Usa `--sin-ml` para omitirlo o `--ml-rapido` para una búsqueda más corta.

## Equipo de IA: ChatGPT y Gemini

ChatGPT y Gemini trabajan como un equipo sobre tu proyecto:

1. **Análisis independiente**: cada IA analiza el proyecto por su cuenta.
2. **Revisión cruzada**: cada una revisa el análisis de la otra y señala cifras sin respaldo, omisiones y desacuerdos.
3. **Informe final**: una de ellas une lo que está respaldado, corrige lo señalado y dice dónde no coincidieron. Incluye recomendaciones de negocio, próximos pasos y una sección para tu portafolio (descripción, publicación para LinkedIn y preguntas de entrevista).
4. **Verificación automática**: DD Insight compara cada cifra del informe con tus resultados y lista las que no aparecen.

```bash
ddinsight ia --ayuda-claves                          # cómo conseguir las claves
ddinsight ia proyecto_credito                        # informe en proyecto_credito/ia/
ddinsight preguntar proyecto_credito "¿Qué provincia tiene la tasa de mora más alta?"
ddinsight proyecto clientes.csv --objetivo mora --ia # todo de una vez
```

- **Claves**: `OPENAI_API_KEY` para ChatGPT y `GEMINI_API_KEY` para Gemini, como variables de entorno o en un archivo `.env` (los proyectos ya lo excluyen en `.gitignore`). Con una sola clave también funciona: esa IA se revisa a sí misma.
- **Modelos**: por defecto usa el modelo de texto más nuevo que tu clave de OpenAI puede usar y el Gemini Flash estable más nuevo. Puedes elegir otro con `--modelo-chatgpt` o `--modelo-gemini`, y verlos todos con `ddinsight ia --modelos`.
- **Privacidad**: las IAs reciben `ia/expediente.json`, un resumen con estadísticas, métricas y nombres de columnas, nunca filas. En `preguntar`, la IA pide consultas SQL que DD Insight corre en modo solo lectura (solo `SELECT`, una a la vez) y le envía esos resultados.
- **Costo**: Gemini suele tener un plan gratuito con límites. La API de OpenAI se paga por uso, aparte de la suscripción de ChatGPT. `ia/registro_ia.json` guarda los tokens usados.
- **En la web**: la sección «IA» hace lo mismo desde el navegador. Tus claves van directo a OpenAI y Google y solo se guardan si marcas «Recordar».

## Ejemplo incluido

`ejemplos/clientes_credito_ejemplo.csv` es una cartera de crédito **inventada** de 1.215 filas con vacíos, duplicados y atípicos puestos a propósito. Con `mora` como objetivo, la regresión logística llega a un AUC de 0,82 en prueba y el puntaje de buró es la variable que más pesa.

## Pruebas

```bash
pip install -e ".[dev]"
pytest -q
```

## Límites honestos

- Es un punto de partida, no un reemplazo del criterio: revisa los supuestos, la definición del objetivo y posibles fugas de información antes de decidir con los resultados.
- Las fechas, identificadores y textos libres no entran al modelo.
- El reporte de Excel incluye hasta 100.000 filas en la hoja Datos.
- La versión web entrena con hasta 6.000 filas y analiza hasta 200.000; para archivos más grandes usa la versión en Python.

Licencia MIT.
