"""Conectores somente leitura. Todos os drivers rodam sem instalacao na maquina."""

from __future__ import annotations

import hashlib
import shutil
import sqlite3
from dataclasses import dataclass, field, fields
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable

import pyarrow as pa

from .connectors import VIEW_NAME, Source, new_engine
from .sqlguard import validate_select

# tipo -> (dialeto SQL, porta padrao, protecao de leitura aplicada pelo proprio banco)
DATABASES: dict[str, dict[str, Any]] = {
    "postgresql": {"nome": "PostgreSQL", "dialeto": "postgres", "porta": 5432, "leitura_no_banco": True},
    "mysql": {"nome": "MySQL / MariaDB", "dialeto": "mysql", "porta": 3306, "leitura_no_banco": True},
    "sqlserver": {"nome": "SQL Server", "dialeto": "tsql", "porta": 1433, "leitura_no_banco": False},
    "oracle": {"nome": "Oracle", "dialeto": "oracle", "porta": 1521, "leitura_no_banco": True},
    "firebird": {"nome": "Firebird", "dialeto": None, "porta": 3050, "leitura_no_banco": False},
    "sqlite": {"nome": "SQLite", "dialeto": "sqlite", "porta": None, "leitura_no_banco": True},
    "duckdb": {"nome": "DuckDB", "dialeto": "duckdb", "porta": None, "leitura_no_banco": True},
    # `readonly=True` do pyodbc e SUGESTAO AO DRIVER, nao imposicao do banco: o driver pode
    # ignora-la em silencio. Por isso a marca e falsa, e e ela que acende o aviso de tela
    # ("use um usuario com permissao apenas de leitura"). Conferida contra o SECURITY.md em
    # tests/test_plataforma.py::test_a_marca_de_leitura_no_banco_concorda_com_o_security_md.
    "odbc": {"nome": "ODBC (driver já existente)", "dialeto": None, "porta": None, "leitura_no_banco": False},
}
BATCH_SIZE = 50_000

# ------------------------------------------------------------------------------------------------
# POSTURA DO CANAL ATE O BANCO
#
# Ate 0.22 o produto entregava ao driver um BOOLEANO (`tls`) e herdava o padrao de quem recebia. Como
# cada driver tem padrao diferente, uma caixa da tela significava quatro coisas, e NENHUMA delas era
# "criptografar ou nao" -- medido driver a driver, com linha de fonte, na nota de leitura das nuvens
# do passo 3.1 do documento de custo:
#
#   - `pg8000` com `ssl_context=None` faz TLS OPORTUNISTA SEM VERIFICAR e so cai para claro se o
#     servidor recusar: o ramo de SSL entra quando o valor NAO E `False`, e o contexto que ele monta
#     ali tem `check_hostname = False` e `verify_mode = CERT_NONE`. Entao `tls` desmarcado nunca foi
#     "em claro" -- era o canal que um intermediario le.
#   - `pymysql` com `ssl={"ssl": True}` nao verificava NADA: a chave `"ssl"` nao esta na lista que o
#     driver le de um dicionario de `ssl`, entao a CA ficava nula, `hasnoca` virava verdadeiro e o
#     contexto saia com `check_hostname=False` e `verify_mode=CERT_NONE`. E `ssl=None` caia no modo
#     PREFERRED do proprio driver, tambem sem verificar. Marcada ou desmarcada, a caixa nao conferia.
#   - `pymssql` nao recebia parametro de TLS nenhum.
#
# Canal criptografado e NAO AUTENTICADO e o canal que um intermediario le. Por isso a postura passa a
# sair ESCRITA do produto, tipo por tipo, e nenhum caminho herda padrao de driver.
#
# TRES POSTURAS, e elas particionam a tela. A terceira ("exigir sem verificar") e decisao do dono,
# tomada depois da medida: ele escolheu OFERECER a opcao, dita na tela e registrada no dossie, em vez
# de recusa-la. Ela so entra por ESCOLHA DO ANALISTA -- nenhum caminho do produto cai nela sozinho,
# nem como retentativa, nem depois de erro de certificado. Verificacao que falha levanta erro.
# ------------------------------------------------------------------------------------------------
CANAL_VERIFICADO = "exigir_e_verificar"
CANAL_SEM_VERIFICAR = "exigir_sem_verificar"
CANAL_CLARO = "em_claro"
# Quarto valor, e NAO uma quarta postura de tela: e a resposta dos tipos em que a pergunta nao se poe
# (arquivo local) ou em que o canal nasce fora do produto (texto de conexao do driver, cifra de linha
# negociada pelo servidor).
CANAL_NAO_SE_APLICA = "nao_se_aplica"
POSTURAS = (CANAL_VERIFICADO, CANAL_SEM_VERIFICAR, CANAL_CLARO)
POSTURA_PADRAO = CANAL_VERIFICADO

