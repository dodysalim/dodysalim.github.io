<h1 align="center">Dody Dueñas Remache · Data Portfolio</h1>
<p align="center"><b>GitHub Pages · Data analytics · Bilingual</b></p>
<p align="center"><a href="README.md">Español</a></p>

---

**Junior Data Scientist · Data Analytics · Guayaquil, Ecuador · Remote LATAM**

[Live portfolio](https://dodysalim.github.io/) · [GitHub profile](https://github.com/dodysalim) · [LinkedIn](https://www.linkedin.com/in/dody-duenas/)

A responsive static portfolio with 13 project entries (5 Henry, 4 No Country and 4 personal projects), project search, category filters, English/Spanish interface, Power BI links and interactive aggregated banking analysis.

## Run locally

```bash
python -m http.server 8000
```

Open http://localhost:8000. GitHub Pages publishes the root of `main`.

## Architecture

| File | Role |
| --- | --- |
| `index.html`, `style.css` | Page and responsive styling |
| `js/main.js` | ES module entry point |
| `js/data/projects.js`, `js/catalog.js` | Project data and catalog rules |
| `js/templates.js`, `js/projects-view.js` | Cards, filters and dialogs |
| `js/bank-analysis.js`, `bank-data.json` | Banking aggregates and chart |
| `effects.js`, `i18n.js` | Animation and language switching |

## Verify changes

```bash
node --test tests/js/*.test.mjs
node --check i18n.js
python -m pip install -r projects/healthpredict/requirements.txt
python -m pytest projects/healthpredict/tests -q -o pythonpath=projects/healthpredict
```

## Featured cases

- [FinanceGuard](https://github.com/dodysalim/churn-prediction-financeguard) and [HealthPredict](projects/healthpredict/README.md): Henry M4.
- [TechCore](projects/techcore-sales-powerbi/README.md) and [Bank Transactions](projects/bank-transactions-powerbi/README.md): BI documentation.
- [ConversaAI](https://github.com/dodysalim/ConversaAI-NLP-Support-Analytics): team NLP project.

HealthPredict's original data are not included. Some Power BI source files are not present; their project pages describe that scope. Team attribution and evaluation limitations are preserved.


**KrioMetrics HTML:** [English](https://dodysalim.github.io/refrigerant-gas-dashboard/web/?ui=en) · [Español](https://dodysalim.github.io/refrigerant-gas-dashboard/web/?ui=es) · [Source](https://github.com/dodysalim/refrigerant-gas-dashboard). Includes 55 entries, P-T calculator, comparator, cycle and star schema.
