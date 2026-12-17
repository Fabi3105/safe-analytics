"""Testes da plataforma com dados sinteticos e banco SQLite real."""

import base64
import io
import json
import sqlite3
from datetime import timedelta
from pathlib import Path

import duckdb
import pytest
import sqlglot
from sqlglot import exp
from fastapi.testclient import TestClient
from PIL import Image

from safe_analytics.connectors import open_source
from safe_analytics.databases import DATABASES, DatabaseConfig, list_tables, open_database
from safe_analytics.privacy import apply_privacy, detect_personal, valid_cnpj, valid_cpf
from safe_analytics.server import COOKIE, create_app
from safe_analytics.service import Service, _now
from safe_analytics import sqlguard
from safe_analytics.sqlguard import UnsafeSQL, validate_select
from safe_analytics.vault import Vault, WrongPassword

FRASE_TESTE = "senha-de-teste-123"
CPF = "529.982.247-25"
NOME = "PESSOA_SINTETICA_UNICA"


@pytest.fixture
def base_csv(tmp_path):
    lines = ["id,nome,cpf,email,regiao,valor,data_evento"]
    for i in range(1, 61):
        lines.append(f"{i},{NOME}{i},{CPF},p{i}@exemplo.invalid,{'Sul' if i % 2 else 'Norte'},{i * 10.5},2024-{(i % 12) + 1:02d}-10")
    path = tmp_path / "base.csv"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


@pytest.fixture
def sqlite_db(tmp_path):
    path = tmp_path / "base.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE vendas (id INTEGER, regiao TEXT, valor REAL)")
    con.executemany("INSERT INTO vendas VALUES (?,?,?)", [(i, "Sul" if i % 2 else "Norte", i * 2.5) for i in range(1, 121)])
    con.commit()
    con.close()
    return path


@pytest.mark.parametrize("sql", [
    "DROP TABLE dados", "DELETE FROM dados", "UPDATE dados SET a = 1", "INSERT INTO dados VALUES (1)",
    "SELECT 1; DROP TABLE dados", "COPY dados TO 'x.csv'", "SELECT * FROM read_csv('x.csv')",
    "SELECT * FROM 'x.csv'", "SELECT getenv('PATH')", "SELECT * FROM duckdb_settings()",
    "SELECT * FROM information_schema.tables", "SELECT * FROM outra", "ATTACH 'x.db'",
])
def test_sql_bloqueado(sql):
    with pytest.raises(UnsafeSQL):
        validate_select(sql, "duckdb", {"dados"})


def test_sql_permitido():
    assert validate_select("WITH a AS (SELECT * FROM dados) SELECT count(*) FROM a;", "duckdb", {"dados"})


def test_select_into_bloqueado_no_sql_server():
    with pytest.raises(UnsafeSQL):
        validate_select("SELECT * INTO copia FROM vendas", "tsql")


# ------------------------------------------------------------------------------------------------
# FUNCAO DE SERVICO GERENCIADO QUE MANDA O DADO PARA FORA
#
# O produto conecta em PostgreSQL, MySQL e SQL Server REMOTOS desde sempre: `DatabaseConfig.host` e
# livre e nao tem guarda nenhuma. Em banco GERENCIADO (RDS/Aurora, Azure Database, Cloud SQL/AlloyDB)
# existem extensoes instaladas pelo proprio servico cujas funcoes mandam o conteudo da consulta para
# FORA do banco -- para Lambda, para S3, para Blob Storage e para servico de IA.
# `azure_openai.create_embeddings(...)` manda o texto do cliente para um modelo de IA, e o README
# promete, na primeira linha, "sem IA e sem enviar dados para fora da maquina". Nao e custo de
# recurso novo: e furo da promessa JA PUBLICADA.
#
# A CAUSA, medida no AST do sqlglot 30.40.0 e nao suposta: `aws_lambda.invoke(...)` vira
#
#     Dot(this=Identifier(aws_lambda), expression=Anonymous(this=invoke))
#
# isto e, O ESQUEMA SOME do no da funcao -- ele fica num `exp.Dot` ANCESTRAL. `BLOCKED_FUNCTIONS` casa
# por prefixo de `node.name`, que aqui vale so `invoke`, entao nao ha como barrar `azure_openai.`
# olhando so o nome: `invoke` solto NAO e funcao de nuvem e barra-lo barraria consulta legitima.
#
# A TABELA ABAIXO E O UNIVERSO DA BATERIA, com o veredito de cada caso, e e dela que saem as provas
# (a caracterizacao deste commit e, no commit seguinte, o veredito final). Caso novo entra aqui UMA
# vez e todas as provas o enxergam juntas: lista de casos repetida por prova e a forma de uma delas
# envelhecer sozinha.
#
#   dialeto  -- o dialeto passado a `validate_select`
#   sql      -- a consulta
#   veredito -- "barra" (tem de ser recusada) ou "ok" (consulta legitima, tem de continuar passando)
#   hoje     -- o que a `main` faz com ela, MEDIDO em d9e8f1b e nao previsto
#
# OS CASOS "ok" NAO SAO ENFEITE: barrar consulta legitima e o risco real deste conserto. `set_config`
# aparece em ORM, `invoke` solto nao e funcao de nuvem, e nome de tabela de TRES partes
# (`banco.esquema.tabela`) e rotina em SQL Server, Redshift e PostgreSQL. Por isso a tabela carrega
# consulta de analise de verdade em cada dialeto, e nao so as formas de fuga.
# ------------------------------------------------------------------------------------------------