ROTULO_DE_POSTURA = {
    CANAL_VERIFICADO: "Exigir conexão criptografada e conferir o certificado do servidor",
    CANAL_SEM_VERIFICAR: "Exigir conexão criptografada sem conferir o certificado do servidor",
    CANAL_CLARO: "Conexão sem criptografia",
    CANAL_NAO_SE_APLICA: "Não se aplica a este tipo de fonte",
}

# O que o analista PERDE em cada postura fraca, em portugues de gente e sem jargao. Estes textos sao
# renderizados pela tela (`frontend/src/App.jsx`) e conferidos contra o que o produto CUMPRE em
# `tests/test_canal_do_banco.py`: texto de tela que promete diferente do medido e a forma exata do
# defeito que esta PR conserta.
AVISO_DE_POSTURA = {
    CANAL_SEM_VERIFICAR: (
        "Os dados vão embaralhados no caminho, mas o programa não confere quem está do outro lado: "
        "quem estiver no meio do caminho consegue ler o que passa, e não há como saber se o servidor "
        "que respondeu é mesmo o seu."
    ),
    CANAL_CLARO: (
        "Os dados vão sem nenhuma proteção no caminho. Quem tiver acesso à rede entre este computador "
        "e o banco consegue ler o que passa, inclusive a senha."
    ),
}

