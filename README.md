# Obras do Transferegov: atualização diária

Este repositório combina três ZIPs públicos do [Transferegov](https://api-publica.transferegov.gestao.gov.br/downloads) em `dados/lista_obras.csv`. A chave de cruzamento é `ID_PROPOSTA`. Cada linha representa a combinação de um projeto básico, um instrumento e uma AIO; quando há mais de um instrumento ou AIO, as linhas são preservadas. Campos sem registro correspondente ficam vazios.

## Ativação

1. Repositório: [santoshcfmusp/obras-transferegov-diario](https://github.com/santoshcfmusp/obras-transferegov-diario), na branch padrão `main`.
2. Em **Settings → Actions → General → Workflow permissions**, habilite a escrita do `GITHUB_TOKEN` se a organização restringir essa permissão. O workflow também declara `contents: write`.
3. Em **Actions → Atualizar obras do Transferegov**, execute **Run workflow** uma vez. Confirme que os arquivos `dados/lista_obras.csv`, `dados/status.json` e `dados/atividade.json` foram publicados.
4. No Excel 365, abra **Dados → Obter Dados → De Outras Fontes → Consulta Nula → Editor Avançado** e cole o conteúdo de `power-query.m`. Configure a origem como **Anônima** quando solicitado.

O agendamento ocorre diariamente às **06h23 de Brasília**. `status.json` registra a última coleta bem-sucedida. `atividade.json` registra **toda tentativa**, inclusive quando a coleta falha, gerando um commit diário para manter atividade no repositório. A execução agendada do GitHub pode atrasar ou deixar de ocorrer; confira a data em `atividade.json` e as falhas na aba **Actions**. Se o GitHub desativar o agendamento, será necessária reativação pela interface. Um commit automático reduz o risco de inatividade, mas não substitui uma supervisão externa do agendamento.

## Dados e limites

| Saída | Fonte |
| --- | --- |
| `APELIDO_EMPREENDIMENTO` | `siconv_projeto_basico_acffo_modulo_empresas.zip` |
| `MOTIVO_SUSPENSAO`, `DATA_LIMITE_SUSPENSIVA`, `DATA_RETIRADA_SUSPENSIVA`, `SITUACAO_CONTRATACAO` | `siconv_convenio.zip` |
| `SITUACAO_AIO`, `DATA_EMISSAO_AIO`, `ID_AIO` | `siconv_inst_cont_proposta_aio_modulo_empresas.zip` |

Datas são mantidas no formato recebido da fonte. A consulta do Excel recupera o CSV atualizado quando for **atualizada**; o agendamento da coleta ocorre na nuvem, independentemente de o Excel estar aberto.

## Validação local opcional

Com Python 3.13 e três ZIPs baixados com os nomes originais em uma pasta:

```sh
python atualizar.py --local-zip-dir caminho/para/zips --output-dir dados
```

O programa interrompe a publicação se algum download falhar, se uma coluna esperada desaparecer ou se não houver obras. Ele grava o CSV e um `status.json` com contagens e hashes dos ZIPs para auditoria.