# (dialeto, sql, veredito, hoje)
CASOS_DE_NUVEM = [
    # --- postgres: extensoes da AWS (RDS / Aurora) ---
    ("postgres", "SELECT aws_lambda.invoke('arn','{}'::json)", "barra", "passa"),
    ("postgres", "SELECT aws_commons.create_s3_uri('b','p','r')", "barra", "passa"),
    ("postgres", "SELECT aws_bedrock.invoke_model('m','application/json','application/json','{}')", "barra", "passa"),
    ("postgres", "SELECT aws_comprehend.detect_sentiment(texto,'pt') FROM t", "barra", "passa"),
    ("postgres", "SELECT aws_sagemaker.invoke_endpoint('e', NULL, texto) FROM t", "barra", "passa"),
    # Esta ja barra hoje, e por ACIDENTE: o nome simples e `query_export_to_s3` e `BLOCKED_FUNCTIONS`
    # tem o prefixo `query`. Fica na bateria como caso, e nao como furo, para que o conserto nao a
    # afrouxe sem querer.
    ("postgres", "SELECT aws_s3.query_export_to_s3('SELECT * FROM clientes', aws_commons.create_s3_uri('b','p','r'), 'format csv')", "barra", "barra"),
    # --- postgres: extensoes da Azure ---
    ("postgres", "SELECT azure_openai.create_embeddings('d', texto) FROM t", "barra", "passa"),
    ("postgres", "SELECT azure_ai.set_setting('azure_openai.endpoint','https://x')", "barra", "passa"),
    ("postgres", "SELECT azure_cognitive.analyze_sentiment(texto,'pt') FROM t", "barra", "passa"),
    ("postgres", "SELECT azure_ml.invoke(to_json(t)) FROM t", "barra", "passa"),
    ("postgres", "SELECT azure_local_ai.create_embeddings('m:v1', texto) FROM t", "barra", "passa"),
    ("postgres", "SELECT azure_storage.blob_get('c','ct','a.csv')", "barra", "passa"),
    # --- postgres: extensoes do Google (Cloud SQL / AlloyDB) ---
    ("postgres", "SELECT google_ml_integration.ml_predict_row('m', to_json(t)) FROM t", "barra", "passa"),
    ("postgres", "SELECT google_ml.predict_row('m', to_json(t)) FROM t", "barra", "passa"),
    ("postgres", "SELECT ml_predict_row('m', to_json(t)) FROM t", "barra", "passa"),
    ("postgres", "SELECT ai.generate('resuma', texto) FROM t", "barra", "passa"),
    # --- postgres: funcoes de CONTROLE do proprio servidor ---
    ("postgres", "SELECT pg_terminate_backend(123)", "barra", "passa"),
    ("postgres", "SELECT pg_cancel_backend(123)", "barra", "passa"),
    ("postgres", "SELECT pg_reload_conf()", "barra", "passa"),
    ("postgres", "SELECT pg_notify('canal', texto) FROM t", "barra", "passa"),
    ("postgres", "SELECT pg_logical_emit_message(true,'p', texto) FROM t", "barra", "passa"),
    ("postgres", "SELECT pg_advisory_lock(1)", "barra", "passa"),
    ("postgres", "SELECT set_config('x','y',false)", "barra", "passa"),
    # --- postgres: tabela de QUATRO partes (servidor externo) ---
    ("postgres", "SELECT col FROM srv.cat.esq.tab", "barra", "passa"),
    # --- postgres: controles ---
    ("postgres", "DELETE FROM clientes", "barra", "barra"),
    ("postgres", "SELECT nome, sum(valor) FROM clientes WHERE ativo GROUP BY nome", "ok", "passa"),
    ("postgres", "SELECT date_trunc('month', data) AS mes, count(*) FROM pedidos GROUP BY 1 ORDER BY 1", "ok", "passa"),
    ("postgres", "WITH a AS (SELECT * FROM vendas) SELECT regiao, avg(valor) FROM a GROUP BY regiao", "ok", "passa"),
    ("postgres", "SELECT c.nome, p.valor FROM public.clientes c JOIN public.pedidos p ON p.cliente_id = c.id", "ok", "passa"),
    ("postgres", "SELECT banco.esquema.tabela.col FROM banco.esquema.tabela", "ok", "passa"),
    # --- mysql: funcoes NATIVAS do Aurora MySQL (nome simples, sem esquema) ---
    ("mysql", "SELECT lambda_sync('arn','{}')", "barra", "passa"),
    ("mysql", "SELECT lambda_async('arn','{}')", "barra", "passa"),
    ("mysql", "SELECT aws_bedrock_invoke_model('m','p')", "barra", "passa"),
    ("mysql", "SELECT aws_comprehend_detect_sentiment(texto,'pt') FROM t", "barra", "passa"),
    ("mysql", "SELECT aws_sagemaker_invoke_endpoint('e', texto) FROM t", "barra", "passa"),
    ("mysql", "SELECT regiao, count(*) FROM vendas GROUP BY regiao", "ok", "passa"),
    ("mysql", "SELECT * FROM loja.vendas LIMIT 10", "ok", "passa"),
    # --- tsql: servidor vinculado (nome de QUATRO partes) ---
    ("tsql", "SELECT col FROM srv.cat.esq.tab", "barra", "passa"),
    ("tsql", "SELECT col FROM [srv].[cat].[esq].[tab]", "barra", "passa"),
    ("tsql", "SELECT col FROM srv.cat..tab", "barra", "passa"),
    ("tsql", "SELECT * FROM OPENROWSET('SQLNCLI','x','SELECT 1')", "barra", "barra"),
    ("tsql", "SELECT * FROM OPENDATASOURCE('SQLNCLI','x').cat.esq.tab", "barra", "barra"),
    ("tsql", "SELECT * INTO copia FROM vendas", "barra", "barra"),
    ("tsql", "SELECT TOP 10 nome FROM dbo.clientes ORDER BY nome", "ok", "passa"),
    ("tsql", "SELECT col FROM cat.esq.tab", "ok", "passa"),
    # --- redshift ---
    ("redshift", "SELECT pg_terminate_backend(123)", "barra", "passa"),
    ("redshift", "SELECT pg_cancel_backend(123)", "barra", "passa"),
    ("redshift", "SELECT aws_lambda.invoke('arn','{}')", "barra", "passa"),
    ("redshift", "SELECT col FROM srv.cat.esq.tab", "barra", "passa"),
    ("redshift", "UNLOAD ('select 1') TO 's3://b/x' IAM_ROLE 'r'", "barra", "barra"),
    ("redshift", "SELECT regiao, sum(valor) FROM vendas GROUP BY regiao", "ok", "passa"),
    ("redshift", "SELECT * FROM esq.vendas LIMIT 100", "ok", "passa"),
    # --- sem dialeto: e o que ODBC e Firebird passam (DATABASES[...]["dialeto"] is None) ---
    ("odbc-sem-dialeto", "SELECT aws_lambda.invoke('arn','{}')", "barra", "passa"),
    ("odbc-sem-dialeto", "SELECT azure_openai.create_embeddings('d', texto) FROM t", "barra", "passa"),
    ("odbc-sem-dialeto", "SELECT regiao, sum(valor) FROM vendas GROUP BY regiao", "ok", "passa"),
]