# tipo -> o que o produto ESCREVE no driver, por postura, e o motivo medido de cada postura ausente.
#
# `aplica` falso NAO e omissao: e afirmacao, com motivo. Em todo tipo que aplica, `posturas` e
# `indisponivel` PARTICIONAM `POSTURAS`, e `tests/test_canal_do_banco.py` cobra a particao total e
# disjunta -- tipo sem afirmacao nenhuma e o buraco que esta serie ja pagou mais de uma vez.
CANAL: dict[str, dict[str, Any]] = {
    "postgresql": {
        "aplica": True, "driver": "pg8000", "parametro": "ssl_context", "porque": "",
        "posturas": {
            CANAL_VERIFICADO: "ssl_context com check_hostname ligado e verify_mode CERT_REQUIRED. A âncora é a loja de certificados do sistema, ou o arquivo de CA informado pelo analista quando a raiz do serviço não está na loja — medido: as raízes do RDS, do Cloud SQL e do Redshift não estão.",
            CANAL_SEM_VERIFICAR: "ssl_context montado pelo produto com check_hostname desligado e verify_mode CERT_NONE. O pg8000 usa o contexto recebido verbatim e levanta erro quando o servidor recusa TLS, então o canal é exigido de fato.",
            CANAL_CLARO: "ssl_context=False, que é o único valor que o pg8000 lê como em claro. None faria TLS oportunista sem verificação.",
        },
        "indisponivel": {},
    },
    "mysql": {
        "aplica": True, "driver": "pymysql", "parametro": "ssl", "porque": "",
        "posturas": {
            CANAL_VERIFICADO: "ssl recebe o SSLContext montado pelo produto, com check_hostname ligado e verify_mode CERT_REQUIRED, e ssl_disabled=False. O pymysql devolve verbatim o contexto quando o parâmetro já é um SSLContext, então nenhum padrão do driver entra no caminho.",
            CANAL_SEM_VERIFICAR: "ssl recebe um SSLContext com check_hostname desligado e verify_mode CERT_NONE. Por ser parâmetro explícito, o pymysql marca a conexão como SSL obrigatório e recusa servidor sem SSL, em vez de cair no modo PREFERRED.",
            CANAL_CLARO: "ssl_disabled=True, que é o único valor que desliga o TLS no pymysql. ssl=None cairia no modo PREFERRED do próprio driver, que criptografa sem verificar quando o servidor aceita.",
        },
        "indisponivel": {},
    },
    "oracle": {
        "aplica": True, "driver": "oracledb", "parametro": "protocol", "porque": "",
        "posturas": {
            CANAL_VERIFICADO: "protocol=tcps, ssl_server_dn_match=True e o SSLContext do produto, com check_hostname ligado e verify_mode CERT_REQUIRED.",
            CANAL_SEM_VERIFICAR: "protocol=tcps com ssl_server_dn_match=False e um SSLContext com verify_mode CERT_NONE: o canal é criptografado e o servidor não é conferido.",
            CANAL_CLARO: "protocol=tcp. O produto deixou de montar o endereço por oracledb.makedsn, que escrevia PROTOCOL=TCP fixo e tornava impossível pedir TLS por parâmetro.",
        },
        "indisponivel": {},
    },
    "sqlserver": {
        "aplica": True, "driver": "pymssql", "parametro": "encryption", "porque": "",
        "posturas": {
            CANAL_SEM_VERIFICAR: "encryption=require, aceito por este wheel do pymssql e validado por ele antes de qualquer conexão.",
            CANAL_CLARO: "encryption=off. Sem o parâmetro, quem decidia era a configuração do FreeTDS embutido no wheel, e o produto não escreve nenhuma.",
        },
        "indisponivel": {
            CANAL_VERIFICADO: "O pymssql não tem parâmetro de certificado: medido na assinatura de pymssql.connect, não existe ca, cafile, ssl, ssl_ca nem trust_server_certificate. As chaves de CA existem só no arquivo de configuração do FreeTDS embutido no wheel, que o produto não escreve. Para conferir o certificado de um SQL Server, use o tipo ODBC com um driver do fabricante.",
        },
    },
    "firebird": {
        "aplica": False, "driver": "firebirdsql", "parametro": "wire_crypt", "posturas": {}, "indisponivel": {},
        "porque": "O firebirdsql não fala TLS: medido, nenhum arquivo do pacote importa o módulo ssl, e connect não tem parâmetro de certificado nenhum. A única proteção de caminho é a cifra de linha do próprio Firebird, com a chave de sessão do SRP, e ela é NEGOCIADA: o driver cifra quando o servidor oferece o plugin e segue em claro, sem erro, quando não oferece. Nenhuma das três posturas pode ser cumprida por parâmetro, então o produto escreve wire_crypt=True para não herdar o padrão e declara que o canal não é autenticado.",
    },
    "sqlite": {
        "aplica": False, "driver": "sqlite3", "parametro": None, "posturas": {}, "indisponivel": {},
        "porque": "Arquivo no disco deste computador: não há canal de rede entre o programa e os dados.",
    },
    "duckdb": {
        "aplica": False, "driver": "duckdb", "parametro": None, "posturas": {}, "indisponivel": {},
        "porque": "Arquivo no disco deste computador: não há canal de rede entre o programa e os dados.",
    },
    "odbc": {
        "aplica": False, "driver": "pyodbc", "parametro": None, "posturas": {}, "indisponivel": {},
        "porque": "O canal nasce do texto de conexão do driver, escrito pelo analista, e o produto não acrescenta parâmetro de TLS nenhum a ele. Quem decide é o driver instalado: o ODBC Driver 18 for SQL Server, por exemplo, já exige criptografia e confere o certificado por padrão.",
    },
}


def posturas_de(tipo: str) -> tuple[str, ...]:
    """As posturas que o produto SABE CUMPRIR neste tipo, na ordem da mais forte para a mais fraca."""
    disponivel = CANAL[tipo]["posturas"]
    return tuple(postura for postura in POSTURAS if postura in disponivel)


class PosturaIndisponivel(ValueError):
    """A postura pedida nao existe neste tipo de banco, e a mensagem diz o que escolher.

    TEM CLASSE PROPRIA porque a mensagem dela precisa CHEGAR INTEIRA ao analista. O repasse de erro
    do servidor corta `ValueError` generico em 90 caracteres -- e com razao, porque mensagem de
    motor pode citar dado --, e o motivo medido desta classe tem varias centenas. Escrever motivo
    medido e troca-lo por "dados invalidos" na porta e a mesma classe de defeito que esta PR
    conserta, so que no texto: o produto sabe e nao diz.

    O texto dela NAO carrega dado nenhum: ele e montado so da tabela `CANAL` e dos rotulos do
    produto. Por isso o repasse pode ser inteiro, e e por isso que ele e seguro.
    """


