let
    Url = "https://raw.githubusercontent.com/santoshcfmusp/obras-transferegov-diario/main/dados/lista_obras.csv",
    Fonte = Csv.Document(
        Binary.Buffer(Web.Contents(Url)),
        [Delimiter = ";", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    Cabecalhos = Table.PromoteHeaders(Fonte, [PromoteAllScalars = true])
in
    Cabecalhos
