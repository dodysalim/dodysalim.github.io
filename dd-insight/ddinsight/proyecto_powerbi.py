"""Kit de Power BI: consultas Power Query (M), medidas DAX, tema DD y guía paso a paso."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

TEMA = {
    "name": "DD Insight",
    "dataColors": ["#4FC1C6", "#F7E463", "#3B4FD8", "#E8452C", "#16245A", "#8D97C7", "#2E8C91", "#C9B43A"],
    "background": "#FFFFFF", "foreground": "#0B1433", "tableAccent": "#4FC1C6",
    "good": "#4FC1C6", "neutral": "#F7E463", "bad": "#E8452C",
    "maximum": "#4FC1C6", "center": "#FFFFFF", "minimum": "#E8452C",
    "textClasses": {
        "callout": {"fontSize": 28, "fontFace": "Segoe UI Bold", "color": "#0B1433"},
        "title": {"fontSize": 13, "fontFace": "Segoe UI Semibold", "color": "#0B1433"},
        "header": {"fontSize": 11, "fontFace": "Segoe UI Semibold", "color": "#16245A"},
        "label": {"fontSize": 10, "fontFace": "Segoe UI", "color": "#3D4566"},
    },
}


def _tipo_m(s: pd.Series, nombre: str, fcol: str | None) -> str:
    if nombre == fcol or nombre == "fecha":
        return "type date"
    if pd.api.types.is_integer_dtype(s):
        return "Int64.Type"
    if pd.api.types.is_float_dtype(s):
        return "type number"
    return "type text"


def consulta_m(tabla: str, df: pd.DataFrame, fcol: str | None) -> str:
    tipos = ", ".join(f'{{"{c}", {_tipo_m(df[c], c, fcol)}}}' for c in df.columns)
    return (f"// Consulta: {tabla}\n"
            "let\n"
            f'    Origen = Csv.Document(File.Contents(RutaDatos & "\\{tabla}.csv"), '
            '[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),\n'
            "    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),\n"
            f'    Tipos = Table.TransformColumnTypes(Encabezados, {{{tipos}}}, "en-US")\n'
            "in\n    Tipos\n")


def _col(tabla: str, col: str) -> str:
    return f"{tabla}[{col}]"


def medidas(cfg: dict, oro: dict[str, pd.DataFrame]) -> list[tuple[str, str, str, str]]:
    """(nombre, expresión DAX, formato, para qué sirve)."""
    obj, pos, est = cfg.get("objetivo"), cfg.get("positivo"), cfg["modelo_estrella"]
    h = oro["hechos"]
    out = [("Total registros", "COUNTROWS ( hechos )", "#,0", "Cuántas filas hay con los filtros actuales.")]
    if pos and f"{obj}_flag" in h:
        out += [
            (f"Casos {obj}", f"SUM ( {_col('hechos', obj + '_flag')} )", "#,0", f"Registros con {obj} = {pos}."),
            (f"Tasa {obj}", f"DIVIDE ( [Casos {obj}], [Total registros] )", "0.0%", f"Porcentaje de registros con {obj} = {pos}."),
            (f"Tasa {obj} general", f"CALCULATE ( [Tasa {obj}], ALLSELECTED ( hechos ) )", "0.0%",
             "La tasa sin el filtro del gráfico; sirve de línea de referencia."),
            (f"Diferencia vs general", f"[Tasa {obj}] - [Tasa {obj} general]", "+0.0%;-0.0%;0.0%",
             "Cuánto se aleja cada segmento del promedio."),
        ]
    if obj and cfg["tipos"].get(obj) == "num" and obj in h:
        out += [(f"Promedio {obj}", f"AVERAGE ( {_col('hechos', obj)} )", "#,0.00", f"Promedio del objetivo {obj}."),
                (f"Total {obj}", f"SUM ( {_col('hechos', obj)} )", "#,0.00", f"Suma del objetivo {obj}.")]
    for c in cfg.get("numericas_principales", [])[:4]:
        if c in h:
            out.append((f"Promedio {c}", f"AVERAGE ( {_col('hechos', c)} )", "#,0.00", f"Promedio de {c}."))
    if est.get("fecha"):
        out += [
            ("Registros mes anterior", "CALCULATE ( [Total registros], DATEADD ( dim_fecha[fecha], -1, MONTH ) )", "#,0",
             "Los registros del mes previo al que estás viendo."),
            ("Variación mensual", "DIVIDE ( [Total registros] - [Registros mes anterior], [Registros mes anterior] )",
             "+0.0%;-0.0%;0.0%", "Cambio frente al mes anterior."),
            ("Registros acumulados del año", "TOTALYTD ( [Total registros], dim_fecha[fecha] )", "#,0",
             "Acumulado desde el 1 de enero."),
        ]
    return out


def crear(carpeta: Path, cfg: dict, oro: dict[str, pd.DataFrame], res: dict) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    est, obj, pos = cfg["modelo_estrella"], cfg.get("objetivo"), cfg.get("positivo")
    fcol = est.get("fecha")
    orden = [t for t in oro if t.startswith("dim_")] + ["hechos"]
    (carpeta / "tema_dd.json").write_text(json.dumps(TEMA, ensure_ascii=False, indent=2), encoding="utf-8")
    m_txt = ["// Consultas de Power Query para el modelo estrella de DD Insight.",
             "// Antes crea el parámetro RutaDatos (texto) con la carpeta datos\\oro de este proyecto.",
             "// Cada bloque es una consulta: Nuevo origen > Consulta en blanco > Editor avanzado > pega el bloque",
             "// y cambia el nombre de la consulta al que indica su primera línea.", ""]
    m_txt += [consulta_m(t, oro[t], fcol) for t in orden]
    (carpeta / "consultas_power_query.pq").write_text("\n".join(m_txt), encoding="utf-8")
    meds = medidas(cfg, oro)
    dax = ["// Medidas DAX para el modelo de DD Insight.",
           "// En Power BI: selecciona la tabla hechos > Nueva medida > pega una línea > aplica el formato indicado.", ""]
    for nombre, expr, fmt, para in meds:
        dax += [f"// {para}  Formato: {fmt}", f"{nombre} = {expr}", ""]
    (carpeta / "medidas.dax").write_text("\n".join(dax), encoding="utf-8")

    relaciones = [f"| hechos[id_{d}] | dim_{d}[id_{d}] | Muchos a uno | Única |" for d in est["dimensiones"]]
    if fcol:
        relaciones.append(f"| hechos[{fcol}] | dim_fecha[fecha] | Muchos a uno | Única |")
    segm = [d for d in est["dimensiones"] if d != obj]
    princ = segm[0] if segm else None
    tasa = f"Tasa {obj}" if pos else None
    nums = [c for c in cfg.get("numericas_principales", []) if c in oro["hechos"]][:3]
    tarjetas = ["Total registros"] + ([f"Tasa {obj}", f"Casos {obj}"] if pos else []) + [f"Promedio {c}" for c in nums[:2]]
    obj_dim = obj in est["dimensiones"]
    filtros = segm[:3] + ([obj] if obj_dim and not pos else [])
    p1 = ["- Tarjetas con " + ", ".join(f"**{t}**" for t in tarjetas) + "."]
    if princ:
        p1.append(f"- Gráfico de barras: eje **dim_{princ}[{princ}]**, valor **{tasa or 'Total registros'}**, ordenado de mayor a menor.")
    elif obj_dim:
        p1.append(f"- Gráfico de anillo o barras: **dim_{obj}[{obj}]** con **Total registros**, para ver cómo se reparte el objetivo.")
    if fcol:
        p1.append("- Gráfico de líneas: eje **dim_fecha[anio_mes]**, valores **Total registros**"
                  + (f" y **{tasa}** en el eje secundario." if tasa else "."))
    if filtros:
        p1.append("- Segmentadores: " + ", ".join(f"dim_{d}[{d}]" for d in filtros) + (" y dim_fecha[anio]." if fcol else "."))
    paginas = [("Resumen", p1)]
    p2 = [f"- Barras por **dim_{d}[{d}]** con **{tasa or 'Total registros'}**"
          + (f" y la línea de referencia **Tasa {obj} general**." if pos else ".") for d in segm[1:4]]
    if pos and len(segm) > 1:
        p2.append(f"- Matriz: filas dim_{segm[0]}[{segm[0]}], columnas dim_{segm[1]}[{segm[1]}], valor **{tasa}**, "
                  "con formato condicional de escala de color.")
    if obj_dim and not pos and nums:
        p2.append(f"- Barras agrupadas: eje **dim_{obj}[{obj}]**, valores " + ", ".join(f"**Promedio {c}**" for c in nums[:3]) + ".")
    if p2:
        paginas.append(("Segmentos", p2))
    p3 = []
    if len(nums) > 1:
        p3.append(f"- Gráfico de dispersión: **{nums[0]}** contra **{nums[1]}**" + (f", leyenda dim_{obj}[{obj}]." if obj_dim else "."))
    p3.append("- Tabla con " + ("la llave, " if est.get("clave") else "") + ("la fecha y " if fcol else "")
              + "las variables numéricas, para revisar casos uno por uno.")
    paginas.append(("Detalle", p3))
    paginas = [linea for i, (titulo, items) in enumerate(paginas, start=1) for linea in [f"### Página {i}: {titulo}", "", *items, ""]]

    m = res.get("modelo")
    imp = ", ".join(m.importancia.variable.head(4)) if m is not None else ""
    guia = [
        f"# Power BI: cómo armar el tablero de «{cfg['nombre']}»", "",
        "Power BI no permite crear un archivo .pbix desde fuera de Power BI Desktop, así que este kit trae todo listo "
        "para armarlo en unos diez minutos: los datos ya están en un modelo estrella, las consultas y las medidas solo se pegan, "
        "y el tema le da los colores DD.", "",
        "## Qué hay en esta carpeta", "",
        "| Archivo | Para qué sirve |", "|---|---|",
        "| `consultas_power_query.pq` | Una consulta de Power Query por tabla, con los tipos de dato correctos. |",
        "| `medidas.dax` | Las medidas DAX con su formato. |",
        "| `tema_dd.json` | Tema de colores DD Insight. |",
        "| `../datos/oro/*.csv` | Las tablas del modelo estrella. |", "",
        "## Paso 1: cargar las tablas", "",
        "**Opción A (recomendada, con tipos exactos).**", "",
        "1. Abre Power BI Desktop y ve a **Inicio > Transformar datos**.",
        "2. En Power Query: **Administrar parámetros > Nuevo parámetro**. Nombre `RutaDatos`, tipo **Texto**, "
        "valor actual: la ruta completa de la carpeta `datos\\oro` de este proyecto (por ejemplo `C:\\Proyectos\\mi_proyecto\\datos\\oro`).",
        "3. Por cada bloque de `consultas_power_query.pq`: **Nuevo origen > Consulta en blanco > Editor avanzado**, "
        "pega el bloque y cambia el nombre de la consulta al de su primera línea (" + ", ".join(f"`{t}`" for t in orden) + ").",
        "4. **Cerrar y aplicar**.", "",
        "**Opción B (más rápida).** **Obtener datos > Texto/CSV** y abre cada archivo de `datos/oro`. "
        "Antes, en **Archivo > Opciones > Configuración regional** del archivo actual, elige **Inglés (Estados Unidos)**: "
        "los CSV usan punto decimal y con la configuración en español Power BI leería 1234.5 como 12345.", "",
        "## Paso 2: revisar las relaciones", "",
        "En la vista **Modelo**, Power BI suele detectar las relaciones solo. Comprueba que estén estas, todas de una sola dirección:", "",
        "| Desde | Hacia | Cardinalidad | Dirección del filtro |", "|---|---|---|---|", *relaciones, "",
    ]
    if fcol:
        guia += ["Marca el calendario: selecciona `dim_fecha` > **Herramientas de tabla > Marcar como tabla de fechas** y elige la columna `fecha`. "
                 "En `dim_fecha[nombre_mes]` usa **Ordenar por columna > mes** para que los meses salgan en orden.", ""]
    guia += [
        "Oculta en la vista de informe las columnas `id_...` de `hechos`; se filtra siempre desde las dimensiones.", "",
        "## Paso 3: crear las medidas", "",
        "Selecciona la tabla `hechos` > **Nueva medida**, pega cada línea de `medidas.dax` y aplica el formato indicado:", "",
        "| Medida | Formato | Para qué sirve |", "|---|---|---|",
        *[f"| {n} | `{f}` | {p} |" for n, _, f, p in meds], "",
        "## Paso 4: aplicar el tema", "",
        "**Vista > Temas > Buscar temas** y elige `tema_dd.json`.", "",
        "## Paso 5: páginas sugeridas", "", *paginas,
    ]
    if imp:
        guia += [f"Según el modelo de DD Insight, las variables que más pesan para «{obj}» son {imp}. "
                 "Vale la pena darles un gráfico propio.", ""]
    guia += ["## Paso 6: actualizar con datos nuevos", "",
             "Reemplaza el archivo en `datos/bronce`, corre `python ingenieria/etl.py` y pulsa **Actualizar** en Power BI.", ""]
    (carpeta / "GUIA_POWERBI.md").write_text("\n".join(guia), encoding="utf-8")