def _frase_de_postura_indisponivel(tipo: str, postura: str) -> str:
    """O que aconteceu E o que escolher, nessa ordem, porque e nessa ordem que o analista precisa.

    Quem le isto e, tipicamente, alguem cuja fonte GRAVADA parou de abrir: ela foi salva antes de a
    postura existir, cai no padrao (o mais forte) e o tipo dela nao sabe cumprir esse padrao. Dizer
    so "nao e possivel" deixa essa pessoa sem saida -- a fonte para de abrir, para de gerar dossie, e
    a mensagem nao diz o que fazer.
    """
    disponiveis = ", ".join(f"«{ROTULO_DE_POSTURA[item]}»" for item in posturas_de(tipo))
    return (
        f"Esta fonte precisa que você escolha como a conexão com o {DATABASES[tipo]['nome']} deve ser "
        f"feita. A opção «{ROTULO_DE_POSTURA[postura]}» não existe neste tipo de banco: "
        f"{CANAL[tipo]['indisponivel'][postura]} "
        f"Escolha uma destas e abra a fonte de novo: {disponiveis}."
    )


def normalizar_postura(tipo: str, canal: Any) -> str:
    """A postura escolhida, ou erro NOMEANDO o motivo. NUNCA rebaixa para uma postura mais fraca.

    Este e o portao do ponto 1 da decisao do dono: nenhum caminho do produto escolhe "sem verificar"
    sozinho. Postura que o tipo nao sabe cumprir levanta erro com o motivo medido -- escolher a
    proxima da lista seria reabrir, pela porta da frente, o defeito que esta PR conserta.
    """
    if not CANAL[tipo]["aplica"]:
        return CANAL_NAO_SE_APLICA
    postura = canal or POSTURA_PADRAO
    if postura not in POSTURAS:
        raise ValueError("Postura de conexão inválida.")
    if postura in CANAL[tipo]["indisponivel"]:
        raise PosturaIndisponivel(_frase_de_postura_indisponivel(tipo, postura))
    return postura


@dataclass
class DatabaseConfig:
    tipo: str
    host: str = "localhost"
    porta: int | None = None
    banco: str = ""
    usuario: str = ""
    senha: str = field(default="", repr=False)
    caminho: str = ""
    odbc: str = field(default="", repr=False)
    # A postura do canal, ESCRITA, no lugar do booleano `tls` que existia aqui ate 0.22. O booleano
    # nao sobrevive renomeado: ele significava quatro coisas diferentes, nenhuma delas verificada.
    canal: str = POSTURA_PADRAO
    # Caminho de um arquivo de CA em PEM no disco do analista, como o programa ja faz com base de
    # dados local. Vazio usa a loja do sistema. Serve aos servicos cuja raiz nao esta na loja.
    ca: str = ""

    def __post_init__(self) -> None:
        if self.tipo not in DATABASES:
            raise ValueError("Tipo de banco nao suportado.")
        self.porta = int(self.porta or DATABASES[self.tipo]["porta"] or 0) or None
        self.canal = normalizar_postura(self.tipo, self.canal)


# Os campos que viajam na `conexao` de uma fonte, DERIVADOS da dataclass em vez de listados a mao:
# lista a mao descarta em silencio o campo novo, e foi assim que `ca` quase nao chegou ao driver.
CAMPOS_SECRETOS = ("senha", "odbc")
CAMPOS_DE_CONEXAO = tuple(f.name for f in fields(DatabaseConfig) if f.name not in CAMPOS_SECRETOS)


def config_de(conexao: dict, secret: dict | None = None) -> DatabaseConfig:
    """A configuracao a partir da `conexao` gravada na fonte. Campo desconhecido e descartado."""
    values = {k: v for k, v in (conexao or {}).items() if k in CAMPOS_DE_CONEXAO}
    return DatabaseConfig(**values, **(secret or {}))


