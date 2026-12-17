"""Valida que uma consulta e somente leitura antes de executa-la."""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError


class UnsafeSQL(ValueError):
    pass


_FORBIDDEN_NAMES = (
    "Insert", "Update", "Delete", "Drop", "Create", "Alter", "Merge", "Command", "Set", "Into", "Lock",
    "Copy", "Attach", "Detach", "TruncateTable", "Use", "Pragma", "Transaction", "Commit", "Rollback",
    "Grant", "Revoke", "LoadData", "Kill", "Refresh", "Cache", "Uncache", "Describe", "Show",
)
FORBIDDEN = tuple(getattr(exp, name) for name in _FORBIDDEN_NAMES if hasattr(exp, name))
BLOCKED_FUNCTIONS = ("read_", "scan_", "sniff_", "parquet_", "glob", "getenv", "query", "load_", "install_", "pg_read", "pg_ls", "lo_", "dblink", "xp_", "sp_", "openrowset", "opendatasource", "utl_", "dbms_", "sleep", "benchmark", "pg_sleep", "duckdb_", "pragma_", "current_setting", "which_secret")

# ------------------------------------------------------------------------------------------------
# FUNCAO DE SERVICO GERENCIADO: a lista, a condicao de saida, e a fonte de cada entrada
# ------------------------------------------------------------------------------------------------
#
# O PROBLEMA. O produto conecta em PostgreSQL, MySQL e SQL Server REMOTOS desde sempre, e
# `DatabaseConfig.host` e livre. Em banco GERENCIADO (Amazon RDS e Aurora, Azure Database, Cloud SQL
# e AlloyDB, Oracle Autonomous Database) o proprio servico instala extensoes cujas funcoes mandam o
# conteudo da consulta para FORA do banco: para Lambda, para S3, para Blob Storage e para servico de
# IA. `azure_openai.create_embeddings(texto)` manda o texto do cliente para um modelo de IA, e o
# README promete, na primeira linha, "sem IA e sem enviar dados para fora da maquina".
#
# POR QUE NAO DAVA PARA USAR `BLOCKED_FUNCTIONS`. Medido no AST, nao suposto: `aws_lambda.invoke(x)`
# vira `Dot(this=Identifier(aws_lambda), expression=Anonymous(this=invoke))`. O ESQUEMA SAI do no da
# funcao e fica num `exp.Dot` ANCESTRAL, entao `node.name` vale so `invoke`. Barrar `invoke` pelo
# nome simples barraria consulta legitima; barrar `azure_openai.` exige recompor o nome QUALIFICADO,
# que e o que `_nome_qualificado` faz. Esse mecanismo e o que os conectores de BigQuery, Snowflake e
# Databricks vao reusar: a tabela abaixo ganha uma chave, e nada mais muda.
#
# A CONDICAO DE SAIDA, escrita porque lista a mao sem criterio e lista que ninguem consegue conferir.
# Entra aqui o nome que, PELA DOCUMENTACAO DO PROPRIO SERVICO (citada entrada por entrada):
#
#   (a) manda conteudo da consulta para fora do banco -- nuvem, servico de IA, objeto de
#       armazenamento, endpoint HTTP ou outro servidor; ou
#   (b) traz conteudo de fora para dentro da consulta (importacao de blob ou de bucket), porque
#       fonte que o dossie nao concilia entra na analise como se fosse da base; ou
#   (c) muda o estado do servidor ou sinaliza outra sessao -- controle, nao leitura; ou
#   (d) chama modelo de IA, MESMO LOCAL (`azure_local_ai`), porque a promessa publicada e "sem IA" e
#       nao apenas "sem envio".
#
# NA DUVIDA, BARRA -- regra do dono, 2026-12-17: seguranca e integridade vem antes de alcance. Onde a
# medida nao decidiu se uma funcao e fuga ou uso legitimo, ela ENTRA. Consulta legitima barrada e um
# aviso que o analista contorna reescrevendo a consulta; fuga que passa e a promessa quebrada em
# silencio. As tres entradas que estao aqui POR ESSA REGRA, e nao por medida, vao marcadas com
# "(na duvida)" no comentario da propria entrada.
#
# O QUE ESTA LISTA NAO ALCANCA, e por isso o README tambem diz isto ao usuario:
#
#   - Ela e POR NOME, logo FINITA. O servico pode publicar extensao nova amanha, e ela passa ate
#     alguem acrescentar a entrada.
#   - UDF de nome escolhido pelo cliente e invisivel por construcao. No Redshift, o comando
#     `CREATE EXTERNAL FUNCTION` liga um nome QUALQUER a uma funcao Lambda
#     (https://docs.aws.amazon.com/redshift/latest/dg/r_CREATE_EXTERNAL_FUNCTION.html), e nenhuma
#     lista de nomes pode prever o nome. O mesmo vale para modelo criado por `CREATE MODEL`.
#   - Quem nao depende da lista e o dossie: ele continua trazendo o SQL EXECUTADO, entao a consulta
#     fica legivel para quem revisa, mesmo que a lista nao a tenha reconhecido.
#
# POR QUE A TABELA E POR DIALETO MAS O QUE SE APLICA E A UNIAO -- e e divergencia declarada, nao
# descuido. A tabela e por dialeto porque e assim que a documentacao se organiza e e assim que o
# proximo conector entra. Mas o DIALETO NAO IDENTIFICA O SERVIDOR, e isso esta medido em dois
# pontos do proprio produto:
#
#   - `DATABASES["odbc"]` e `DATABASES["firebird"]` tem `"dialeto": None`. Uma tabela consultada
#     apenas pela chave do dialeto daria a esses dois protecao NENHUMA -- e ODBC e justamente o
#     conector em que o validador e a protecao inteira.
#   - o conector `postgresql` usa `pg8000`, e Redshift, Cloud SQL e AlloyDB respondem ao mesmo
#     protocolo. `dialeto == "postgres"` nao diz qual servidor esta do outro lado.
#
# Nenhuma entrada da tabela e nome plausivel em outro dialeto -- sao todos esquemas de fornecedor
# (`aws_`, `azure_`, `google_ml`, `dbms_cloud`) ou nomes de funcao de servidor --, entao aplicar a
# uniao nao cria falso positivo. `prefixos_gerenciados` devolve a uniao para QUALQUER dialeto,
# inclusive `None`, e `tests/test_plataforma.py` mede isso em vez de confiar nesta prosa.
#
# UMA ASSIMETRIA QUE A UNIAO CRIA, dita para nao enganar quem le a lista por fornecedor. O bloco do
# `mysql` traz `aws_` -- prefixo de FAMILIA, porque no Aurora MySQL o esquema vira sublinhado dentro
# do nome simples --, e na uniao ele cobre TODO esquema `aws_*`, inclusive os sete que o bloco do
# `postgres` lista um a um. Esses sete continuam escritos la porque e neles que mora a FONTE, que e o
# que torna a lista conferivel. Azure e Google NAO tem prefixo de familia: `azure_` e `google_` so
# estao cobertos pelos esquemas nomeados, entao extensao `azure_*` nova passa ate alguem acrescentar
# a entrada. Isso NAO e descuido disfarcado de desenho: e a mesma finitude declarada acima, e esta
# escrita aqui para que ninguem leia a cobertura da Azure como se fosse a da AWS. Ampliar para
# `azure_` e `google_` e decisao do dono, nao deste arquivo: ela barraria por familia sem fonte por
# entrada, que e justamente a disciplina que esta tabela existe para manter.
# ------------------------------------------------------------------------------------------------

