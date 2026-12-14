# Power BI: cómo armar el tablero de «clientes_credito_ejemplo»

Power BI no permite crear un archivo .pbix desde fuera de Power BI Desktop, así que este kit trae todo listo para armarlo en unos diez minutos: los datos ya están en un modelo estrella, las consultas y las medidas solo se pegan, y el tema le da los colores DD.

## Qué hay en esta carpeta

| Archivo | Para qué sirve |
|---|---|
| `consultas_power_query.pq` | Una consulta de Power Query por tabla, con los tipos de dato correctos. |
| `medidas.dax` | Las medidas DAX con su formato. |
| `tema_dd.json` | Tema de colores DD Insight. |
| `../datos/oro/*.csv` | Las tablas del modelo estrella. |

## Paso 1: cargar las tablas

**Opción A (recomendada, con tipos exactos).**

1. Abre Power BI Desktop y ve a **Inicio > Transformar datos**.
2. En Power Query: **Administrar parámetros > Nuevo parámetro**. Nombre `RutaDatos`, tipo **Texto**, valor actual: la ruta completa de la carpeta `datos\oro` de este proyecto (por ejemplo `C:\Proyectos\mi_proyecto\datos\oro`).
3. Por cada bloque de `consultas_power_query.pq`: **Nuevo origen > Consulta en blanco > Editor avanzado**, pega el bloque y cambia el nombre de la consulta al de su primera línea (`dim_canal`, `dim_estado_civil`, `dim_fecha`, `dim_mora`, `dim_provincia`, `dim_tipo_vivienda`, `hechos`).
4. **Cerrar y aplicar**.

**Opción B (más rápida).** **Obtener datos > Texto/CSV** y abre cada archivo de `datos/oro`. Antes, en **Archivo > Opciones > Configuración regional** del archivo actual, elige **Inglés (Estados Unidos)**: los CSV usan punto decimal y con la configuración en español Power BI leería 1234.5 como 12345.

## Paso 2: revisar las relaciones

En la vista **Modelo**, Power BI suele detectar las relaciones solo. Comprueba que estén estas, todas de una sola dirección:

| Desde | Hacia | Cardinalidad | Dirección del filtro |
|---|---|---|---|
| hechos[id_provincia] | dim_provincia[id_provincia] | Muchos a uno | Única |
| hechos[id_estado_civil] | dim_estado_civil[id_estado_civil] | Muchos a uno | Única |
| hechos[id_tipo_vivienda] | dim_tipo_vivienda[id_tipo_vivienda] | Muchos a uno | Única |
| hechos[id_canal] | dim_canal[id_canal] | Muchos a uno | Única |
| hechos[id_mora] | dim_mora[id_mora] | Muchos a uno | Única |
| hechos[fecha_solicitud] | dim_fecha[fecha] | Muchos a uno | Única |

Marca el calendario: selecciona `dim_fecha` > **Herramientas de tabla > Marcar como tabla de fechas** y elige la columna `fecha`. En `dim_fecha[nombre_mes]` usa **Ordenar por columna > mes** para que los meses salgan en orden.

Oculta en la vista de informe las columnas `id_...` de `hechos`; se filtra siempre desde las dimensiones.

## Paso 3: crear las medidas

Selecciona la tabla `hechos` > **Nueva medida**, pega cada línea de `medidas.dax` y aplica el formato indicado:

| Medida | Formato | Para qué sirve |
|---|---|---|
| Total registros | `#,0` | Cuántas filas hay con los filtros actuales. |
| Casos mora | `#,0` | Registros con mora = Sí. |
| Tasa mora | `0.0%` | Porcentaje de registros con mora = Sí. |
| Tasa mora general | `0.0%` | La tasa sin el filtro del gráfico; sirve de línea de referencia. |
| Diferencia vs general | `+0.0%;-0.0%;0.0%` | Cuánto se aleja cada segmento del promedio. |
| Promedio puntaje_buro | `#,0.00` | Promedio de puntaje_buro. |
| Promedio monto_prestamo | `#,0.00` | Promedio de monto_prestamo. |
| Promedio ingreso_mensual | `#,0.00` | Promedio de ingreso_mensual. |
| Promedio plazo_meses | `#,0.00` | Promedio de plazo_meses. |
| Registros mes anterior | `#,0` | Los registros del mes previo al que estás viendo. |
| Variación mensual | `+0.0%;-0.0%;0.0%` | Cambio frente al mes anterior. |
| Registros acumulados del año | `#,0` | Acumulado desde el 1 de enero. |

## Paso 4: aplicar el tema

**Vista > Temas > Buscar temas** y elige `tema_dd.json`.

## Paso 5: páginas sugeridas

### Página 1: Resumen

- Tarjetas con **Total registros**, **Tasa mora**, **Casos mora**, **Promedio puntaje_buro**, **Promedio monto_prestamo**.
- Gráfico de barras: eje **dim_provincia[provincia]**, valor **Tasa mora**, ordenado de mayor a menor.
- Gráfico de líneas: eje **dim_fecha[anio_mes]**, valores **Total registros** y **Tasa mora** en el eje secundario.
- Segmentadores: dim_provincia[provincia], dim_estado_civil[estado_civil], dim_tipo_vivienda[tipo_vivienda] y dim_fecha[anio].

### Página 2: Segmentos

- Barras por **dim_estado_civil[estado_civil]** con **Tasa mora** y la línea de referencia **Tasa mora general**.
- Barras por **dim_tipo_vivienda[tipo_vivienda]** con **Tasa mora** y la línea de referencia **Tasa mora general**.
- Barras por **dim_canal[canal]** con **Tasa mora** y la línea de referencia **Tasa mora general**.
- Matriz: filas dim_provincia[provincia], columnas dim_estado_civil[estado_civil], valor **Tasa mora**, con formato condicional de escala de color.

### Página 3: Detalle

- Gráfico de dispersión: **puntaje_buro** contra **monto_prestamo**, leyenda dim_mora[mora].
- Tabla con la llave, la fecha y las variables numéricas, para revisar casos uno por uno.

Según el modelo de DD Insight, las variables que más pesan para «mora» son puntaje_buro, monto_prestamo, ingreso_mensual, plazo_meses. Vale la pena darles un gráfico propio.

## Paso 6: actualizar con datos nuevos

Reemplaza el archivo en `datos/bronce`, corre `python ingenieria/etl.py` y pulsa **Actualizar** en Power BI.
