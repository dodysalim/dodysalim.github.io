"""Arma el informe HTML autocontenido con la identidad DD."""
from __future__ import annotations

import html
from datetime import datetime

import pandas as pd

from . import graficos as g
from .perfil import TIPOS

e = html.escape

CSS = """
:root{color-scheme:dark;--bg:#0b1433;--bg2:#0e1a44;--pn:#121f4d;--pn2:#16245a;--ln:#26347a;--ink:#f3f5ff;--soft:#b9c1e6;--mute:#8d97c7;--teal:#4fc1c6;--yel:#f7e463;--red:#e8452c}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Red Hat Text",system-ui,sans-serif}
h1,h2,h3{font-family:"Red Hat Display",system-ui,sans-serif;line-height:1.08;margin:0;font-weight:800}h1{font-size:clamp(30px,5vw,50px);font-weight:900}h2{font-size:clamp(24px,3vw,34px);margin-bottom:8px}h3{font-size:17px;margin-bottom:10px}
.wrap{max-width:1240px;margin:0 auto;padding:0 clamp(16px,3vw,32px)}header{padding:28px 0;border-bottom:1px solid var(--ln);background:radial-gradient(ellipse at 85% 0,rgba(59,79,216,.35),transparent 60%)}
header .wrap{display:flex;gap:14px;align-items:center}header svg{width:52px;height:52px;flex:none}header p{color:var(--mute);margin:6px 0 0}
section{padding:40px 0;border-bottom:1px solid var(--ln)}section:nth-of-type(even){background:var(--bg2)}.lead{color:var(--soft);max-width:48em;margin:0 0 20px}
.kpis{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:14px;margin-bottom:22px}.kpi{background:var(--pn);border:1px solid var(--ln);border-radius:16px;padding:16px}.kpi b{display:block;font:900 34px/1.05 "Red Hat Display",sans-serif}.kpi span{color:var(--mute);font-size:14px}.kpi.hi{background:var(--yel);color:var(--bg)}.kpi.hi span{color:#3a3a1a}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:14px}.g2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:18px}
.card{background:var(--pn);border:1px solid var(--ln);border-radius:16px;padding:16px}.card p{color:var(--mute);font-size:13px;margin:-4px 0 8px}
.find{list-style:none;padding:0;margin:0;display:grid;gap:10px}.find li{background:var(--pn);border:1px solid var(--ln);border-left:4px solid var(--teal);border-radius:12px;padding:12px 16px;color:var(--soft)}.find li.w{border-left-color:var(--yel)}.find li.r{border-left-color:var(--red)}.find b{color:var(--ink)}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--ln)}th{color:var(--mute);font-weight:600;font-size:13px}td.n{text-align:right;font-variant-numeric:tabular-nums}
.scroll{overflow-x:auto}.tag{font-size:12px;font-weight:700;padding:2px 8px;border-radius:999px;background:var(--pn2);border:1px solid var(--ln);white-space:nowrap}
.log{list-style:none;padding:0;margin:0;display:grid;gap:8px}.log li{padding:9px 14px;border-left:3px solid var(--teal);background:var(--pn);border-radius:0 10px 10px 0;color:var(--soft)}
svg.ch{width:100%;height:auto;display:block}tr.best td{color:var(--yel);font-weight:700}pre{background:#070e26;border:1px solid var(--ln);border-radius:12px;padding:14px;overflow-x:auto;color:#d6dcff}
footer{padding:24px 0 36px;color:var(--mute);font-size:14px}@media(max-width:800px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}}
"""
LOGO = ('<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="12" fill="#16245a"/>'
        '<path d="M9 11h9.5a13 13 0 0 1 0 26H9z" fill="#f7e463"/><path d="M20.5 13.2h6.3a10.8 10.8 0 0 1 0 21.6h-6.3z" '
        'fill="none" stroke="#4fc1c6" stroke-width="3.4"/></svg>')


def _n(x, d=2) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",") if isinstance(x, float) else f"{x:,}".replace(",", " ")


def _pct(x) -> str:
    return _n(100 * x, 1) + " %"


