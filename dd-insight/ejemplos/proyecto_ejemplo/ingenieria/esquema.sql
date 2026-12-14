CREATE TABLE "dim_provincia" (
  "id_provincia" INTEGER PRIMARY KEY,
  "provincia" TEXT NOT NULL
);

CREATE TABLE "dim_estado_civil" (
  "id_estado_civil" INTEGER PRIMARY KEY,
  "estado_civil" TEXT NOT NULL
);

CREATE TABLE "dim_tipo_vivienda" (
  "id_tipo_vivienda" INTEGER PRIMARY KEY,
  "tipo_vivienda" TEXT NOT NULL
);

CREATE TABLE "dim_canal" (
  "id_canal" INTEGER PRIMARY KEY,
  "canal" TEXT NOT NULL
);

CREATE TABLE "dim_mora" (
  "id_mora" INTEGER PRIMARY KEY,
  "mora" TEXT NOT NULL
);

CREATE TABLE "dim_fecha" (
  "fecha" TEXT PRIMARY KEY,
  "anio" INTEGER NOT NULL,
  "trimestre" TEXT NOT NULL,
  "mes" INTEGER NOT NULL,
  "nombre_mes" TEXT NOT NULL,
  "anio_mes" TEXT NOT NULL,
  "dia_semana" TEXT NOT NULL,
  "num_dia_semana" INTEGER NOT NULL
);

CREATE TABLE "hechos" (
  "id_cliente" TEXT PRIMARY KEY,
  "fecha_solicitud" TEXT,
  "id_provincia" INTEGER,
  "id_estado_civil" INTEGER,
  "id_tipo_vivienda" INTEGER,
  "id_canal" INTEGER,
  "id_mora" INTEGER,
  "edad" INTEGER,
  "ingreso_mensual" REAL,
  "antiguedad_laboral_anios" REAL,
  "monto_prestamo" REAL,
  "plazo_meses" INTEGER,
  "puntaje_buro" REAL,
  "num_tarjetas" INTEGER,
  "mora_flag" INTEGER,
  FOREIGN KEY ("id_provincia") REFERENCES "dim_provincia" ("id_provincia"),
  FOREIGN KEY ("id_estado_civil") REFERENCES "dim_estado_civil" ("id_estado_civil"),
  FOREIGN KEY ("id_tipo_vivienda") REFERENCES "dim_tipo_vivienda" ("id_tipo_vivienda"),
  FOREIGN KEY ("id_canal") REFERENCES "dim_canal" ("id_canal"),
  FOREIGN KEY ("id_mora") REFERENCES "dim_mora" ("id_mora"),
  FOREIGN KEY ("fecha_solicitud") REFERENCES "dim_fecha" ("fecha")
);

-- Vista con los nombres legibles, lista para consultar
CREATE VIEW "vista_analitica" AS
SELECT h.*, "dim_provincia"."provincia", "dim_estado_civil"."estado_civil", "dim_tipo_vivienda"."tipo_vivienda", "dim_canal"."canal", "dim_mora"."mora", d."anio", d."anio_mes", d."trimestre"
FROM "hechos" h LEFT JOIN "dim_provincia" USING ("id_provincia") LEFT JOIN "dim_estado_civil" USING ("id_estado_civil") LEFT JOIN "dim_tipo_vivienda" USING ("id_tipo_vivienda") LEFT JOIN "dim_canal" USING ("id_canal") LEFT JOIN "dim_mora" USING ("id_mora") LEFT JOIN "dim_fecha" d ON d."fecha" = h."fecha_solicitud";