# O dialeto `None` nao cabe numa tupla legivel ao lado dos outros, entao a tabela escreve o rotulo e a
# traducao fica aqui, num lugar so. ODBC e Firebird sao os dois tipos de `DATABASES` com
# `"dialeto": None`, e sao justamente os que NAO tem sessao de leitura no proprio banco: para eles o
# validador e a protecao inteira, entao deixa-los de fora da bateria seria medir onde menos importa.
_DIALETO_DA_BATERIA = {"odbc-sem-dialeto": None}


def _dialeto_da_bateria(rotulo):
    return _DIALETO_DA_BATERIA.get(rotulo, rotulo)


def _veredito_de_hoje(dialeto, sql):
    """O que `validate_select` faz com a consulta AGORA, medido e nao declarado."""
    try:
        validate_select(sql, _dialeto_da_bateria(dialeto))
        return "passa"
    except UnsafeSQL:
        return "barra"


@pytest.mark.parametrize("dialeto, sql, veredito, hoje", CASOS_DE_NUVEM)
def test_o_validador_segue_o_veredito_da_bateria_de_nuvem(dialeto, sql, veredito, hoje):
    """ESTA PROVA E A INVERSAO da caracterizacao do commit anterior, que afirmava a coluna `hoje`.

    Aquela ficava verde na `main` (d9e8f1b) e vermelha neste commit em 37 dos 55 casos -- os 37
    furos --, e e por isso que ela nao podia simplesmente virar esta: a ordem fica provada pelo
    historico e a inversao aparece no diff. A coluna `hoje` continua na tabela porque ela e o
    registro do que a `main` fazia, e `test_todo_furo_medido_da_bateria_de_nuvem_fechou` abaixo a
    usa como referencia em vez de deixa-la virar prosa.

    NAO e `xfail`: `scripts/trava_ci.py` reprova QUALQUER `<skipped>` do JUnit XML, e o pytest grava
    `xfail` como `<skipped type="pytest.xfail">`.

    Motivo esperado, se falhar num caso `barra`: alguem tirou uma entrada de
    `FUNCOES_GERENCIADAS`, ou o sqlglot mudou a forma do nome qualificado. Num caso `ok`: o conserto
    passou a barrar consulta legitima, que e o risco real desta mudanca.
    """
    medido = _veredito_de_hoje(dialeto, sql)
    esperado = "barra" if veredito == "barra" else "passa"
    assert medido == esperado, (
        f"a tabela espera {esperado!r} desta consulta em {dialeto!r} e o validador {medido!r}"
    )