def hallazgos(res) -> list[tuple[str, str]]:
    p0, p = res["perfil_inicial"], res["perfil"]
    h = [("" if p0.calidad >= 85 else "w" if p0.calidad >= 70 else "r",
          f"La calidad inicial de los datos es <b>{p0.calidad}/100</b>; tras la limpieza queda en <b>{p.calidad}/100</b>.")]
    faltan = sorted([c for c in p0.columnas if c.pct_vacios > 0.02], key=lambda c: -c.vacios)[:3]
    if faltan:
        h.append(("w", "Faltan datos sobre todo en " + ", ".join(f"<b>{e(c.nombre)}</b> ({_pct(c.pct_vacios)})" for c in faltan) + "."))
    if p0.duplicados:
        h.append(("w", f"Había <b>{p0.duplicados} filas duplicadas</b> ({_pct(p0.duplicados / p0.n)})."))
    sesgo = [c for c in p.columnas if c.tipo == "num" and abs(c.stats.get("asimetria", 0)) > 1.5 and c.nombre != res["objetivo"]]
    if sesgo:
        c = max(sesgo, key=lambda c: abs(c.stats["asimetria"]))
        h.append(("", f"<b>{e(c.nombre)}</b> está muy sesgada (asimetría {_n(c.stats['asimetria'])}); la mediana ({_n(c.stats['mediana'])}) la describe mejor que el promedio ({_n(c.stats['media'])})."))
    casi = [x for x in res["pares"] if abs(x[2]) >= 0.85]
    if casi:
        h.append(("w", f"<b>{e(casi[0][0])}</b> y <b>{e(casi[0][1])}</b> están casi duplicadas (r = {_n(casi[0][2])})."))
    rel = res.get("relacion")
    if rel is not None and len(rel):
        h.append(("", f"Lo que más se relaciona con <b>{e(res['objetivo'])}</b>: " + ", ".join(
            f"<b>{e(r.variable)}</b> ({_n(r.fuerza)})" for r in rel.head(3).itertuples()) + "."))
    m = res.get("modelo")
    if m is not None:
        fila = m.tabla.set_index("modelo").loc[m.mejor]
        if m.tarea == "clasificacion" and m.extra["binaria"]:
            h.append(("", f"El mejor modelo es <b>{e(m.mejor)}</b>, con AUC de <b>{_n(fila['auc'], 3)}</b> y recall de {_pct(fila['recall'])} para «{e(str(m.extra['positiva']))}» en {m.n_test} filas de prueba."))
        elif m.tarea == "clasificacion":
            h.append(("", f"El mejor modelo es <b>{e(m.mejor)}</b>, con F1 macro de <b>{_n(fila['f1_macro'], 3)}</b> en {m.n_test} filas de prueba."))
        else:
            h.append(("", f"El mejor modelo es <b>{e(m.mejor)}</b>: explica el <b>{_pct(max(0, fila['r2']))}</b> de la variación (R²) con error medio de {_n(fila['mae'])}."))
        base = m.tabla.iloc[0]
        if (m.tarea == "regresion" and fila["r2"] < 0.1) or (m.tarea == "clasificacion" and m.extra["binaria"] and fila["auc"] < 0.62) \
                or (m.tarea == "clasificacion" and not m.extra["binaria"] and fila["f1_macro"] - base["f1_macro"] < 0.05):
            h.append(("r", "El modelo apenas mejora a la referencia: con estas columnas el objetivo casi no se puede anticipar."))
        h.append(("", "Para ese modelo pesan más " + ", ".join(f"<b>{e(v)}</b>" for v in m.importancia.variable.head(3)) + "."))
    return h


