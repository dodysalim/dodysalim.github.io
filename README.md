<p align="center"><b>Español</b> · <a href="README.en.md">English</a></p>

# Portafolio · Dody Dueñas Remache

**Data Scientist Jr. · Análisis de Datos · Guayaquil, Ecuador · Remoto LatAm**

[Ver portafolio](https://dodysalim.github.io/) · [GitHub](https://github.com/dodysalim) · [LinkedIn](https://www.linkedin.com/in/dody-duenas/)

Sitio estático con 14 proyectos (5 Henry, 4 No Country y 5 personales) de Henry, No Country y proyectos personales. Incluye búsqueda por nombre o tecnología, filtros por origen, español/inglés, enlaces Power BI y análisis interactivo de agregados bancarios.

## Módulo 4 de Henry

Una sola ficha reúne los dos trabajos del módulo; no se cuentan como dos proyectos distintos.

- [FinanceGuard](https://github.com/dodysalim/churn-prediction-financeguard): proyecto integrador localizado en la carpeta M4, con notebooks y Power BI.
- [HealthPredict](projects/healthpredict/README.md): práctica de clasificación revisada, notebook guiado y seis pruebas de integridad y separación por paciente.

## Código y vista local

- `index.html`: estructura y metadatos.
- `js/main.js`: punto de entrada (módulos ES).
- `js/data/projects.js`: contenido de las fichas, créditos y presentación (solo datos).
- `js/catalog.js`: reglas del catálogo (origen, enlaces, orden, búsqueda); funciones puras.
- `js/templates.js`: plantillas de tarjetas y diálogo.
- `js/projects-view.js`: cuadrícula, filtros y diálogo.
- `js/bank-analysis.js`: agregación (pura) y gráfico del análisis interactivo.
- `effects.js`: animaciones, métricas y trayectoria.
- `i18n.js`: traducción y detección español/inglés.
- `style.css`: presentación oscura y reglas adaptables al ancho.
- `bank-data.json`: agregados originales de la vista interactiva.

```bash
python -m http.server 8000
```

Abre http://localhost:8000. Para la práctica M4, sigue las instrucciones de su carpeta; sus datos originales aún faltan. Los archivos fuente Power BI de TechCore y Bank Transactions no están incorporados a este repositorio; sus fichas indican ese alcance.

## Actualizar y comprobar

Actualiza las fichas en `js/data/projects.js` y sus traducciones en `i18n.js`. Comprueba los filtros de Henry / No Country / Personales, búsqueda vacía, diálogos, cambio de idioma y tabla de agregados. Mantén la atribución de proyectos colectivos y distingue pruebas, resultados de notebooks y escenarios simulados.

```bash
node --test tests/js/*.test.mjs
node --check i18n.js
python -m pip install -r projects/healthpredict/requirements.txt
python -m pytest projects/healthpredict/tests -q -o pythonpath=projects/healthpredict
```

GitHub Pages publica la raíz de `main`; no necesita otro proveedor de hosting.

## ConversaAI · No Country

Caso NLP del equipo S04-26-40, con enlace a [ConversaAI](https://github.com/dodysalim/ConversaAI-NLP-Support-Analytics). Conserva la atribución del equipo y distingue el score heurístico de churn de una probabilidad calibrada.

## Selección para reclutadores y CV

La página inicial destaca Cliente360, KrioMetrics y ConversaAI. El botón de descarga enlaza a `assets/Dody_Duenas_CV.pdf`, versión de dos páginas que presenta la experiencia en proyectos de datos, aclara el contexto de No Country en una nota y contextualiza métricas y escenarios. El original adjunto se conserva fuera del repositorio.


**KrioMetrics HTML:** [Español](https://dodysalim.github.io/refrigerant-gas-dashboard/web/?ui=es) · [English](https://dodysalim.github.io/refrigerant-gas-dashboard/web/?ui=en) · [Código](https://github.com/dodysalim/refrigerant-gas-dashboard). Incluye 55 fichas, calculadora P-T, comparador, ciclo y modelo estrella.


**DD Insight:** [Herramienta en línea](https://dodysalim.github.io/dd-insight/) · [Código y guía](dd-insight/README.md). Sube un archivo de datos y genera limpieza, EDA, ETL a SQLite, reporte Excel, kit de Power BI, notebook, un proyecto de machine learning con API, pruebas y monitoreo, y un equipo de IA con ChatGPT y Gemini que escribe el informe y responde preguntas sobre los datos.
