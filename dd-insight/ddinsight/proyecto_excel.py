"""Reporte de Excel con fórmulas vivas, segmentos, tendencia, correlaciones y gráficos."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter, quote_sheetname
from openpyxl.worksheet.table import Table, TableStyleInfo

from .perfil import TIPOS

AZUL_NOCHE, AMARILLO, TURQUESA, ROJO = "0B1433", "F7E463", "4FC1C6", "E8452C"
F = "Arial"
MAX_FILAS = 100_000
T_TITULO = Font(name=F, size=18, bold=True, color=AZUL_NOCHE)
T_SUB = Font(name=F, size=11, color="555E80")
T_ENC = Font(name=F, size=11, bold=True, color="FFFFFF")
T_NORMAL = Font(name=F, size=11)
T_NEGRITA = Font(name=F, size=11, bold=True)
T_NOTA = Font(name=F, size=9, italic=True, color="6B7280")
RELLENO_ENC = PatternFill("solid", fgColor=AZUL_NOCHE)
RELLENO_KPI = PatternFill("solid", fgColor=AMARILLO)
RELLENO_SUAVE = PatternFill("solid", fgColor="EEF7F8")
BORDE = Border(bottom=Side(style="thin", color="D5DAE8"))


def crear(ruta: Path, df: pd.DataFrame, cfg: dict, res: dict) -> dict:
    """Escribe el libro y devuelve {(hoja, celda): valor esperado} para verificar cada fórmula."""
    df = df.head(MAX_FILAS).reset_index(drop=True)
    wb = Workbook()
    esperado: dict = {}
    obj, pos = cfg.get("objetivo"), cfg.get("positivo")
    est = cfg["modelo_estrella"]
    fcol = est.get("fecha") if est.get("fecha") in df else None
    n = len(df)
    ultima = n + 1

    # ── Datos ──
    ws = wb.active
    ws.title = "Datos"
    cols = list(df.columns)
    if fcol:
        cols.append("anio_mes")
    letra = {c: get_column_letter(i + 1) for i, c in enumerate(cols)}
    for j, c in enumerate(cols, start=1):
        ws.cell(1, j, c)
    for i, fila in enumerate(df.itertuples(index=False, name=None), start=2):
        for j, v in enumerate(fila, start=1):
            if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
                continue
            if isinstance(v, pd.Timestamp):
                v = v.to_pydatetime()
            celda = ws.cell(i, j, v.item() if hasattr(v, "item") else v)
            if isinstance(v, str):
                celda.data_type = "s"  # nunca interpretar texto de los datos como fórmula
    for c in df.columns:
        t = cfg["tipos"].get(c)
        fmt = "dd/mm/yyyy" if t == "fecha" else ("#,##0" if t == "num" and _entera(df[c]) else "#,##0.00" if t == "num" else None)
        if fmt:
            for (celda,) in ws[f"{letra[c]}2:{letra[c]}{ultima}"]:
                celda.number_format = fmt
    if fcol:
        lf, la = letra[fcol], letra["anio_mes"]
        for i in range(2, ultima + 1):
            ws[f"{la}{i}"] = f'=IF({lf}{i}="","",YEAR({lf}{i})*100+MONTH({lf}{i}))'
            ws[f"{la}{i}"].number_format = "0"
            v = df.at[i - 2, fcol]
            esperado[("Datos", f"{la}{i}")] = "" if pd.isna(v) else v.year * 100 + v.month
    tabla = Table(displayName="TablaDatos", ref=f"A1:{get_column_letter(len(cols))}{ultima}")
    tabla.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(tabla)
    ws.freeze_panes = "A2"
    for j, c in enumerate(cols, start=1):
        ws.column_dimensions[get_column_letter(j)].width = min(28, max(11, len(c) + 3))
    for fila in ws.iter_rows(min_row=1, max_row=ultima):
        for celda in fila:
            celda.font = T_NORMAL

    def rango(c: str) -> str:
        return f"Datos!${letra[c]}$2:${letra[c]}${ultima}"

    # ── Inicio ──
    ini = wb.create_sheet("Inicio", 0)
    ini["A1"], ini["A1"].font = f"Proyecto de datos: {cfg['nombre']}", T_TITULO
    ini["A2"], ini["A2"].font = f"Generado con DD Insight el {datetime.now():%d/%m/%Y}", T_SUB
    p0, p = res["perfil_inicial"], res["perfil"]
    info = [("Archivo original", cfg["fuente"]), ("Filas originales", p0.n), ("Filas tras la limpieza", p.n),
            ("Columnas finales", p.m), ("Calidad inicial (0 a 100)", p0.calidad), ("Calidad final (0 a 100)", p.calidad),
            ("Variable objetivo", obj or "Ninguna")]
    for i, (k, v) in enumerate(info, start=4):
        ini.cell(i, 1, k).font = T_NEGRITA
        ini.cell(i, 2, v).font = T_NORMAL
        ini.cell(i, 2).alignment = Alignment(horizontal="left")
    ini.cell(12, 1, "Hojas de este libro").font = Font(name=F, size=13, bold=True, color=AZUL_NOCHE)
    guia = [("Datos", "Datos limpios (capa plata) en una tabla con filtros. Puedes editarla: el resto de hojas se recalcula."),
            ("Diccionario", "Tipo, vacíos, valores distintos y rol de cada columna."),
            ("Resumen", "Indicadores principales calculados con fórmulas.")]
    segmentos = [d for d in est["dimensiones"] if d != obj and d in df and df[d].nunique() <= 25][:4]
    guia += [(_hoja(f"Por {d}"), f"Registros{', tasa de ' + obj if pos else ''} y promedios por {d}, con gráfico.") for d in segmentos]
    if fcol:
        guia.append(("Tendencia", f"Evolución mensual según {fcol}, con gráfico."))
    guia.append(("Correlaciones", "Correlación entre variables numéricas, con fórmula CORREL."))
    if res.get("modelo") is not None:
        guia.append(("Modelo", "Comparación de modelos e importancia de variables (calculado en Python con scikit-learn)."))
    for i, (h, d) in enumerate(guia, start=13):
        ini.cell(i, 1, h).font = Font(name=F, size=11, bold=True, color="1F5FBF", underline="single")
        ini.cell(i, 1).hyperlink = f"#{quote_sheetname(h)}!A1"
        ini.cell(i, 2, d).font = T_NORMAL
    if len(res["datos"]) > MAX_FILAS:
        ini.cell(i + 2, 1, f"Nota: la hoja Datos trae las primeras {MAX_FILAS:,} filas de {len(res['datos']):,}.").font = T_NOTA
    ini.column_dimensions["A"].width = 30
    ini.column_dimensions["B"].width = 95

    # ── Diccionario ──
    dic = wb.create_sheet("Diccionario")
    _encabezado(dic, 1, ["Columna", "Tipo", "Rol", "Vacíos (original)", "% vacíos", "Valores distintos", "Ejemplo", "Estado"])
    roles = {est.get("clave"): "Llave", fcol: "Fecha", obj: "Objetivo"}
    for i, c in enumerate(p0.columnas, start=2):
        rol = roles.get(c.nombre) or ("Dimensión" if c.nombre in est["dimensiones"] else "Medida" if c.tipo == "num" else "Atributo")
        ejemplo = c.top[0][0] if c.top else (_fmt(c.stats.get("mediana")) if c.tipo == "num" else str(c.stats.get("min", ""))[:10])
        estado = "Quitada en la limpieza" if c.nombre not in df.columns else "En los datos"
        valores = [c.nombre, TIPOS[c.tipo], rol, c.vacios, c.pct_vacios, c.distintos, ejemplo, estado]
        for j, v in enumerate(valores, start=1):
            celda = dic.cell(i, j, v)
            celda.font = T_NORMAL
            if isinstance(v, str):
                celda.data_type = "s"
        dic.cell(i, 5).number_format = "0.0%"
    dic.cell(len(p0.columnas) + 3, 1, "Fuente: perfil del archivo original (capa bronce) hecho por DD Insight.").font = T_NOTA
    for j, w in enumerate([28, 14, 12, 16, 10, 16, 22, 22], start=1):
        dic.column_dimensions[get_column_letter(j)].width = w
    dic.freeze_panes = "A2"

    # ── Resumen ──
    rs = wb.create_sheet("Resumen")
    rs["A1"], rs["A1"].font = "Indicadores principales", T_TITULO
    rs["A2"], rs["A2"].font = "Todas las cifras son fórmulas sobre la hoja Datos.", T_SUB
    _encabezado(rs, 4, ["Indicador", "Valor", "Cómo se calcula"])
    base = next((c for c in df.columns if df[c].notna().all()), df.columns[0])
    rs["A5"], rs["B5"], rs["C5"] = "Registros", f"=COUNTA({rango(base)})", f"Cuenta las filas con {base}"
    rs["B5"].number_format = "#,##0"
    esperado[("Resumen", "B5")] = int(df[base].notna().sum())
    fila = 6
    if pos:
        rs[f"A{fila}"] = f"Tasa de {obj} = {pos}"
        rs[f"B{fila}"] = f'=COUNTIF({rango(obj)},"{pos}")/B5'
        rs[f"B{fila}"].number_format = "0.0%"
        rs[f"C{fila}"] = f"Registros con {obj} = {pos} entre el total"
        esperado[("Resumen", f"B{fila}")] = float((df[obj].astype(str) == pos).sum() / df[base].notna().sum())
        fila += 1
        rs[f"A{fila}"], rs[f"B{fila}"] = f"Casos con {obj} = {pos}", f'=COUNTIF({rango(obj)},"{pos}")'
        rs[f"C{fila}"] = "Conteo directo"
        esperado[("Resumen", f"B{fila}")] = int((df[obj].astype(str) == pos).sum())
        fila += 1
    for r in range(5, fila):
        for col in "ABC":
            rs[f"{col}{r}"].font = T_NEGRITA if col == "B" else T_NORMAL
        rs[f"B{r}"].fill = RELLENO_KPI
    fila += 1
    rs.cell(fila, 1, "Estadísticas de las variables numéricas").font = Font(name=F, size=13, bold=True, color=AZUL_NOCHE)
    fila += 1
    _encabezado(rs, fila, ["Variable", "Promedio", "Mediana", "Mínimo", "Máximo", "Desv. estándar"])
    numericas = ([obj] if obj and cfg["tipos"].get(obj) == "num" else []) + [c for c in cfg["numericas_principales"] if c in df]
    for c in numericas[:10]:
        fila += 1
        s = df[c].dropna()
        rs.cell(fila, 1, c).font = T_NORMAL
        for j, (fn, val) in enumerate([("AVERAGE", s.mean()), ("MEDIAN", s.median()), ("MIN", s.min()),
                                       ("MAX", s.max()), ("STDEV", s.std())], start=2):
            celda = rs.cell(fila, j, f"={fn}({rango(c)})")
            celda.number_format = "#,##0.00"
            celda.font = T_NORMAL
            esperado[("Resumen", celda.coordinate)] = float(val)
    rs.column_dimensions["A"].width = 32
    rs.column_dimensions["B"].width = 16
    rs.column_dimensions["C"].width = 16
    for col in "DEF":
        rs.column_dimensions[col].width = 15
    rs.column_dimensions["C"].width = 40

    num_principal = next((c for c in cfg["numericas_principales"] if c in df), None)

    # ── Segmentos ──
    for d in segmentos:
        hs = wb.create_sheet(_hoja(f"Por {d}"))
        hs["A1"], hs["A1"].font = f"Indicadores por {d}", T_TITULO
        enc = ["Categoría", "Registros", "% del total"]
        if pos:
            enc.append(f"Tasa de {obj}")
        if num_principal:
            enc.append(f"Promedio {num_principal}")
        _encabezado(hs, 3, enc)
        cats = df[d].dropna().astype(str).value_counts().index
        for i, cat in enumerate(cats, start=4):
            hs.cell(i, 1, cat).data_type = "s"
            hs[f"B{i}"] = f"=COUNTIF({rango(d)},A{i})"
            hs[f"C{i}"] = f"=B{i}/SUM($B$4:$B${3 + len(cats)})"
            sub = df[df[d].astype(str) == cat]
            esperado[(hs.title, f"B{i}")] = len(sub)
            esperado[(hs.title, f"C{i}")] = len(sub) / df[d].notna().sum()
            col = "D"
            if pos:
                hs[f"D{i}"] = f'=IFERROR(COUNTIFS({rango(d)},A{i},{rango(obj)},"{pos}")/B{i},"")'
                esperado[(hs.title, f"D{i}")] = float((sub[obj].astype(str) == pos).mean())
                hs[f"D{i}"].number_format = "0.0%"
                col = "E"
            if num_principal:
                hs[f"{col}{i}"] = f'=IFERROR(AVERAGEIF({rango(d)},A{i},{rango(num_principal)}),"")'
                v = sub[num_principal].mean()
                esperado[(hs.title, f"{col}{i}")] = "" if pd.isna(v) else float(v)
                hs[f"{col}{i}"].number_format = "#,##0.00"
            hs[f"B{i}"].number_format = "#,##0"
            hs[f"C{i}"].number_format = "0.0%"
            for j in range(1, len(enc) + 1):
                hs.cell(i, j).font = T_NORMAL
                hs.cell(i, j).border = BORDE
        tot = 4 + len(cats)
        hs[f"A{tot}"], hs[f"B{tot}"] = "Total", f"=SUM(B4:B{tot - 1})"
        hs[f"A{tot}"].font = hs[f"B{tot}"].font = T_NEGRITA
        hs[f"B{tot}"].number_format = "#,##0"
        esperado[(hs.title, f"B{tot}")] = int(df[d].notna().sum())
        for j, w in enumerate([26, 12, 12, 16, 22], start=1):
            hs.column_dimensions[get_column_letter(j)].width = w
        valor_col = 4 if pos else 2
        _grafico_barras(hs, f"{enc[valor_col - 1]} por {d}", valor_col, 4, tot - 1, f"H3", pct=bool(pos))

    # ── Tendencia ──
    if fcol:
        tn = wb.create_sheet("Tendencia")
        tn["A1"], tn["A1"].font = f"Evolución mensual ({fcol})", T_TITULO
        enc = ["Año y mes", "Registros"] + ([f"Tasa de {obj}"] if pos else []) + ([f"Promedio {num_principal}"] if num_principal else [])
        _encabezado(tn, 3, enc)
        am = df[fcol].dropna().map(lambda x: x.year * 100 + x.month)
        meses = sorted(am.unique())
        ram = rango("anio_mes")
        for i, mval in enumerate(meses, start=4):
            tn.cell(i, 1, int(mval)).number_format = "0"
            sub = df.loc[am[am == mval].index]
            tn[f"B{i}"] = f"=COUNTIF({ram},A{i})"
            tn[f"B{i}"].number_format = "#,##0"
            esperado[("Tendencia", f"B{i}")] = len(sub)
            col = "C"
            if pos:
                tn[f"C{i}"] = f'=IFERROR(COUNTIFS({ram},A{i},{rango(obj)},"{pos}")/B{i},"")'
                tn[f"C{i}"].number_format = "0.0%"
                esperado[("Tendencia", f"C{i}")] = float((sub[obj].astype(str) == pos).mean())
                col = "D"
            if num_principal:
                tn[f"{col}{i}"] = f'=IFERROR(AVERAGEIF({ram},A{i},{rango(num_principal)}),"")'
                tn[f"{col}{i}"].number_format = "#,##0.00"
                v = sub[num_principal].mean()
                esperado[("Tendencia", f"{col}{i}")] = "" if pd.isna(v) else float(v)
            for j in range(1, len(enc) + 1):
                tn.cell(i, j).font = T_NORMAL
        for j, w in enumerate([14, 12, 16, 22], start=1):
            tn.column_dimensions[get_column_letter(j)].width = w
        _grafico_linea(tn, "Registros por mes", 2, 4, 3 + len(meses), "G3")
        if pos:
            _grafico_linea(tn, f"Tasa de {obj} por mes", 3, 4, 3 + len(meses), "G20", pct=True)

    # ── Correlaciones ──
    cr = wb.create_sheet("Correlaciones")
    cr["A1"], cr["A1"].font = "Correlaciones entre variables numéricas", T_TITULO
    cr["A2"], cr["A2"].font = "Fórmula CORREL de Excel: 1 es relación positiva perfecta, -1 negativa, 0 ninguna.", T_SUB
    nums = [c for c in df.columns if cfg["tipos"].get(c) == "num"][:10]
    for j, c in enumerate(nums, start=2):
        cr.cell(4, j, c)
    _encabezado(cr, 4, [""] + nums)
    for i, a in enumerate(nums, start=5):
        cr.cell(i, 1, a).font = T_NEGRITA
        for j, b in enumerate(nums, start=2):
            celda = cr.cell(i, j, f"=CORREL({rango(a)},{rango(b)})")
            celda.number_format = "0.00"
            celda.font = T_NORMAL
            par = df[[a, b]].dropna() if a != b else df[[a]].dropna()
            esperado[("Correlaciones", celda.coordinate)] = 1.0 if a == b else float(np.corrcoef(par[a], par[b])[0, 1])
    if nums:
        zona = f"B5:{get_column_letter(len(nums) + 1)}{len(nums) + 4}"
        cr.conditional_formatting.add(zona, ColorScaleRule(start_type="num", start_value=-1, start_color=ROJO,
                                                           mid_type="num", mid_value=0, mid_color="FFFFFF",
                                                           end_type="num", end_value=1, end_color=TURQUESA))
    cr.column_dimensions["A"].width = 26
    for j in range(2, len(nums) + 2):
        cr.column_dimensions[get_column_letter(j)].width = 14

    # ── Modelo ──
    m = res.get("modelo")
    if m is not None:
        md = wb.create_sheet("Modelo")
        md["A1"], md["A1"].font = f"Modelos para predecir {m.objetivo}", T_TITULO
        md["A2"], md["A2"].font = (f"Calculado en Python con scikit-learn: validación cruzada en {m.n_train} filas y prueba en "
                                   f"{m.n_test}. Mejor modelo: {m.mejor}."), T_SUB
        t = m.tabla.copy()
        _encabezado(md, 4, list(t.columns))
        for i, fila_t in enumerate(t.itertuples(index=False), start=5):
            for j, v in enumerate(fila_t, start=1):
                celda = md.cell(i, j, v if isinstance(v, str) else float(v))
                celda.font = T_NEGRITA if fila_t[0] == m.mejor else T_NORMAL
                if not isinstance(v, str):
                    celda.number_format = "0.000"
            if fila_t[0] == m.mejor:
                for j in range(1, len(t.columns) + 1):
                    md.cell(i, j).fill = RELLENO_KPI
        inicio = 6 + len(t)
        md.cell(inicio, 1, "Importancia de variables (por permutación)").font = Font(name=F, size=13, bold=True, color=AZUL_NOCHE)
        _encabezado(md, inicio + 1, ["Variable", "Importancia", "Desv."])
        imp = m.importancia.head(15)
        for i, r in enumerate(imp.itertuples(index=False), start=inicio + 2):
            md.cell(i, 1, r.variable).font = T_NORMAL
            md.cell(i, 2, float(r.importancia)).number_format = "0.0000"
            md.cell(i, 3, float(r.desv)).number_format = "0.0000"
        md.column_dimensions["A"].width = 34
        for j in range(2, len(t.columns) + 1):
            md.column_dimensions[get_column_letter(j)].width = 16
        _grafico_barras(md, "Importancia de variables", 2, inicio + 2, inicio + 1 + len(imp), f"F{inicio}", pct=False)

    for hoja in wb.worksheets:
        hoja.sheet_view.showGridLines = hoja.title == "Datos"
    from openpyxl.workbook.properties import CalcProperties
    wb.calculation = CalcProperties(fullCalcOnLoad=True)
    wb.save(ruta)
    return esperado


def _hoja(nombre: str) -> str:
    for ch in '[]:*?/\\':
        nombre = nombre.replace(ch, " ")
    return nombre[:31]


def _entera(s: pd.Series) -> bool:
    s = s.dropna()
    return len(s) > 0 and bool(np.all(np.mod(s, 1) == 0))


def _fmt(x) -> str:
    return "" if x is None else f"{x:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _encabezado(ws, fila: int, nombres: list[str]) -> None:
    for j, nombre in enumerate(nombres, start=1):
        celda = ws.cell(fila, j, nombre)
        celda.font, celda.fill = T_ENC, RELLENO_ENC
        celda.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def _estilo(ch) -> None:
    ch.roundedCorners = False
    ch.legend = None
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    if ch.title is not None:
        ch.title.overlay = False
    ch.height, ch.width = 8.5, 17


def _grafico_barras(ws, titulo, col, desde, hasta, ancla, pct=False) -> None:
    ch = BarChart()
    ch.type = "bar"
    ch.title = titulo
    ch.add_data(Reference(ws, min_col=col, min_row=desde, max_row=hasta), titles_from_data=False)
    ch.set_categories(Reference(ws, min_col=1, min_row=desde, max_row=hasta))
    ch.series[0].graphicalProperties.solidFill = TURQUESA
    ch.series[0].graphicalProperties.line.solidFill = TURQUESA
    ch.y_axis.numFmt = "0%" if pct else "#,##0.00"
    ch.y_axis.majorGridlines = None
    ch.y_axis.scaling.min = 0
    ch.x_axis.scaling.orientation = "maxMin"
    _estilo(ch)
    ws.add_chart(ch, ancla)


def _grafico_linea(ws, titulo, col, desde, hasta, ancla, pct=False) -> None:
    ch = LineChart()
    ch.title = titulo
    ch.add_data(Reference(ws, min_col=col, min_row=desde, max_row=hasta), titles_from_data=False)
    ch.set_categories(Reference(ws, min_col=1, min_row=desde, max_row=hasta))
    s = ch.series[0]
    s.graphicalProperties.line.solidFill = TURQUESA
    s.graphicalProperties.line.width = 28000
    s.smooth = False
    ch.y_axis.numFmt = "0%" if pct else "#,##0"
    _estilo(ch)
    ws.add_chart(ch, ancla)
