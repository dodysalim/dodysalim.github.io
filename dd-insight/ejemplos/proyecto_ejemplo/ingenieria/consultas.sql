-- Consultas de ejemplo sobre datos/almacen.sqlite
-- Ábrelo con DB Browser for SQLite, DBeaver, o en Python: sqlite3.connect('datos/almacen.sqlite')

-- 1. Cuántos registros hay en cada tabla
SELECT 'hechos' AS tabla, COUNT(*) AS filas FROM hechos
UNION ALL SELECT 'dim_provincia', COUNT(*) FROM "dim_provincia"
UNION ALL SELECT 'dim_estado_civil', COUNT(*) FROM "dim_estado_civil"
UNION ALL SELECT 'dim_tipo_vivienda', COUNT(*) FROM "dim_tipo_vivienda"
UNION ALL SELECT 'dim_canal', COUNT(*) FROM "dim_canal"
UNION ALL SELECT 'dim_mora', COUNT(*) FROM "dim_mora";

-- 2. Indicadores por provincia
SELECT "provincia", COUNT(*) AS registros, ROUND(AVG("mora_flag") * 100, 1) AS tasa_mora_pct, ROUND(AVG("puntaje_buro"), 2) AS promedio_puntaje_buro
FROM vista_analitica
GROUP BY "provincia"
ORDER BY registros DESC;

-- 3. Indicadores por estado_civil
SELECT "estado_civil", COUNT(*) AS registros, ROUND(AVG("mora_flag") * 100, 1) AS tasa_mora_pct, ROUND(AVG("puntaje_buro"), 2) AS promedio_puntaje_buro
FROM vista_analitica
GROUP BY "estado_civil"
ORDER BY registros DESC;

-- 4. Indicadores por tipo_vivienda
SELECT "tipo_vivienda", COUNT(*) AS registros, ROUND(AVG("mora_flag") * 100, 1) AS tasa_mora_pct, ROUND(AVG("puntaje_buro"), 2) AS promedio_puntaje_buro
FROM vista_analitica
GROUP BY "tipo_vivienda"
ORDER BY registros DESC;

-- Tendencia mensual
SELECT anio_mes, COUNT(*) AS registros, ROUND(AVG("mora_flag") * 100, 1) AS tasa_mora_pct
FROM vista_analitica
GROUP BY anio_mes
ORDER BY anio_mes;