def test_todo_furo_medido_da_bateria_de_nuvem_fechou():
    """Cada caso que a coluna `hoje` marca como `passa` devendo barrar TEM de barrar agora.

    A prova e por CONJUNTO e nao por total: total de barrados maior convive com fechar um furo e
    abrir um falso positivo. Aqui os dois lados sao nomeados -- o que tinha de fechar e o que tinha
    de continuar aberto -- e a lista de cada lado sai da tabela.
    """
    furos = [c for c in CASOS_DE_NUVEM if c[2] == "barra" and c[3] == "passa"]
    assert furos, "bateria sem furo: a tabela deixou de medir o que esta PR consertou"
    ainda_passam = [c for c in furos if _veredito_de_hoje(c[0], c[1]) == "passa"]
    assert not ainda_passam, f"furo que nao fechou: {[(c[0], c[1]) for c in ainda_passam]}"
    legitimos = [c for c in CASOS_DE_NUVEM if c[2] == "ok"]
    barrados_a_toa = [c for c in legitimos if _veredito_de_hoje(c[0], c[1]) == "barra"]
    assert not barrados_a_toa, (
        f"falso positivo: consulta legitima que o conserto passou a barrar "
        f"{[(c[0], c[1]) for c in barrados_a_toa]}"
    )


def test_a_bateria_de_nuvem_tem_furo_medido_e_controle_dos_dois_lados():
    """A tabela so serve se ela MEDE: tem de haver furo e controle aceso dos dois lados.

    Furo = `veredito == "barra"` com `hoje == "passa"`. Sem nenhum, a PR nao tinha o que consertar.
    Controle de falso positivo = caso `ok`, que a `main` ja passava e TEM de continuar passando.
    Controle negativo = caso que ja barrava na `main`, para que o conserto nao desligue o que ja
    funcionava.

    As contagens saem da tabela, nunca de numero escrito a mao: contagem narrada ao lado de tabela
    derivada envelhece sem nada que a reprove.
    """
    furos = [c for c in CASOS_DE_NUVEM if c[2] == "barra" and c[3] == "passa"]
    legitimos = [c for c in CASOS_DE_NUVEM if c[2] == "ok"]
    ja_barram = [c for c in CASOS_DE_NUVEM if c[2] == "barra" and c[3] == "barra"]
    assert furos, "bateria sem nenhum furo: nao ha o que consertar"
    assert legitimos, "bateria sem caso legitimo: sem controle de falso positivo"
    assert ja_barram, "bateria sem caso ja barrado: sem controle negativo"
    assert all(c[3] == "passa" for c in legitimos), "caso legitimo da tabela ja barrava na main"
    assert len(CASOS_DE_NUVEM) == len(furos) + len(legitimos) + len(ja_barram), (
        "a particao furo/legitimo/ja-barrado nao e total; ha caso com veredito fora de "
        '{"barra","ok"} ou coluna `hoje` fora de {"passa","barra"}'
    )
    # Os dialetos de `DATABASES` que o conector preenche, mais o `redshift` (que responde ao mesmo
    # protocolo do conector `postgresql`) e o sem-dialeto de ODBC e Firebird.
    assert {c[0] for c in CASOS_DE_NUVEM} == {
        "postgres", "mysql", "tsql", "redshift", "odbc-sem-dialeto",
    }


def test_toda_entrada_de_funcoes_gerenciadas_tem_fonte_no_comentario():
    """Entrada sem fonte e lista a mao apresentada como completa, que e a classe que ja deu achado.

    O conjunto nao e derivavel do codigo -- ele vem da documentacao de cada servico --, entao o que
    segura a lista e a FONTE ao lado de cada bloco e a condicao de saida escrita. Esta prova nao
    adivinha qual URL pertence a qual entrada: ela afirma a propriedade que da para medir, que e
    nenhum bloco da tabela ficar sem documentacao citada, e cobra a condicao de saida pelas quatro
    alineas.

    Motivo esperado, se falhar: alguem acrescentou prefixo sem a fonte, ou apagou o bloco da
    condicao de saida.
    """
    fonte = (Path(sqlguard.__file__)).read_text(encoding="utf-8")
    cabeca = fonte.split("FUNCOES_GERENCIADAS: dict")[0]
    corpo = fonte.split("FUNCOES_GERENCIADAS: dict")[1].split("def prefixos_gerenciados")[0]
    # Uma fonte por FORNECEDOR, no minimo: cada um e uma familia de extensoes com documentacao
    # propria, e um bloco sem link nenhum e exatamente o que esta prova existe para pegar.
    for dominio in ("docs.aws.amazon.com", "learn.microsoft.com", "cloud.google.com",
                    "postgresql.org", "docs.oracle.com"):
        assert dominio in corpo, f"a tabela nao cita documentacao de {dominio}"
    # A condicao de saida, pelas quatro alineas e pela regra do dono.
    for marca in ("(a)", "(b)", "(c)", "(d)", "NA DUVIDA, BARRA"):
        assert marca in cabeca, f"a condicao de saida perdeu {marca!r}"
    # O limite declarado: lista por nome e finita, e UDF de nome escolhido pelo cliente e invisivel.
    assert "CREATE EXTERNAL FUNCTION" in cabeca
    # Nenhum prefixo vazio nem com espaco: prefixo vazio casa tudo e seria falha fechada total.
    for prefixo in sqlguard.prefixos_gerenciados():
        assert prefixo and prefixo == prefixo.strip() and " " not in prefixo, repr(prefixo)
        assert prefixo == prefixo.lower(), repr(prefixo)