FUNCOES_GERENCIADAS: dict[str, tuple[str, ...]] = {
    "postgres": (
        # --- AWS: RDS e Aurora PostgreSQL ---
        # aws_lambda.invoke(...) chama uma funcao Lambda com a carga que a consulta montar.
        # https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL-Lambda.html
        "aws_lambda.",
        # aws_s3.query_export_to_s3(...) exporta o RESULTADO de uma consulta para um bucket;
        # aws_s3.table_import_from_s3(...) traz de volta.
        # https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/postgresql-s3-export.html
        "aws_s3.",
        # aws_commons.create_s3_uri(...) e aws_commons.create_lambda_function_arn(...) montam o
        # DESTINO que as duas acima recebem. Barrar so a chamada final deixaria passar a metade que
        # ja nomeia o bucket, e uma consulta que monta destino de exportacao nao e leitura.
        # Mesmas duas paginas acima.
        "aws_commons.",
        # aws_bedrock.invoke_model(...) e aws_bedrock.invoke_model_get_embeddings(...) mandam o texto
        # para um modelo do Amazon Bedrock.
        # https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/postgresql-ml.html
        "aws_bedrock.",
        # aws_comprehend.detect_sentiment(...) manda o texto para o Amazon Comprehend. Mesma pagina.
        "aws_comprehend.",
        # aws_sagemaker.invoke_endpoint(...) manda as colunas para um endpoint do SageMaker.
        # Mesma pagina.
        "aws_sagemaker.",
        # `aws_ml` e o nome da extensao que instala os tres esquemas acima (`CREATE EXTENSION aws_ml
        # CASCADE`). (na duvida) A documentacao nao mostra funcao chamada como `aws_ml.algo(...)`, e
        # a entrada fica porque o custo de mante-la e zero e o de descobrir que existe e uma fuga.
        # Mesma pagina.
        "aws_ml.",
        # --- Azure: Azure Database for PostgreSQL flexible server ---
        # O `CREATE EXTENSION azure_ai` cria QUATRO esquemas, nomeados nesta pagina: azure_ai (com
        # set_setting/get_setting/generate/is_true/extract/rank), azure_openai, azure_cognitive e
        # azure_ml. Os quatro entram, um por linha, porque cada um e uma porta.
        # https://learn.microsoft.com/en-us/azure/postgresql/azure-ai/generative-ai-azure-overview
        "azure_ai.",
        # azure_openai.create_embeddings(deployment, input) manda o texto para o Azure OpenAI.
        # https://learn.microsoft.com/en-us/azure/postgresql/azure-ai/generative-ai-azure-openai
        "azure_openai.",
        # Esquema do azure_ai para o Azure Cognitive Services (analise de sentimento e afins).
        # Pagina do azure_ai acima.
        "azure_cognitive.",
        # Esquema do azure_ai para endpoint do Azure Machine Learning. Pagina do azure_ai acima.
        "azure_ml.",
        # azure_local_ai.create_embeddings(...) roda o modelo DENTRO do servidor, entao o dado nao
        # sai -- mas e IA, e a promessa publicada e "sem IA". Entra pela alinea (d).
        # https://learn.microsoft.com/en-us/azure/postgresql/extensions/azure-local-ai
        "azure_local_ai.",
        # azure_storage.blob_get / blob_list / account_add movem dado entre o servidor e uma conta
        # de armazenamento, nos dois sentidos.
        # https://learn.microsoft.com/en-us/azure/postgresql/extensions/reference-azure-storage-extension
        "azure_storage.",
        # --- Google: Cloud SQL for PostgreSQL e AlloyDB ---
        # Nome da extensao e do esquema no Cloud SQL.
        # https://docs.cloud.google.com/sql/docs/postgres/invoke-online-predictions
        "google_ml_integration.",
        # Esquema das versoes novas: google_ml.predict_row, google_ml.embedding, google_ml.generate,
        # google_ml.create_sm_secret e mais de vinte outras.
        # https://docs.cloud.google.com/alloydb/docs/reference/model-endpoint
        "google_ml.",
        # ml_predict_row(...) sem esquema nenhum, que e a forma documentada no Cloud SQL.
        # https://docs.cloud.google.com/sql/docs/postgres/invoke-online-predictions
        "ml_predict_row",
        # O AlloyDB expoe as MESMAS funcoes tambem no esquema `ai` (ai.generate, ai.rank, ...).
        # (na duvida) Um esquema chamado so `ai` poderia existir num banco do cliente; o que se barra
        # aqui e CHAMADA DE FUNCAO qualificada por ele, nao leitura de tabela, e consulta de analise
        # nao chama funcao de esquema `ai`. Mesma pagina do model-endpoint.
        "ai.",
        # --- PostgreSQL: funcoes de controle do proprio servidor (alinea c) ---
        # Sinalizacao de servidor: derrubam ou cancelam OUTRA sessao, recarregam a configuracao,
        # trocam o arquivo de log, pedem despejo de memoria de outro backend.
        # https://www.postgresql.org/docs/current/functions-admin.html (9.29.2)
        "pg_terminate_backend", "pg_cancel_backend", "pg_reload_conf", "pg_rotate_logfile",
        "pg_log_backend_memory_contexts",
        # set_config(nome, valor, local) e a forma de FUNCAO do comando SET, que `exp.Set` ja barra.
        # (na duvida) Aparece em ORM, e o Mestre avisou disso. Entra mesmo assim: deixar a funcao
        # passar enquanto o comando barra e a mesma porta com dois vereditos, e o analista que
        # precisa dela reescreve a consulta sem ela. 9.29.1 da mesma pagina.
        "set_config",
        # pg_notify(canal, carga) entrega a carga a qualquer sessao que esteja ouvindo o canal: e
        # uma saida de dado que nao passa pelo resultado da consulta.
        # https://www.postgresql.org/docs/current/sql-notify.html
        "pg_notify",
        # pg_logical_emit_message grava mensagem arbitraria no WAL, e consumidor de replicacao
        # logica a le de fora. Mesma pagina de functions-admin.
        "pg_logical_emit_message",
        # Travas consultivas: duram alem da consulta e afetam outras sessoes. Prefixo cobre
        # pg_advisory_lock, pg_advisory_unlock, pg_advisory_xact_lock e as variantes _shared.
        # Mesma pagina de functions-admin.
        "pg_advisory_",
        # Controle de replicacao e de backup: promovem o servidor, trocam o WAL, criam e derrubam
        # slot de replicacao (que e um fluxo de dado para fora, continuo). Mesma pagina.
        "pg_promote", "pg_switch_wal", "pg_create_logical_replication_slot",
        "pg_create_physical_replication_slot", "pg_drop_replication_slot", "pg_replication_slot_advance",
        "pg_backup_start", "pg_backup_stop", "pg_create_restore_point",
        # pg_stat_file le metadado de arquivo do servidor. `pg_read` e `pg_ls` ja estao em
        # BLOCKED_FUNCTIONS; este nao comeca por nenhum dos dois. Mesma pagina.
        "pg_stat_file",
    ),
    "mysql": (
        # Aurora MySQL expoe as funcoes nativas lambda_sync e lambda_async, SEM esquema: o nome
        # simples e o nome inteiro.
        # https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/AuroraMySQL.Integrating.NativeLambda.html
        "lambda_sync", "lambda_async",
        # Aurora machine learning no MySQL tambem usa nome simples, com sublinhado no lugar do
        # ponto: aws_bedrock_invoke_model, aws_comprehend_detect_sentiment (e _confidence) e
        # aws_sagemaker_invoke_endpoint. O prefixo `aws_` cobre os tres e e o mesmo prefixo que, no
        # nome QUALIFICADO, ja cobre os esquemas aws_* do PostgreSQL.
        # https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/mysql-ml.html
        "aws_",
    ),
    "tsql": (
        # `sp_invoke_external_rest_endpoint` manda carga para endpoint HTTPS, e a propria pagina da
        # Microsoft abre com "allows for the transfer of data and credentials to an external
        # entity". Ele ja cai no prefixo `sp_` de BLOCKED_FUNCTIONS, e a entrada fica escrita aqui
        # para que tirar `sp_` de la nao reabra esta porta em silencio.
        # https://learn.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-invoke-external-rest-endpoint-transact-sql
        "sp_invoke_external_rest_endpoint",
    ),
    "redshift": (
        # Redshift responde ao protocolo do PostgreSQL e tem as mesmas funcoes de sinalizacao.
        # https://docs.aws.amazon.com/redshift/latest/dg/PG_TERMINATE_BACKEND.html
        "pg_terminate_backend", "pg_cancel_backend",
    ),
    "oracle": (
        # Oracle Autonomous Database: DBMS_CLOUD.SEND_REQUEST faz requisicao HTTP e
        # DBMS_CLOUD.EXPORT_DATA escreve o resultado de uma consulta no object storage.
        # https://docs.oracle.com/en-us/iaas/autonomous-database-serverless/doc/dbms-cloud-subprograms.html
        #
        # `dbms_` e `utl_` JA estao em BLOCKED_FUNCTIONS, mas so pegam o nome SIMPLES -- e em Oracle
        # a chamada e sempre qualificada pelo pacote (`DBMS_CLOUD.send_request(...)`), onde o nome
        # simples e `send_request`. E exatamente o mesmo furo que esta PR conserta, no dialeto que o
        # produto tambem oferece. Aqui os dois prefixos valem sobre o nome QUALIFICADO.
        "dbms_", "utl_",
    ),
}