def generar(res: dict) -> str:
    p0, p, df = res["perfil_inicial"], res["perfil"], res["datos"]
    tipos = {c.nombre: c.tipo for c in p.columnas}
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    partes = []

    # resumen
    kp = [("hi", p0.calidad, "calidad de datos /100"), ("", _n(p.n), "filas analizadas"),
          ("", p.m, f"{sum(t == 'num' for t in tipos.values())} numéricas · {sum(t == 'cat' for t in tipos.values())} categóricas"),
          ("", _pct(p0.celdas_vacias / (p0.n * p0.m)), "celdas vacías al inicio"), ("", p0.duplicados, "filas duplicadas")]
    partes.append(f"""<section><div class="wrap"><h2>Resumen</h2><p class="lead">{_n(p0.n)} filas y {p0.m} columnas al cargar; {_n(p.n)} filas y {p.m} columnas tras la limpieza.</p>
<div class="kpis">{''.join(f'<div class="kpi {c}"><b>{v}</b><span>{e(t)}</span></div>' for c, v, t in kp)}</div>
<ul class="find">{''.join(f'<li class="{c}">{t}</li>' for c, t in hallazgos(res))}</ul></div></section>""")

    # perfil
    filas = []
    for c in p0.columnas:
        st = c.stats
        if c.tipo == "num":
            resumen = f"media {_n(st['media'])} · mediana {_n(st['mediana'])} · {_n(st['min'])} a {_n(st['max'])}"
        elif c.tipo == "fecha" and st:
            resumen = f"{st['min']:%d/%m/%Y} a {st['max']:%d/%m/%Y}"
        else:
            resumen = f"más frecuente: «{c.top[0][0][:28]}»" if c.top else ""
        filas.append(f"<tr><td><b>{e(c.nombre)}</b></td><td><span class='tag'>{TIPOS[c.tipo]}</span></td><td class='n'>{_pct(c.pct_vacios)}</td>"
                     f"<td class='n'>{_n(c.distintos)}</td><td class='n'>{_n(st.get('atipicos')) if c.tipo == 'num' else '—'}</td><td>{e(resumen)}</td></tr>")
    partes.append(f"""<section><div class="wrap"><h2>Perfil de las {p0.m} columnas</h2><p class="lead">Tipo detectado, vacíos, valores distintos y atípicos (regla de 1,5 rangos intercuartílicos).</p>
<div class="scroll"><table><thead><tr><th>Columna</th><th>Tipo</th><th>Vacíos</th><th>Distintos</th><th>Atípicos</th><th>Resumen</th></tr></thead><tbody>{''.join(filas)}</tbody></table></div></div></section>""")

    # limpieza
    partes.append(f"""<section><div class="wrap"><h2>Limpieza aplicada</h2><p class="lead">Cada paso con su efecto sobre los datos.</p>
<ul class="log">{''.join(f'<li>{e(x)}</li>' for x in res['registro'])}</ul></div></section>""")

    # exploración
    tarjetas = []
    for c in p.columnas[:30]:
        s = df[c.nombre]
        if c.tipo == "num":
            graf, sub = g.histograma(s), f"media {_n(c.stats['media'])} · desv. {_n(c.stats['desv'])} · asimetría {_n(c.stats['asimetria'])}"
        elif c.tipo == "cat":
            vc = s.value_counts().head(6)
            graf, sub = g.barras(vc.index, (vc / vc.sum() * 100 * len(s.dropna()) / len(s.dropna())).values, formato="{:.0f} %"), f"{c.distintos} categorías"
        elif c.tipo == "fecha":
            graf, sub = g.por_mes(s), "registros por mes"
        else:
            continue
        tarjetas.append(f'<div class="card"><h3>{e(c.nombre)}</h3><p>{e(sub)}</p>{graf}</div>')
    corr = res["correlacion"]
    calor = g.mapa_calor(corr) if len(corr) else "<p>Hacen falta dos columnas numéricas.</p>"
    partes.append(f"""<section><div class="wrap"><h2>Exploración</h2><p class="lead">Distribución de cada variable tras la limpieza y correlación de Pearson entre las numéricas.</p>
<div class="grid">{''.join(tarjetas)}</div><div class="g2" style="margin-top:20px"><div class="card"><h3>Matriz de correlación</h3>{calor}</div>
<div class="card"><h3>Pares más relacionados</h3>{g.barras([f'{a} · {b}' for a, b, _ in res['pares']], [v for *_, v in res['pares']], color=g.TURQUESA, formato='{:.2f}', ancho=4.2) if res['pares'] else ''}</div></div></div></section>""")

    # objetivo y modelo
    rel, m = res.get("relacion"), res.get("modelo")
    if rel is not None and len(rel):
        top = rel.head(14)
        partes.append(f"""<section><div class="wrap"><h2>Qué se relaciona con «{e(res['objetivo'])}»</h2><p class="lead">Fuerza de 0 a 1 con la medida adecuada para cada par de tipos (Pearson, punto-biserial, η o V de Cramér). En rojo, relación negativa.</p>
<div class="card">{g.barras(top.variable, top.fuerza, color=g.TURQUESA, formato='{:.2f}', ancho=6)}</div></div></section>""")
    if m is not None:
        cols = [c for c in m.tabla.columns if c != "modelo"]
        cab = "".join(f"<th>{e(c.replace('_', ' '))}</th>" for c in cols)
        cuerpo = "".join(f"<tr class='{'best' if r['modelo'] == m.mejor else ''}'><td>{e(r['modelo'])}</td>" + "".join(f"<td class='n'>{_n(float(r[c]), 3)}</td>" for c in cols) + "</tr>" for _, r in m.tabla.iterrows())
        if m.tarea == "clasificacion":
            vis = (g.roc(m.extra["fpr"], m.extra["tpr"], m.extra["auc"]) if m.extra["binaria"] else "") + g.confusion(m.extra["matriz"], m.extra["clases"])
        else:
            vis = g.real_vs_pred(m.extra["y_test"], m.extra["pred"])
        imp = m.importancia.head(12)
        partes.append(f"""<section><div class="wrap"><h2>Modelo: gana {e(m.mejor)}</h2><p class="lead">Elegido por validación cruzada de {e(m.extra['scoring'])} en entrenamiento ({_n(m.n_train)} filas) y medido en {_n(m.n_test)} filas de prueba que no vio. {len(m.variables)} variables de entrada{('; fuera por ser identificadores, fechas o texto: ' + ', '.join(e(x) for x in m.excluidas)) if m.excluidas else ''}.</p>
<div class="scroll"><table><thead><tr><th>Modelo</th>{cab}</tr></thead><tbody>{cuerpo}</tbody></table></div>
<div class="g2" style="margin-top:20px"><div class="card"><h3>Evaluación en prueba</h3>{vis}</div><div class="card"><h3>Importancia por permutación</h3><p>Cuánto empeora la métrica al desordenar cada variable.</p>{g.barras(imp.variable, imp.importancia, color=g.AMARILLO, formato='{:.3f}', ancho=4.2)}</div></div></div></section>""")

    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Informe · {e(res['nombre'])}</title><link href="https://fonts.googleapis.com/css2?family=Red+Hat+Display:wght@800;900&family=Red+Hat+Text:wght@400;600&display=swap" rel="stylesheet"><style>{CSS}</style></head><body>
<header><div class="wrap">{LOGO}<div><h1>Informe de datos</h1><p>{e(res['nombre'])} · generado con DD Insight el {fecha}</p></div></div></header>
{''.join(partes)}<footer><div class="wrap">Los resultados son un punto de partida: revisa los supuestos antes de decidir con ellos.</div></footer></body></html>"""