def test_prefixos_gerenciados_valem_para_todo_dialeto_inclusive_sem_dialeto():
    """A tabela e POR DIALETO para leitura e para fonte; o que se aplica e a UNIAO, e isto e medido.

    O motivo esta escrito em `sqlguard.FUNCOES_GERENCIADAS` e tem dois pes no proprio produto:
    `DATABASES["odbc"]` e `DATABASES["firebird"]` tem `"dialeto": None`, e o conector `postgresql`
    alcanca Redshift, Cloud SQL e AlloyDB pelo mesmo protocolo do `pg8000`. Consultar a tabela so
    pela chave do dialeto daria protecao nenhuma aos dois primeiros.

    Prova que a uniao e mesmo a uniao: comparada com `set().union(...)` das proprias chaves, e nao
    com uma lista escrita aqui. Tabela derivada que nunca e comparada com a referencia e guarda que
    mede a si mesma.
    """
    uniao = set()
    for prefixos in sqlguard.FUNCOES_GERENCIADAS.values():
        uniao.update(prefixos)
    assert uniao, "a tabela esvaziou"
    dialetos = {v["dialeto"] for v in DATABASES.values()} | set(sqlguard.FUNCOES_GERENCIADAS)
    assert None in dialetos, "nenhum tipo de DATABASES tem dialeto None; a premissa desta prova caiu"
    for dialeto in dialetos:
        assert set(sqlguard.prefixos_gerenciados(dialeto)) == uniao, dialeto
    assert set(sqlguard.prefixos_gerenciados()) == uniao
    # E a uniao vale na PRATICA, e nao so na funcao: a mesma fuga barra em todos eles.
    for dialeto in dialetos:
        with pytest.raises(UnsafeSQL):
            validate_select("SELECT azure_openai.create_embeddings('d', texto) FROM t", dialeto)


def test_o_nome_qualificado_sobe_a_cadeia_de_pontos_inteira():
    """O mecanismo: `esquema.funcao` recomposto do `exp.Dot` ancestral, que e onde o esquema mora.

    Os quatro casos sao as quatro formas que o sqlglot 30.40.0 entrega, medidas: sem esquema, com
    esquema, com esquema entre aspas (que nao escapa) e com cadeia de tres partes antes do nome.
    Esta prova e do MECANISMO, nao da lista: ela e a que os conectores de BigQuery, Snowflake e
    Databricks vao herdar.
    """
    def qualificado(sql, dialeto="postgres"):
        arvore = sqlglot.parse_one(sql, dialect=dialeto)
        funcoes = [n for n in arvore.walk() if isinstance(n, exp.Func)]
        assert funcoes, sql
        return sqlguard._nome_qualificado(funcoes[0])

    assert qualificado("SELECT invoke('x')") == "invoke"
    assert qualificado("SELECT aws_lambda.invoke('x')") == "aws_lambda.invoke"
    assert qualificado('SELECT "azure_openai"."create_embeddings"(\'d\', t) FROM t') == "azure_openai.create_embeddings"
    assert qualificado("SELECT a.b.c.fn(1)") == "a.b.c.fn"


# ------------------------------------------------------------------------------------------------
# A MARCA `leitura_no_banco` E O AVISO DE TELA QUE DEPENDE DELA
#
# `DATABASES[tipo]["leitura_no_banco"]` diz se a protecao de somente leitura e IMPOSTA PELO BANCO, e
# nao apenas pelo validador. Ela viaja para a tela em `service.py` e o `App.jsx` acende, quando ela e
# falsa, o aviso "use um usuario com permissao apenas de leitura". Marca otimista demais, portanto,
# nao e so prosa errada: ela APAGA um aviso de seguranca.
#
# O ODBC estava marcado como `True` e o mecanismo por tras e `pyodbc.connect(..., readonly=True)`, que
# e sugestao ao driver. O `SECURITY.md` ja dizia o contrario, em "Bancos sem sessao de leitura", entao
# o codigo e o documento discordavam e quem tinha razao era o documento. Esta prova prende os dois um
# ao outro: a marca vem do codigo, o conjunto esperado vem das DUAS frases do `SECURITY.md`, e as duas
# frases tem de PARTICIONAR os tipos. Guarda que le so um dos dois lados mede a si mesma.
# ------------------------------------------------------------------------------------------------

# Nome exibido -> chave de `DATABASES`. So a traducao mora aqui; QUAIS tipos estao de cada lado sai do
# texto do SECURITY.md, que e a referencia independente.
_NOME_NO_SECURITY_MD = {
    "PostgreSQL": "postgresql", "MySQL": "mysql", "MariaDB": "mysql", "SQL Server": "sqlserver",
    "Oracle": "oracle", "Firebird": "firebird", "SQLite": "sqlite", "DuckDB": "duckdb",
    "ODBC": "odbc",
}


def _tipos_citados(frase):
    return {chave for nome, chave in _NOME_NO_SECURITY_MD.items() if nome in frase}