def prefixos_gerenciados(dialect: str | None = None) -> tuple[str, ...]:
    """Prefixos de nome qualificado que valem para `dialect`: hoje, a uniao de todos.

    O argumento existe e e honrado: ele e o ponto em que um dialeto novo poderia receber um conjunto
    PROPRIO, se algum dia houver entrada que seja fuga num dialeto e nome legitimo em outro. Hoje nao
    ha, e o motivo de devolver a uniao em vez do conjunto do dialeto esta medido no comentario de
    `FUNCOES_GERENCIADAS` -- `dialeto` vale `None` em ODBC e Firebird, e o conector `postgresql`
    alcanca Redshift, Cloud SQL e AlloyDB pelo mesmo protocolo.
    """
    uniao: set[str] = set()
    for prefixos in FUNCOES_GERENCIADAS.values():
        uniao.update(prefixos)
    return tuple(sorted(uniao))


def _partes_do_ponto(node: exp.Expression) -> list[str]:
    """Os nomes de uma cadeia de identificadores, da esquerda para a direita, em minusculas."""
    if isinstance(node, exp.Identifier):
        return [node.name.lower()]
    if isinstance(node, exp.Dot):
        return _partes_do_ponto(node.this) + _partes_do_ponto(node.expression)
    if isinstance(node, exp.Column):
        return [parte.lower() for parte in (node.catalog, node.db, node.table, node.name) if parte]
    return []