def arquivo_de_ca(cfg: DatabaseConfig) -> str | None:
    """O caminho do arquivo de CA, conferido no disco, ou None para usar a loja do sistema.

    Arquivo informado e ausente levanta erro: silenciar aqui cairia na loja do sistema e daria uma
    conexao que o analista acredita ancorada no certificado dele e nao esta.
    """
    if not (cfg.ca or "").strip():
        return None
    caminho = Path(cfg.ca.strip())
    if not caminho.is_file():
        raise ValueError("Arquivo de certificado da autoridade (CA) não encontrado.")
    return str(caminho)


def _contexto(cfg: DatabaseConfig):
    """O SSLContext que o produto entrega ao driver. Montado aqui, nunca herdado."""
    import ssl
    if cfg.canal == CANAL_VERIFICADO:
        contexto = ssl.create_default_context(cafile=arquivo_de_ca(cfg))
        contexto.check_hostname = True
        contexto.verify_mode = ssl.CERT_REQUIRED
        return contexto
    contexto = ssl.create_default_context()
    # A ORDEM IMPORTA: o Python recusa `verify_mode = CERT_NONE` enquanto `check_hostname` estiver
    # ligado, e a excecao sairia como erro de conexao sem nome.
    contexto.check_hostname = False
    contexto.verify_mode = ssl.CERT_NONE
    return contexto


def argumentos_de_conexao(cfg: DatabaseConfig) -> dict[str, Any]:
    """Os argumentos de CANAL que vao ao driver, por tipo e postura.

    Funcao PURA no que importa para a prova: nao abre rede, nao conecta e nao consulta o servidor --
    so le, do disco do analista, o arquivo de CA quando a postura o exige. E por aqui que a prova
    mede o canal sem servidor: ela pega estes argumentos e os passa pela RESOLUCAO DO PROPRIO
    DRIVER, e afirma os campos do contexto que sai de la. Caso que afirmasse "o produto passou
    ssl_ca" mediria intencao.
    """
    if cfg.tipo == "postgresql":
        return {"ssl_context": False if cfg.canal == CANAL_CLARO else _contexto(cfg)}
    if cfg.tipo == "mysql":
        if cfg.canal == CANAL_CLARO:
            return {"ssl": None, "ssl_disabled": True}
        return {"ssl": _contexto(cfg), "ssl_disabled": False}
    if cfg.tipo == "sqlserver":
        return {"encryption": "off" if cfg.canal == CANAL_CLARO else "require"}
    if cfg.tipo == "oracle":
        if cfg.canal == CANAL_CLARO:
            return {"protocol": "tcp", "ssl_server_dn_match": False}
        return {"protocol": "tcps", "ssl_server_dn_match": cfg.canal == CANAL_VERIFICADO, "ssl_context": _contexto(cfg)}
    if cfg.tipo == "firebird":
        # Escrito, e nao herdado -- mas a cifra continua sendo negociada com o servidor, e e por isso
        # que o Firebird nao oferece postura nenhuma na tela. Ver `CANAL["firebird"]["porque"]`.
        return {"wire_crypt": True}
    return {}


def registro_do_canal(cfg: DatabaseConfig) -> dict[str, Any]:
    """O que o DOSSIE guarda do canal: postura, se o certificado foi conferido, e qual a âncora.

    FORMA, NUNCA VALOR: nada de endereco, de nome de maquina nem do caminho do arquivo de CA -- so se
    havia um. E o registro sai de TODA conexao, inclusive das verificadas: registro que so aparece no
    caso ruim e sinalizador, nao e registro. O que vale e a particao.
    """
    verificado = cfg.canal == CANAL_VERIFICADO
    # So o CODIGO fica gravado, nunca o rotulo: o rotulo e exibicao e e derivado no documento por
    # `ROTULO_DE_POSTURA`. Irmao `*_texto` dentro do dossie entraria no payload do selo e mudaria o
    # `sha256` a que a revisao do auditor se prende (ver `service.SUFIXO_DO_TEXTO`).
    return {
        "postura": cfg.canal,
        "verificado": verificado,
        "governado_pelo_produto": bool(CANAL[cfg.tipo]["aplica"]),
        # Le o campo, e NAO o disco: o registro e da FORMA declarada, e `lineage` roda antes de
        # qualquer conexao -- tocar o disco aqui faria a geracao do dossie morrer por arquivo movido,
        # num sitio que nao e o da conexao.
        "ancora": ("arquivo de CA informado pelo analista" if (cfg.ca or "").strip() else "loja de certificados do sistema") if verificado else "",
        "observacao": CANAL[cfg.tipo]["porque"] or CANAL[cfg.tipo]["posturas"][cfg.canal],
    }