def test_a_marca_de_leitura_no_banco_concorda_com_o_security_md():
    """A marca do codigo e as duas frases do SECURITY.md dizem a mesma coisa, e elas particionam.

    Frase A, em "Controles implementados": quais bancos "também recebem sessão de leitura no próprio
    banco". Frase B, em "Limites conhecidos": em quais "a proteção principal é o validador".

    Motivo esperado, se falhar: alguem mudou a marca de um tipo sem mexer no documento, ou o
    contrario. As duas sao afirmacoes publicas sobre a mesma coisa, e divergir entre elas foi
    exatamente o defeito que esta PR consertou no ODBC.
    """
    texto = Path(__file__).resolve().parent.parent.joinpath("SECURITY.md").read_text(encoding="utf-8")
    frase_a = next(l for l in texto.splitlines() if "sessão de leitura no próprio banco" in l)
    frase_b = next(l for l in texto.splitlines() if "a proteção principal é o validador" in l)
    com_sessao = _tipos_citados(frase_a)
    sem_sessao = _tipos_citados(frase_b)
    assert com_sessao and sem_sessao
    # Particao TOTAL e DISJUNTA dos tipos do produto: tipo que nao aparece em nenhuma das duas frases
    # nao tem afirmacao publica nenhuma, e tipo nas duas tem duas afirmacoes que se contradizem.
    assert com_sessao | sem_sessao == set(DATABASES), (
        f"tipos sem afirmacao no SECURITY.md: {set(DATABASES) - (com_sessao | sem_sessao)}"
    )
    assert not (com_sessao & sem_sessao), f"tipos nas duas frases: {com_sessao & sem_sessao}"
    assert {k for k, v in DATABASES.items() if v["leitura_no_banco"]} == com_sessao
    assert {k for k, v in DATABASES.items() if not v["leitura_no_banco"]} == sem_sessao


def test_o_aviso_de_usuario_so_de_leitura_aparece_para_odbc():
    """O conserto da marca tem de CHEGAR a tela: e o aviso que o usuario ve, nao a marca.

    O `App.jsx` acende o aviso quando `!type.leitura_no_banco`, e quem monta esse campo para a tela e
    `Service.database_types`. Esta prova vai pela porta que a tela usa, e nao pela constante: marca
    certa que nao atravessa a camada nao avisa ninguem.
    """
    tipos = {t["tipo"]: t for t in Service.database_types(None)}
    assert tipos["odbc"]["leitura_no_banco"] is False
    assert tipos["sqlserver"]["leitura_no_banco"] is False
    assert tipos["postgresql"]["leitura_no_banco"] is True
    jsx = Path(__file__).resolve().parent.parent.joinpath("frontend", "src", "App.jsx").read_text(encoding="utf-8")
    assert "!type.leitura_no_banco" in jsx, (
        "a tela deixou de acender o aviso por essa marca; a prova acima perdeu o sentido"
    )


def test_tabela_de_quatro_partes_barra_e_a_de_tres_passa():
    """A marca de servidor externo e `node.this` ser um `exp.Dot`, e NAO `node.catalog` preenchido.

    DIVERGENCIA MEDIDA do quadro que chegou com a tarefa, que dizia "tabela com QUATRO PARTES
    (node.catalog preenchido) barra". Em `tsql`, `banco.esquema.tabela` -- tres partes, rotina em
    SQL Server, Redshift e PostgreSQL -- TAMBEM preenche `catalog`. Barrar por `catalog` barraria
    consulta legitima, que e o risco real desta PR. Com quatro partes, e so com quatro, o sqlglot
    poe um `Dot` no lugar do nome.

    `servidor.banco..tabela`, com o esquema vazio, e forma valida de servidor vinculado e cai na
    mesma marca.
    """
    for dialeto in ("tsql", "postgres", "mysql"):
        quatro = sqlglot.parse_one("SELECT col FROM srv.cat.esq.tab", dialect=dialeto)
        tres = sqlglot.parse_one("SELECT col FROM cat.esq.tab", dialect=dialeto)
        tabela_quatro = next(n for n in quatro.walk() if isinstance(n, exp.Table))
        tabela_tres = next(n for n in tres.walk() if isinstance(n, exp.Table))
        assert isinstance(tabela_quatro.this, exp.Dot), dialeto
        assert not isinstance(tabela_tres.this, exp.Dot), dialeto
        # E o `catalog` NAO separa as duas, que e o achado:
        assert tabela_quatro.catalog and tabela_tres.catalog, dialeto


def test_documentos():
    assert valid_cpf(CPF) and not valid_cpf("111.111.111-11")
    assert valid_cnpj("11.222.333/0001-81") and not valid_cnpj("11.222.333/0001-82")


def test_privacidade_remove_original(base_csv):
    with open_source(base_csv) as source:
        found = {item["coluna"]: item for item in detect_personal(source)}
        assert found["cpf"]["categoria"] == "CPF" and found["email"]["categoria"] == "E-mail"
        assert found["regiao"]["categoria"] is None
        assert all(NOME not in json.dumps(item) and CPF not in json.dumps(item) for item in found.values())
        apply_privacy(source, {"nome": "mascarar", "cpf": "pseudonimizar", "email": "remover"}, "chave")
        columns = [row[0] for row in source.con.execute("DESCRIBE dados").fetchall()]
        assert "email" not in columns
        dump = str(source.con.execute("SELECT * FROM dados").fetchall())
        assert NOME not in dump and CPF not in dump


def test_cofre(tmp_path):
    vault = Vault.create(tmp_path / "c", FRASE_TESTE)
    vault.write_json("analises/a", {"x": NOME})
    raw = (tmp_path / "c" / "cifrado" / "analises" / "a.bin").read_bytes()
    assert NOME.encode() not in raw
    assert Vault.unlock(tmp_path / "c", FRASE_TESTE).read_json("analises/a") == {"x": NOME}
    with pytest.raises(WrongPassword):
        Vault.unlock(tmp_path / "c", "senha-errada-999")


