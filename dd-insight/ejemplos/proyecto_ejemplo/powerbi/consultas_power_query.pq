// Consultas de Power Query para el modelo estrella de DD Insight.
// Antes crea el parámetro RutaDatos (texto) con la carpeta datos\oro de este proyecto.
// Cada bloque es una consulta: Nuevo origen > Consulta en blanco > Editor avanzado > pega el bloque
// y cambia el nombre de la consulta al que indica su primera línea.

// Consulta: dim_canal
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\dim_canal.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"id_canal", Int64.Type}, {"canal", type text}}, "en-US")
in
    Tipos

// Consulta: dim_estado_civil
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\dim_estado_civil.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"id_estado_civil", Int64.Type}, {"estado_civil", type text}}, "en-US")
in
    Tipos

// Consulta: dim_fecha
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\dim_fecha.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"fecha", type date}, {"anio", Int64.Type}, {"trimestre", type text}, {"mes", Int64.Type}, {"nombre_mes", type text}, {"anio_mes", type text}, {"dia_semana", type text}, {"num_dia_semana", Int64.Type}}, "en-US")
in
    Tipos

// Consulta: dim_mora
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\dim_mora.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"id_mora", Int64.Type}, {"mora", type text}}, "en-US")
in
    Tipos

// Consulta: dim_provincia
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\dim_provincia.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"id_provincia", Int64.Type}, {"provincia", type text}}, "en-US")
in
    Tipos

// Consulta: dim_tipo_vivienda
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\dim_tipo_vivienda.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"id_tipo_vivienda", Int64.Type}, {"tipo_vivienda", type text}}, "en-US")
in
    Tipos

// Consulta: hechos
let
    Origen = Csv.Document(File.Contents(RutaDatos & "\hechos.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Encabezados = Table.PromoteHeaders(Origen, [PromoteAllScalars = true]),
    Tipos = Table.TransformColumnTypes(Encabezados, {{"id_cliente", type text}, {"fecha_solicitud", type date}, {"id_provincia", Int64.Type}, {"id_estado_civil", Int64.Type}, {"id_tipo_vivienda", Int64.Type}, {"id_canal", Int64.Type}, {"id_mora", Int64.Type}, {"edad", Int64.Type}, {"ingreso_mensual", type number}, {"antiguedad_laboral_anios", type number}, {"monto_prestamo", type number}, {"plazo_meses", Int64.Type}, {"puntaje_buro", type number}, {"num_tarjetas", Int64.Type}, {"mora_flag", Int64.Type}}, "en-US")
in
    Tipos