def _nome_qualificado(node: exp.Func) -> str:
    """`esquema.funcao` recomposto subindo a cadeia de `exp.Dot` acima do no da funcao.

    Para funcao sem esquema devolve o proprio nome simples, entao uma comparacao so serve para os
    dois casos. Identificador entre aspas nao escapa: `"azure_openai"."create_embeddings"(...)` da
    a mesma cadeia, porque `Identifier.name` ja vem sem as aspas (medido).
    """
    nome = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
    prefixo: list[str] = []
    atual: exp.Expression = node
    pai = atual.parent
    while isinstance(pai, exp.Dot) and pai.expression is atual:
        prefixo = _partes_do_ponto(pai.this) + prefixo
        atual, pai = pai, pai.parent
    return ".".join([*prefixo, nome])


def validate_select(sql: str, dialect: str, allowed_tables: set[str] | None = None) -> str:
    """Aceita uma unica consulta SELECT. Com allowed_tables, limita as tabelas lidas."""
    try:
        statements = [item for item in sqlglot.parse(sql, dialect=dialect) if item is not None]
    except SqlglotError as error:
        raise UnsafeSQL("Consulta invalida.") from error
    if len(statements) != 1:
        raise UnsafeSQL("Envie exatamente uma consulta.")
    root = statements[0]
    if not isinstance(root, exp.Query):
        raise UnsafeSQL("Somente consultas SELECT sao permitidas.")

    gerenciadas = prefixos_gerenciados(dialect)
    cte_names = {cte.alias.lower() for cte in root.find_all(exp.CTE)}
    for node in root.walk():
        if isinstance(node, FORBIDDEN):
            raise UnsafeSQL("A consulta contem uma operacao de escrita ou controle.")
        if isinstance(node, exp.Func):
            name = (node.name if isinstance(node, exp.Anonymous) else node.sql_name()).lower()
            if name.startswith(BLOCKED_FUNCTIONS):
                raise UnsafeSQL("A consulta usa uma funcao bloqueada.")
            if _nome_qualificado(node).startswith(gerenciadas):
                raise UnsafeSQL("A consulta usa uma funcao de servico gerenciado de nuvem.")
        if isinstance(node, exp.Table):
            # NOME DE QUATRO PARTES. Em SQL Server, `servidor.banco.esquema.tabela` le de OUTRO
            # servidor, por servidor vinculado, sem OPENQUERY nenhum -- a consulta sai da maquina
            # que o analista escolheu e nem o dossie mostra para onde foi.
            #
            # A MARCA E `node.this` SER UM `exp.Dot`, e NAO `node.catalog` estar preenchido, e isto
            # e divergencia MEDIDA do que o quadro recebido afirmava. Em `tsql`, `banco.esquema.
            # tabela` -- tres partes, rotina em SQL Server, Redshift e PostgreSQL -- tambem preenche
            # `catalog` (`catalog='banco'`, `db='esquema'`, `this=Identifier`). So com quatro partes
            # o sqlglot poe um `Dot` no lugar do nome (`catalog='servidor'`, `db='banco'`,
            # `this=Dot(esquema.tabela)`). Barrar por `catalog` barraria consulta legitima; barrar
            # pelo `Dot` pega tambem `servidor.banco..tabela`, que e a forma com esquema vazio.
            #
            # Vale em TODO dialeto, pelo mesmo motivo da uniao dos prefixos: o dialeto nao diz qual
            # servidor atende. Medido: `postgres`, `mysql` e `tsql` dao todos a mesma forma.
            if isinstance(node.this, exp.Dot):
                raise UnsafeSQL("A consulta aponta para um servidor externo.")
            if allowed_tables is not None:
                if not isinstance(node.this, exp.Identifier) or node.db or node.catalog:
                    raise UnsafeSQL("A consulta so pode ler as tabelas da analise.")
                table = node.name.lower()
                if table not in cte_names and table not in allowed_tables:
                    raise UnsafeSQL("A consulta so pode ler as tabelas da analise.")
    return sql.strip().rstrip(";")