def test_sqlite_somente_leitura(sqlite_db):
    cfg = DatabaseConfig(tipo="sqlite", caminho=str(sqlite_db))
    assert list_tables(cfg) == [{"esquema": None, "tabela": "vendas"}]
    before = sqlite_db.read_bytes()
    with open_database(cfg, table="vendas") as source:
        assert source.con.execute("SELECT count(*), sum(valor) FROM dados").fetchone() == (120, 18150.0)
    assert sqlite_db.read_bytes() == before
    with pytest.raises(UnsafeSQL):
        open_database(cfg, sql="DELETE FROM vendas")


def test_lotes_com_tipos_diferentes(tmp_path, monkeypatch):
    monkeypatch.setattr("safe_analytics.databases.BATCH_SIZE", 2)
    path = tmp_path / "m.sqlite"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE t (a)")
    con.executemany("INSERT INTO t VALUES (?)", [(1,), (2,), ("texto",), (None,), (3.5,)])
    con.commit()
    con.close()
    with open_database(DatabaseConfig(tipo="sqlite", caminho=str(path)), table="t") as source:
        assert source.con.execute("SELECT count(*) FROM dados").fetchone()[0] == 5


def test_motor_temporario_cifrado(base_csv):
    with open_source(base_csv) as source:
        assert source.con.execute("SELECT current_setting('temp_file_encryption')").fetchone()[0] is True


def fonte_sqlite(path):
    return {"tipo": "banco", "tabela": "vendas", "conexao": {"tipo": "sqlite", "caminho": str(path)}}


def test_atualizacao_automatica_detecta_mudanca(tmp_path, sqlite_db):
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE_TESTE)
    doc = service.create("Vendas", fonte_sqlite(sqlite_db), {})
    assert doc["resultado"]["versao"] == 1
    moment = _now() + timedelta(minutes=16)
    assert service.run_due(moment) == 1
    assert service.get(doc["id"])["resultado"]["versao"] == 1
    con = sqlite3.connect(sqlite_db)
    con.execute("INSERT INTO vendas VALUES (999, 'Sul', 100)")
    con.commit()
    con.close()
    assert service.run_due(_now()) == 0
    assert service.run_due(_now() + timedelta(minutes=16)) == 1
    updated = service.get(doc["id"])
    assert updated["resultado"]["versao"] == 2 and updated["resultado"]["perfil"]["linhas"] == 121
    assert service.audit.verify()[0]


def test_senha_do_banco_nunca_e_gravada(tmp_path):
    service = Service(tmp_path / "ws")
    clean, secret = service.split_secret({"tipo": "banco", "conexao": {"tipo": "postgresql", "senha": "SEGREDO_DB"}})
    assert "senha" not in clean["conexao"] and secret == {"senha": "SEGREDO_DB"}


def _png():
    buffer = io.BytesIO()
    image = Image.new("RGB", (120, 60), "#ffffff")
    image.paste((180, 30, 40), (0, 0, 80, 60))
    image.save(buffer, "PNG")
    return base64.b64encode(buffer.getvalue()).decode()


@pytest.fixture
def client(tmp_path):
    service = Service(tmp_path / "pendrive" / "workspace")
    app = create_app(service, "token-unico", 1)
    test = TestClient(app, headers={"origin": "http://testserver"})
    yield test, service
    service.shutdown()


def test_trocar_cliente_limpa_marca_do_cliente_anterior(tmp_path):
    service = Service(tmp_path / "ws")
    service.vault = Vault.create(service.workspace, FRASE_TESTE)
    service.save_identity({"analista": "Analista", "empresa": "Cliente A", "logo": _png()})
    service.save_theme({"referencia": _png(), "modelo_docx": base64.b64encode(b"PK-modelo").decode()})
    assert service.theme()["modelo_docx"]
    service.save_identity({"analista": "Analista", "empresa": "cliente a"})
    assert service.theme()["modelo_docx"]
    service.save_identity({"analista": "Analista", "empresa": "Cliente B", "remover_logo": True})
    theme = service.theme()
    assert theme["cor_primaria"] == "#1c5cab" and theme["modelo_docx"] is None and not service.identity()["logo"]


def test_api_exige_sessao_e_token_unico(client):
    test, _ = client
    assert test.get("/api/estado").status_code == 401
    assert test.get("/entrar?t=errado", follow_redirects=False).status_code == 403
    assert test.get("/entrar?t=token-unico", follow_redirects=False).status_code == 303
    assert test.cookies.get(COOKIE)
    response = test.get("/api/estado")
    assert response.status_code == 200 and "default-src 'none'" in response.headers["content-security-policy"]
    assert test.get("/entrar?t=token-unico", follow_redirects=False).status_code == 403


def test_api_bloqueia_host_e_origem(client):
    test, _ = client
    test.get("/entrar?t=token-unico", follow_redirects=False)
    assert test.get("/api/estado", headers={"host": "malicioso.example"}).status_code == 403
    assert test.post("/api/desbloquear", json={"senha": FRASE_TESTE}, headers={"origin": "http://malicioso.example"}).status_code == 403