def connect(cfg: DatabaseConfig):
    canal = argumentos_de_conexao(cfg)
    if cfg.tipo == "sqlite":
        return sqlite3.connect(f"{Path(cfg.caminho).resolve(strict=True).as_uri()}?mode=ro", uri=True)
    if cfg.tipo == "duckdb":
        import duckdb
        return duckdb.connect(str(Path(cfg.caminho).resolve(strict=True)), read_only=True)
    if cfg.tipo == "postgresql":
        import pg8000.dbapi
        con = pg8000.dbapi.connect(user=cfg.usuario, password=cfg.senha, host=cfg.host, port=cfg.porta, database=cfg.banco, timeout=30, **canal)
        cursor = con.cursor()
        cursor.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        con.commit()
        return con
    if cfg.tipo == "mysql":
        import pymysql
        con = pymysql.connect(host=cfg.host, port=cfg.porta, user=cfg.usuario, password=cfg.senha, database=cfg.banco, charset="utf8mb4", cursorclass=pymysql.cursors.SSCursor, connect_timeout=30, **canal)
        with con.cursor() as cursor:
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
        return con
    if cfg.tipo == "sqlserver":
        import pymssql
        return pymssql.connect(server=cfg.host, port=str(cfg.porta), user=cfg.usuario, password=cfg.senha, database=cfg.banco, login_timeout=30, charset="UTF-8", **canal)
    if cfg.tipo == "oracle":
        import oracledb
        # Sem `makedsn`: ele escreve PROTOCOL=TCP fixo no endereco (medido), e endereco em claro
        # vence qualquer parametro de TLS passado ao lado.
        con = oracledb.connect(user=cfg.usuario, password=cfg.senha, host=cfg.host, port=cfg.porta, service_name=cfg.banco, **canal)
        con.cursor().execute("SET TRANSACTION READ ONLY")
        return con
    if cfg.tipo == "firebird":
        import firebirdsql
        return firebirdsql.connect(host=cfg.host, port=cfg.porta, database=cfg.banco, user=cfg.usuario, password=cfg.senha, timeout=30, **canal)
    import pyodbc
    return pyodbc.connect(cfg.odbc, readonly=True, timeout=30)


_LIST_SQL = {
    "postgresql": "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1,2",
    "mysql": "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema = DATABASE() ORDER BY 1,2",
    "sqlserver": "SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1,2",
    "oracle": "SELECT owner, table_name FROM all_tables WHERE owner = USER ORDER BY 1,2",
    "firebird": "SELECT CAST(NULL AS VARCHAR(1)), TRIM(rdb$relation_name) FROM rdb$relations WHERE COALESCE(rdb$system_flag,0)=0 ORDER BY 2",
    "sqlite": "SELECT NULL, name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY 2",
    "duckdb": "SELECT table_schema, table_name FROM information_schema.tables ORDER BY 1,2",
}


def list_tables(cfg: DatabaseConfig) -> list[dict]:
    con = connect(cfg)
    try:
        cursor = con.cursor()
        if cfg.tipo == "odbc":
            rows = [(r.table_schem, r.table_name) for r in cursor.tables(tableType="TABLE,VIEW")]
        else:
            cursor.execute(_LIST_SQL[cfg.tipo])
            rows = cursor.fetchall()
        return [{"esquema": schema, "tabela": name} for schema, name in rows]
    finally:
        con.close()


def quote_table(tipo: str, schema: str | None, table: str) -> str:
    if tipo == "mysql":
        quote = lambda v: "`" + v.replace("`", "``") + "`"
    elif tipo == "sqlserver":
        quote = lambda v: "[" + v.replace("]", "]]") + "]"
    else:
        quote = lambda v: '"' + v.replace('"', '""') + '"'
    return f"{quote(schema)}.{quote(table)}" if schema else quote(table)


def _normalize(value: Any) -> Any:
    if isinstance(value, (bytes, bytearray, memoryview)):
        return None
    if isinstance(value, timedelta):
        return value.total_seconds()
    return value


def _column(values: list) -> pa.Array:
    clean = [_normalize(v) for v in values]
    sample = next((v for v in clean if v is not None), None)
    try:
        if isinstance(sample, Decimal):
            return pa.array(clean, pa.decimal128(38, 10))
        if sample is None:
            return pa.array(clean, pa.string())
        if isinstance(sample, (bool, int, float, str, date, datetime, time)):
            return pa.array(clean)
    except (pa.ArrowInvalid, pa.ArrowTypeError, OverflowError):
        pass
    return pa.array([None if v is None else str(v) for v in clean], pa.string())


def _unique(names: Iterable[str]) -> list[str]:
    seen: dict[str, int] = {}
    result = []
    for name in names:
        key = str(name).strip()
        seen[key.lower()] = seen.get(key.lower(), 0) + 1
        result.append(key if seen[key.lower()] == 1 else f"{key}_{seen[key.lower()]}")
    return result


def _insert_batch(engine, names: list[str], rows: list, created: bool) -> None:
    columns = list(zip(*rows))
    batch = pa.table([_column(list(values)) for values in columns], names=names)
    engine.register("_lote", batch)
    try:
        if not created:
            engine.execute(f"CREATE TABLE {VIEW_NAME} AS SELECT * FROM _lote")
            return
        quoted = [ '"' + n.replace('"', '""') + '"' for n in names]
        current = {row[0]: row[1] for row in engine.execute(f"DESCRIBE {VIEW_NAME}").fetchall()}
        incoming = {row[0]: row[1] for row in engine.execute("DESCRIBE _lote").fetchall()}
        for name, column in zip(names, quoted):
            if current[name] != incoming[name] and incoming[name] != "VARCHAR" and current[name] == "VARCHAR":
                continue
            if current[name] != incoming[name]:
                try:
                    engine.execute(f"SELECT TRY_CAST({column} AS {current[name]}) FROM _lote LIMIT 0")
                    bad = engine.execute(f"SELECT count(*) FROM _lote WHERE {column} IS NOT NULL AND TRY_CAST({column} AS {current[name]}) IS NULL").fetchone()[0]
                except Exception:
                    bad = 1
                if bad:
                    engine.execute(f"ALTER TABLE {VIEW_NAME} ALTER COLUMN {column} TYPE VARCHAR")
        engine.execute(f"INSERT INTO {VIEW_NAME} BY NAME SELECT * FROM _lote")
    finally:
        engine.unregister("_lote")


def open_database(cfg: DatabaseConfig, table: str | None = None, schema: str | None = None, sql: str | None = None, memory_limit: str | None = None) -> Source:
    """Copia a consulta para o motor isolado, sem escrever nada no banco de origem."""
    if bool(table) == bool(sql):
        raise ValueError("Informe uma tabela ou uma consulta.")
    dialect = DATABASES[cfg.tipo]["dialeto"]
    query = validate_select(sql, dialect) if sql else f"SELECT * FROM {quote_table(cfg.tipo, schema, table)}"

    engine, temp_dir = new_engine(None, memory_limit)
    remote = None
    try:
        remote = connect(cfg)
        cursor = remote.cursor()
        cursor.execute(query)
        names = _unique(d[0] for d in cursor.description)
        created = False
        while rows := cursor.fetchmany(BATCH_SIZE):
            _insert_batch(engine, names, [tuple(r) for r in rows], created)
            created = True
        if not created:
            typed = ", ".join('"' + n.replace('"', '""') + '" VARCHAR' for n in names)
            engine.execute(f"CREATE TABLE {VIEW_NAME} ({typed})")
        engine.execute("SET lock_configuration=true")
        return Source(None, data_fingerprint(engine), engine, temp_dir)
    except Exception:
        engine.close()
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise
    finally:
        if remote is not None:
            try:
                remote.rollback()
            except Exception:
                pass
            remote.close()


def data_fingerprint(engine) -> str:
    """Resume o conteudo em um hash que muda quando os dados mudam."""
    columns = [row[0] for row in engine.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    parts = [str(engine.execute(f"SELECT count(*) FROM {VIEW_NAME}").fetchone()[0])]
    for name in columns:
        quoted = '"' + name.replace('"', '""') + '"'
        parts.append(name)
        parts.append(str(engine.execute(f"SELECT sum(hash({quoted})::HUGEINT) FROM {VIEW_NAME}").fetchone()[0]))
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