def test_janela_de_pastas_exige_sessao_e_devolve_so_o_caminho(client, monkeypatch, tmp_path):
    from safe_analytics import seletor
    test, _ = client
    pedidos = []
    monkeypatch.setattr(seletor, "choose_folder", lambda inicial: pedidos.append(inicial) or str(tmp_path))
    assert test.post("/api/pastas/escolher", json={"inicial": None}).status_code == 401
    test.get("/entrar?t=token-unico", follow_redirects=False)
    assert test.post("/api/pastas/escolher", json={"inicial": "D:\\Relatorios"}).json() == {"pasta": str(tmp_path)}
    monkeypatch.setattr(seletor, "choose_folder", lambda inicial: None)
    assert test.post("/api/pastas/escolher", json={}).json() == {"pasta": None}, "cancelar nao muda a pasta"

    def aberta(inicial):
        raise RuntimeError("A janela de escolha de pasta já está aberta.")
    monkeypatch.setattr(seletor, "choose_folder", aberta)
    resposta = test.post("/api/pastas/escolher", json={})
    assert resposta.status_code == 400 and "já está aberta" in resposta.json()["detail"]
    assert pedidos == ["D:\\Relatorios"]


def test_fluxo_completo_com_relatorios(client, base_csv):
    test, service = client
    test.get("/entrar?t=token-unico", follow_redirects=False)
    assert test.post("/api/desbloquear", json={"senha": FRASE_TESTE}).status_code == 200
    fonte = {"tipo": "arquivo", "caminho": str(base_csv)}
    suggestions = test.post("/api/privacidade", json={"fonte": fonte}).json()
    decisions = {s["coluna"]: s["sugestao"] for s in suggestions if s["categoria"]}
    assert decisions["cpf"] == "pseudonimizar"
    # Mascarado, o CPF sai dos papeis e o painel padrao continua sendo o testado aqui.
    decisions["cpf"] = "mascarar"
    assert test.post("/api/analises", json={"nome": "Teste", "fonte": fonte, "decisoes": decisions}).status_code == 400
    assert test.put("/api/identificacao", json={"dados": {"analista": "", "empresa": "X"}}).status_code == 400
    assert test.put("/api/identificacao", json={"dados": {"analista": "Analista Exemplo", "cargo": "Cientista de dados", "empresa": "Cliente A", "logo": _png()}}).status_code == 200
    assert test.get("/api/estado").json()["identificado"] is True
    created = test.post("/api/analises", json={"nome": "Teste", "fonte": fonte, "decisoes": decisions})
    assert created.status_code == 200
    assert created.json()["identificacao"]["empresa"] == "Cliente A" and created.json()["identificacao"]["logo"]
    test.put("/api/identificacao", json={"dados": {"analista": "Analista Exemplo", "empresa": "Cliente B", "remover_logo": True}})
    assert test.get(f"/api/analises/{created.json()['id']}").json()["identificacao"]["empresa"] == "Cliente A"
    doc = created.json()
    assert "chave_pseudonimo" not in doc and NOME not in created.text and CPF not in created.text
    assert all(not r["erro"] for r in doc["resultado"]["paineis"].values())
    theme = test.put("/api/tema", json={"alteracoes": {"empresa": "Empresa Exemplo", "referencia": _png()}}).json()
    assert theme["cor_primaria"] != "#1c5cab" and not theme["logo"]
    classes = {c["nome"]: c for c in doc["resultado"]["perfil"]["detalhe_colunas"]}
    assert all(classes[n]["classe"] == "protegida" and not classes[n]["problemas"] and not classes[n]["mais_frequentes"] for n in ("nome", "cpf", "email"))
    assert not {"nome", "cpf", "email"} & {o["coluna"] for o in doc["resultado"]["filtros"]}
    invalid = base64.b64encode(b"isto nao e uma imagem").decode()
    assert test.put("/api/tema", json={"alteracoes": {"referencia": invalid}}).status_code == 400
    for formato in ("pdf", "docx"):
        report = test.post(f"/api/analises/{doc['id']}/relatorio", json={"formato": formato})
        assert report.status_code == 200
        with open(report.json()["caminho"], "rb") as handle:
            assert handle.read(4) in (b"%PDF", b"PK\x03\x04")
    panels = doc["paineis"] + [{"titulo": "Por região", "tipo": "tabela", "sql": "SELECT regiao, count(*) n FROM dados GROUP BY 1"}]
    assert test.put(f"/api/analises/{doc['id']}/paineis", json={"paineis": panels}).status_code == 200
    bad = panels + [{"titulo": "x", "tipo": "tabela", "sql": "SELECT * FROM read_csv('x.csv')"}]
    assert test.put(f"/api/analises/{doc['id']}/paineis", json={"paineis": bad}).status_code == 400
    current = test.get(f"/api/analises/{doc['id']}").json()
    filter_column = next(o for o in current["resultado"]["filtros"] if o["coluna"] == "regiao")
    assert filter_column["valores"] == ["Norte", "Sul"]
    sliced = test.post(f"/api/analises/{doc['id']}/filtrar", json={"filtros": {"regiao": "Sul"}}).json()
    assert sliced["p_total"]["linhas"] == [[30]]
    assert test.post(f"/api/analises/{doc['id']}/filtrar", json={"filtros": {"cpf": "x"}}).status_code == 400
    assert test.get("/api/auditoria").json()["integra"] is True
    stored = b"".join(p.read_bytes() for p in (service.workspace / "cifrado").rglob("*.bin"))
    assert NOME.encode() not in stored
    log = (service.workspace / "auditoria.jsonl").read_text(encoding="utf-8")
    assert NOME not in log and CPF not in log
