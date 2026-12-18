"""A POSTURA DO CANAL ATE O BANCO, medida no contexto EFETIVO e nunca na intencao.

POR QUE ESTE ARQUIVO EXISTE. Ate 0.22 o produto entregava ao driver um BOOLEANO (`tls`) e herdava o
padrao de quem recebia. Como cada driver tem padrao diferente, uma caixa da tela significava quatro
coisas, e nenhuma delas era "criptografar ou nao":

  - PostgreSQL com a caixa desmarcada mandava `ssl_context=None`, e o `pg8000` le `None` como TLS
    OPORTUNISTA SEM VERIFICAR -- so cai para claro se o servidor recusar. "Em claro" para o `pg8000`
    e `False`, e so `False`.
  - MySQL com a caixa marcada mandava `ssl={"ssl": True}`, e a chave `"ssl"` nao esta na lista que o
    driver le de um dicionario de `ssl`: o contexto saia com `check_hostname=False` e
    `verify_mode=CERT_NONE`. Com a caixa desmarcada, `ssl=None` caia no modo PREFERRED. Nos DOIS
    estados, zero verificacao.
  - SQL Server nao recebia parametro de TLS nenhum.

Canal criptografado e NAO AUTENTICADO e o canal que um intermediario le.

O QUE CADA CASO AQUI MEDE, e por que nao e intencao. Caso que afirmasse "o produto passou `ssl_ca`"
mediria o que o produto QUIS. O que vale e o que o DRIVER RESOLVEU, e cada caso chega la por uma de
duas portas, nunca por leitura de parametro:

  1. HANDSHAKE DE VERDADE, para o `pg8000`: um servidor PostgreSQL falso sobe em `127.0.0.1`, com
     certificado assinado por uma autoridade gerada na hora em pasta temporaria, responde ao
     `SSLRequest` e fecha TLS de verdade. O caso afirma o `check_hostname` e o `verify_mode` do
     contexto DO SOCKET QUE VOLTOU, e se o certificado do par chegou. Nada de ler o que foi passado.
  2. RESOLUCAO DO PROPRIO DRIVER, para os demais: o `pymysql` monta o contexto em
     `Connection.__init__` e o usa verbatim em `wrap_socket`, entao `defer_connect=True` entrega o
     MESMO objeto que iria ao socket; o `oracledb` resolve os parametros em `ConnectParams`, que e o
     que a camada fina le; o `pymssql` VALIDA o valor de `encryption` antes de qualquer conexao.

O QUE ESTA PROVA TOCA DE INTERNO DE DRIVER, dito de proposito porque tem custo (a lista completa, com
o que acontece quando cada driver subir de versao, esta em `test_o_instrumento_nao_passa_vazio`):
`pg8000.core._make_socket`, `pymysql.connections.Connection(defer_connect=True)` com os atributos
`ssl`, `_ssl_required` e `ctx`, `oracledb.ConnectParams`, e a validacao de `encryption` do `pymssql`.
Cada um desses e afirmado COMO EXISTINDO, com mensagem propria, antes de ser usado: driver que renomeia
o seu tem de deixar este arquivo VERMELHO, nunca verde sobre conjunto vazio nem PULADO.

NENHUM CAMINHO REAL, NENHUM NOME DE MAQUINA. Todo certificado deste arquivo nasce em `tmp_path` e
morre com o caso. `.pem` esta na lista de extensoes que o portao de commit barra, e e assim que deve
ficar.
"""

from __future__ import annotations

import ast
import datetime as dt
import importlib
import inspect
import ipaddress
import re
import socket
import ssl
import subprocess
import threading
from pathlib import Path

import pytest

from safe_analytics import databases
from safe_analytics.databases import (PosturaIndisponivel, _frase_de_postura_indisponivel,
                                      CAMPOS_DE_CONEXAO, CAMPOS_SECRETOS, CANAL, CANAL_CLARO,
                                      CANAL_NAO_SE_APLICA, CANAL_SEM_VERIFICAR, CANAL_VERIFICADO,
                                      DATABASES, POSTURA_PADRAO, POSTURAS, ROTULO_DE_POSTURA,
                                      AVISO_DE_POSTURA, DatabaseConfig, argumentos_de_conexao,
                                      config_de, normalizar_postura, posturas_de, registro_do_canal)

RAIZ = Path(__file__).resolve().parents[1]
ESTE_ARQUIVO = Path(__file__).resolve()

# ------------------------------------------------------------------------------------------------
# A MATRIZ TIPO x POSTURA. Nenhuma celula vazia, e celula que so se mede com servidor real fica
# DECLARADA com o que a mediria.
#
# A completude NAO sai desta tabela: ela sai do produto do conjunto `DATABASES` pelo conjunto
# `POSTURAS`, e `test_a_matriz_cobre_todo_tipo_por_toda_postura` compara os dois. Tabela derivada do
# fonte e nunca comparada com a referencia mede a si mesma.
#
# E o rotulo "medido" tem de ser VERDADEIRO: o nome do caso e resolvido por `ast` dentro deste
# arquivo, entao celula que diz "medido aqui" e aponta para um caso que nao existe reprova.
# ------------------------------------------------------------------------------------------------
MEDIDO = "medido"
DECLARADO = "declarado"

MATRIZ: dict[tuple[str, str], tuple[str, str]] = {
    # PostgreSQL: handshake de verdade, as tres posturas.
    ("postgresql", CANAL_VERIFICADO): (MEDIDO, "test_postgresql_verificado_fecha_e_confere_cadeia_e_nome"),
    ("postgresql", CANAL_SEM_VERIFICAR): (MEDIDO, "test_postgresql_sem_verificar_cifra_de_verdade_e_nao_confere"),
    ("postgresql", CANAL_CLARO): (MEDIDO, "test_postgresql_em_claro_nao_pede_tls_nem_contra_servidor_que_aceita"),
    # MySQL: o contexto que o proprio driver resolve e entrega ao `wrap_socket`.
    ("mysql", CANAL_VERIFICADO): (MEDIDO, "test_mysql_verificado_resolve_contexto_que_confere"),
    ("mysql", CANAL_SEM_VERIFICAR): (MEDIDO, "test_mysql_sem_verificar_exige_ssl_e_nao_confere"),
    ("mysql", CANAL_CLARO): (MEDIDO, "test_mysql_em_claro_desliga_o_ssl_no_driver"),
    # Oracle: a resolucao de `ConnectParams`, que e o que a camada fina le.
    ("oracle", CANAL_VERIFICADO): (MEDIDO, "test_oracle_verificado_pede_tcps_e_confere_o_nome"),
    ("oracle", CANAL_SEM_VERIFICAR): (MEDIDO, "test_oracle_sem_verificar_pede_tcps_e_nao_confere"),
    ("oracle", CANAL_CLARO): (MEDIDO, "test_oracle_em_claro_pede_tcp"),
    # SQL Server: a validacao do proprio `pymssql`, e a ausencia MEDIDA do parametro de certificado.
    ("sqlserver", CANAL_VERIFICADO): (MEDIDO, "test_sqlserver_nao_oferece_verificacao_e_diz_por_que"),
    ("sqlserver", CANAL_SEM_VERIFICAR): (MEDIDO, "test_sqlserver_pede_criptografia_por_parametro_que_o_driver_valida"),
    ("sqlserver", CANAL_CLARO): (MEDIDO, "test_sqlserver_pede_criptografia_por_parametro_que_o_driver_valida"),
    # Firebird: o driver nao fala TLS. Medido pela ausencia do modulo `ssl` no pacote inteiro.
    ("firebird", CANAL_VERIFICADO): (MEDIDO, "test_firebird_nao_tem_tls_nenhum_e_o_produto_escreve_a_cifra_de_linha"),
    ("firebird", CANAL_SEM_VERIFICAR): (MEDIDO, "test_firebird_nao_tem_tls_nenhum_e_o_produto_escreve_a_cifra_de_linha"),
    ("firebird", CANAL_CLARO): (MEDIDO, "test_firebird_nao_tem_tls_nenhum_e_o_produto_escreve_a_cifra_de_linha"),
    # Arquivo local: nao ha canal, e a postura diz isso em vez de omitir.
    ("sqlite", CANAL_VERIFICADO): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("sqlite", CANAL_SEM_VERIFICAR): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("sqlite", CANAL_CLARO): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("duckdb", CANAL_VERIFICADO): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("duckdb", CANAL_SEM_VERIFICAR): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("duckdb", CANAL_CLARO): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    # ODBC: o canal nasce no texto de conexao, e o produto nao escreve parametro de TLS nenhum.
    ("odbc", CANAL_VERIFICADO): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("odbc", CANAL_SEM_VERIFICAR): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
    ("odbc", CANAL_CLARO): (MEDIDO, "test_tipo_sem_canal_declara_que_nao_se_aplica"),
}

# O que FALTA medir em cada tipo, e exatamente a medida que faltaria. Vai para a PR 1.4, a da conta
# real. Celula sem medida que nao diz o que a mediria e celula vazia com outra roupa.
PARA_SERVIDOR_REAL: dict[str, str] = {
    "mysql": "Aperto de mao contra um servidor MySQL de verdade: o caso de hoje mede o contexto que o "
             "proprio driver resolve e entrega ao `wrap_socket`, nao o socket depois de embrulhado. "
             "O que mediria: conectar e ler `Connection._secure` e o `getpeercert()` do socket.",
    "oracle": "Aperto de mao contra um Oracle com TCPS: o caso de hoje mede a resolucao de "
              "`ConnectParams`. O que mediria: conectar por `tcps` e ler a cadeia que o servidor manda.",
    "sqlserver": "Se `encryption='require'` fecha de fato contra um servidor: o wheel traz OpenSSL "
                 "estaticamente ligado (medido na nota de leitura), entao o que resta e o servidor. O que "
                 "mediria: conectar a uma instancia e ler o estado de criptografia da sessao no proprio banco.",
    "firebird": "Se o servidor oferece o plugin de cifra de linha: isso e negociado, e so um servidor "
                "diz. O que mediria: conectar e ler `fb_info_wire_crypt` da conexao.",
    "postgresql": "", "sqlite": "", "duckdb": "", "odbc": "",
}


# ------------------------------------------------------------------------------------------------
# Instrumento: autoridade e servidor TLS de mentira, gerados na hora, em pasta temporaria.
# ------------------------------------------------------------------------------------------------
def _chave_privada():
    from cryptography.hazmat.primitives.asymmetric import rsa
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _autoridade(pasta: Path, nome: str):
    """Uma raiz autoassinada e o arquivo PEM dela, como o analista informaria na tela."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.x509.oid import NameOID
    chave = _chave_privada()
    assunto = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, nome)])
    agora = dt.datetime.now(dt.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(assunto).issuer_name(assunto)
            .public_key(chave.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(agora - dt.timedelta(days=1)).not_valid_after(agora + dt.timedelta(days=2))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(chave, hashes.SHA256()))
    destino = pasta / f"{nome}.pem"
    destino.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return chave, cert, destino


def _certificado_de_servidor(pasta: Path, ca_chave, ca_cert, nome: str, para_este_endereco: bool):
    """Certificado de servidor assinado pela autoridade. `para_este_endereco` decide o SAN.

    Com `False` a CADEIA fecha e o NOME nao: e assim que se separa "confere a cadeia" de "confere o
    nome do servidor", que sao duas afirmacoes diferentes e a segunda e a que costuma faltar.
    """
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.x509.oid import NameOID
    chave = _chave_privada()
    agora = dt.datetime.now(dt.timezone.utc)
    alternativos = ([x509.DNSName("localhost"), x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
                    if para_este_endereco else [x509.DNSName("outro-servidor.invalid")])
    cert = (x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, nome)]))
            .issuer_name(ca_cert.subject).public_key(chave.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(agora - dt.timedelta(days=1)).not_valid_after(agora + dt.timedelta(days=2))
            .add_extension(x509.SubjectAlternativeName(alternativos), critical=False)
            .sign(ca_chave, hashes.SHA256()))
    pem = pasta / f"{nome}-cert.pem"
    pem.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    key = pasta / f"{nome}-chave.pem"
    key.write_bytes(chave.private_bytes(serialization.Encoding.PEM,
                                        serialization.PrivateFormat.TraditionalOpenSSL,
                                        serialization.NoEncryption()))
    return pem, key


class ServidorPostgresFalso:
    """Fala o preambulo de TLS do protocolo PostgreSQL e nada mais. Nao e banco; e so o canal.

    Guarda os BYTES que recebeu antes de qualquer resposta: e por eles que se prova que a postura
    "em claro" nao chegou a PEDIR TLS -- e nao apenas que pediu para nao haver.
    """

    def __init__(self, cert: Path | None, chave: Path | None, aceita_ssl: bool = True):
        self.cert, self.chave, self.aceita_ssl = cert, chave, aceita_ssl
        self.recebido = b""
        self.falha = None

    def __enter__(self):
        self.escuta = socket.socket()
        self.escuta.bind(("127.0.0.1", 0))
        self.escuta.listen(1)
        self.porta = self.escuta.getsockname()[1]
        self.thread = threading.Thread(target=self._servir, daemon=True)
        self.thread.start()
        return self

    def _servir(self) -> None:
        try:
            con, _origem = self.escuta.accept()
            con.settimeout(15)
            self.recebido = con.recv(8)
            if not self.aceita_ssl:
                con.sendall(b"N")
                con.close()
                return
            con.sendall(b"S")
            contexto = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            contexto.load_cert_chain(str(self.cert), str(self.chave))
            cifrado = contexto.wrap_socket(con, server_side=True)
            cifrado.recv(1)
            cifrado.close()
        except Exception as erro:  # quem afirma e o lado cliente; aqui so se registra
            self.falha = erro

    def __exit__(self, *_lixo) -> None:
        try:
            self.escuta.close()
        except OSError:
            pass
        self.thread.join(timeout=10)


def _canal_efetivo_do_postgres(cfg: DatabaseConfig, servidor: ServidorPostgresFalso) -> dict:
    """Passa os argumentos do produto pela MONTAGEM DE SOCKET do proprio `pg8000` e mede o que voltou.

    `pg8000.core._make_socket` e o sitio em que o driver decide o canal: ele manda o `SSLRequest`,
    le a resposta e embrulha o socket com o contexto. O que este ajudante devolve e lido do socket
    DEPOIS disso, e nao dos argumentos antes.
    """
    import pg8000.core
    assert hasattr(pg8000.core, "_make_socket"), (
        "o `pg8000` renomeou `core._make_socket`: a prova de canal desta PR perdeu o sitio em que o "
        "driver decide o TLS, e NAO pode passar vazia -- refaca o ajudante contra o sitio novo"
    )
    argumentos = argumentos_de_conexao(cfg)
    assert set(argumentos) == {"ssl_context"}, f"o produto mudou os argumentos de canal do PostgreSQL: {sorted(argumentos)}"
    sock, _amarra = pg8000.core._make_socket(
        unix_sock=None, orig_sock=None, host="127.0.0.1", port=servidor.porta, timeout=15,
        source_address=None, tcp_keepalive=True, orig_ssl_context=argumentos["ssl_context"])
    try:
        cifrado = isinstance(sock, ssl.SSLSocket)
        return {
            "cifrado": cifrado,
            "check_hostname": sock.context.check_hostname if cifrado else None,
            "verify_mode": sock.context.verify_mode if cifrado else None,
            "certificado_do_par": bool(sock.getpeercert()) if cifrado else None,
            "pediu_tls": servidor.recebido != b"",
        }
    finally:
        sock.close()


@pytest.fixture
def autoridades(tmp_path):
    """Duas autoridades e tres certificados de servidor, todos nascidos nesta pasta temporaria."""
    chave_boa, cert_boa, pem_boa = _autoridade(tmp_path, "autoridade-do-analista")
    _chave_outra, _cert_outra, pem_outra = _autoridade(tmp_path, "autoridade-de-outro")
    certo = _certificado_de_servidor(tmp_path, chave_boa, cert_boa, "servidor-certo", para_este_endereco=True)
    nome_errado = _certificado_de_servidor(tmp_path, chave_boa, cert_boa, "servidor-de-outro-nome", para_este_endereco=False)
    return {"ca": pem_boa, "ca_de_outro": pem_outra, "certo": certo, "nome_errado": nome_errado}


# ------------------------------------------------------------------------------------------------
# PostgreSQL: handshake de verdade, as tres posturas
# ------------------------------------------------------------------------------------------------
def test_postgresql_verificado_fecha_e_confere_cadeia_e_nome(autoridades):
    """A postura padrao fecha TLS com `check_hostname` e `CERT_REQUIRED`, medidos NO SOCKET.

    Motivo esperado, se falhar: alguem afrouxou o contexto que o produto monta, ou o `pg8000` deixou
    de usar o contexto recebido verbatim. Nos dois casos o canal passa a ser criptografado e NAO
    autenticado, que e o canal que um intermediario le.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_VERIFICADO, ca=str(autoridades["ca"]))
    with ServidorPostgresFalso(*autoridades["certo"]) as servidor:
        medido = _canal_efetivo_do_postgres(cfg, servidor)
    assert medido == {"cifrado": True, "check_hostname": True, "verify_mode": ssl.CERT_REQUIRED,
                      "certificado_do_par": True, "pediu_tls": True}


def test_postgresql_verificado_levanta_erro_quando_a_cadeia_nao_fecha(autoridades):
    """CA QUE NAO CORRESPONDE: o produto LEVANTA ERRO. Nao rebaixa a postura, nao tenta de novo.

    ESTE E O CASO MAIS IMPORTANTE DO LOTE, e e o ponto 1 da decisao do dono. O defeito de hoje e
    exatamente um rebaixamento silencioso: `ssl_context=None` fazia o `pg8000` cifrar sem verificar e
    seguir em frente. A unica resposta aceitavel a uma verificacao que falha e o erro.

    Motivo esperado, se falhar: alguem pos retentativa, `try/except` em volta do erro de certificado,
    ou qualquer caminho que escolha "sem verificar" sem o analista. Nada disso se conserta
    afrouxando o caso.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_VERIFICADO,
                         ca=str(autoridades["ca_de_outro"]))
    with ServidorPostgresFalso(*autoridades["certo"]) as servidor:
        with pytest.raises(ssl.SSLCertVerificationError) as erro:
            _canal_efetivo_do_postgres(cfg, servidor)
    assert "CERTIFICATE_VERIFY_FAILED" in str(erro.value)


def test_postgresql_verificado_levanta_erro_quando_o_nome_do_servidor_nao_bate(autoridades):
    """CADEIA que fecha e NOME que nao bate tambem levanta erro: sao duas conferencias, nao uma.

    Motivo esperado, se falhar: alguem desligou `check_hostname` achando que a cadeia basta. Cadeia
    valida de OUTRO servidor e justamente o que um intermediario com um certificado qualquer da mesma
    autoridade apresenta.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_VERIFICADO, ca=str(autoridades["ca"]))
    with ServidorPostgresFalso(*autoridades["nome_errado"]) as servidor:
        with pytest.raises(ssl.SSLCertVerificationError) as erro:
            _canal_efetivo_do_postgres(cfg, servidor)
    assert "Hostname mismatch" in str(erro.value) or "IP address mismatch" in str(erro.value)


def test_postgresql_sem_verificar_cifra_de_verdade_e_nao_confere(autoridades):
    """A postura do meio CIFRA DE VERDADE -- a armadilha simetrica seria construi-la como "sem TLS".

    Ponto 2 da decisao do dono. O socket que volta E um `SSLSocket`, o `verify_mode` e `CERT_NONE` e
    o certificado do par nao chega -- as tres coisas ao mesmo tempo, que e o que distingue esta
    postura tanto da verificada quanto da em claro.

    Motivo esperado, se falhar: alguem construiu "sem verificar" como "sem TLS", ou ligou de volta a
    verificacao e a postura virou um apelido da primeira.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_SEM_VERIFICAR)
    with ServidorPostgresFalso(*autoridades["certo"]) as servidor:
        medido = _canal_efetivo_do_postgres(cfg, servidor)
    assert medido == {"cifrado": True, "check_hostname": False, "verify_mode": ssl.CERT_NONE,
                      "certificado_do_par": False, "pediu_tls": True}


def test_postgresql_sem_verificar_levanta_erro_quando_o_servidor_recusa_tls(autoridades):
    """"Exigir sem verificar" EXIGE: servidor que recusa TLS da erro, nao conexao em claro.

    Motivo esperado, se falhar: alguem voltou a mandar `None` em vez de um contexto proprio. Com
    `None` o `pg8000` cai em claro quando o servidor recusa, e a postura passa a prometer criptografia
    que nao aconteceu.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_SEM_VERIFICAR)
    with ServidorPostgresFalso(None, None, aceita_ssl=False) as servidor:
        with pytest.raises(Exception) as erro:
            _canal_efetivo_do_postgres(cfg, servidor)
    assert "SSL" in str(erro.value)


def test_postgresql_em_claro_nao_pede_tls_nem_contra_servidor_que_aceita(autoridades):
    """"Em claro" e em claro DE VERDADE: o servidor nao recebe byte nenhum de `SSLRequest`.

    O servidor deste caso ACEITARIA TLS -- responderia `S` e fecharia o aperto de mao. O produto nao
    pergunta. E a diferenca entre "nao houve TLS" e "pediu para nao haver": com `ssl_context=None`,
    que era o que a caixa desmarcada mandava, teria havido TLS sem verificacao nenhuma.

    Motivo esperado, se falhar: alguem trocou `False` por `None` no caminho de "em claro". Sao
    valores diferentes para o `pg8000`, e o `None` e o defeito original desta PR.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_CLARO)
    with ServidorPostgresFalso(*autoridades["certo"]) as servidor:
        medido = _canal_efetivo_do_postgres(cfg, servidor)
    assert medido == {"cifrado": False, "check_hostname": None, "verify_mode": None,
                      "certificado_do_par": None, "pediu_tls": False}


# ------------------------------------------------------------------------------------------------
# MySQL: o contexto que o PROPRIO driver resolve e entrega ao `wrap_socket`
# ------------------------------------------------------------------------------------------------
def _resolucao_do_pymysql(cfg: DatabaseConfig) -> dict:
    """O que o `pymysql` resolveu dos argumentos do produto, sem conectar.

    `defer_connect=True` faz o `Connection.__init__` rodar inteiro e parar antes do socket. O
    contexto que ele deixa em `ctx` e o MESMO objeto que `_request_authentication` passa para
    `wrap_socket`, e `_ssl_required` e o que decide se um servidor sem SSL e recusado ou aceito.
    """
    import pymysql
    argumentos = argumentos_de_conexao(cfg)
    assert set(argumentos) == {"ssl", "ssl_disabled"}, f"o produto mudou os argumentos de canal do MySQL: {sorted(argumentos)}"
    con = pymysql.connections.Connection(host="127.0.0.1", user="u", defer_connect=True, **argumentos)
    for atributo in ("ssl", "_ssl_required"):
        assert hasattr(con, atributo), (
            f"o `pymysql` deixou de expor `{atributo}` em `Connection`: a prova de canal desta PR perdeu "
            "a resolucao do driver e NAO pode passar vazia -- refaca contra a forma nova"
        )
    contexto = getattr(con, "ctx", None)
    return {
        "ssl_ligado": bool(con.ssl),
        "ssl_obrigatorio": bool(con._ssl_required),
        "check_hostname": contexto.check_hostname if contexto is not None else None,
        "verify_mode": contexto.verify_mode if contexto is not None else None,
    }


def test_mysql_verificado_resolve_contexto_que_confere(autoridades):
    """O contexto que o `pymysql` entrega ao socket confere cadeia E nome, e o SSL e obrigatorio.

    Motivo esperado, se falhar: o produto voltou a mandar um dicionario em vez de um `SSLContext`
    pronto. Com dicionario, a verificacao depende de `hasnoca` do proprio driver, e foi exatamente
    por ai que `ssl={"ssl": True}` passava sem conferir nada.
    """
    cfg = DatabaseConfig(tipo="mysql", host="127.0.0.1", canal=CANAL_VERIFICADO, ca=str(autoridades["ca"]))
    assert _resolucao_do_pymysql(cfg) == {"ssl_ligado": True, "ssl_obrigatorio": True,
                                          "check_hostname": True, "verify_mode": ssl.CERT_REQUIRED}


def test_mysql_verificado_carrega_a_autoridade_do_analista_e_nao_a_loja(autoridades):
    """Com arquivo de CA informado, a ancora e ELE: a raiz da loja do sistema nao entra no contexto.

    E a diferenca que importa para RDS, Cloud SQL e Redshift, cujas raizes nao estao na loja desta
    maquina (medido na nota de leitura). Contexto que carregasse a loja junto aceitaria qualquer
    servidor publico, e a conexao pareceria ancorada no certificado do analista sem estar.

    Motivo esperado, se falhar: alguem chamou `load_default_certs()` ou `load_verify_locations` por
    cima do `cafile`.
    """
    cfg = DatabaseConfig(tipo="mysql", host="127.0.0.1", canal=CANAL_VERIFICADO, ca=str(autoridades["ca"]))
    contexto = argumentos_de_conexao(cfg)["ssl"]
    raizes = {item["subject"][0][0][1] for item in contexto.get_ca_certs()}
    assert raizes == {"autoridade-do-analista"}, f"o contexto carregou outras raizes: {sorted(raizes)}"


def test_mysql_sem_verificar_exige_ssl_e_nao_confere():
    """Cifra e exige, sem conferir: `_ssl_required` verdadeiro com `CERT_NONE`.

    Esse par e o que separa esta postura do modo PREFERRED do driver, em que `_ssl_required` e falso e
    o canal cai em claro sem erro. Era nele que a caixa desmarcada caia.

    Motivo esperado, se falhar: o produto voltou a mandar `ssl=None`, e o driver escolheu por ele.
    """
    cfg = DatabaseConfig(tipo="mysql", host="127.0.0.1", canal=CANAL_SEM_VERIFICAR)
    assert _resolucao_do_pymysql(cfg) == {"ssl_ligado": True, "ssl_obrigatorio": True,
                                          "check_hostname": False, "verify_mode": ssl.CERT_NONE}


def test_mysql_em_claro_desliga_o_ssl_no_driver():
    """"Em claro" desliga o SSL no driver, e nao apenas deixa de pedi-lo.

    Com `ssl_ligado` falso o `pymysql` nem acrescenta a marca de SSL ao aperto de mao, entao nao ha
    canal cifrado para o servidor oferecer. `ssl=None` sozinho cairia em PREFERRED e cifraria.

    Motivo esperado, se falhar: alguem tirou `ssl_disabled=True` do caminho de "em claro".
    """
    cfg = DatabaseConfig(tipo="mysql", host="127.0.0.1", canal=CANAL_CLARO)
    assert _resolucao_do_pymysql(cfg) == {"ssl_ligado": False, "ssl_obrigatorio": False,
                                          "check_hostname": None, "verify_mode": None}


# ------------------------------------------------------------------------------------------------
# Oracle: a resolucao de `ConnectParams`
# ------------------------------------------------------------------------------------------------
def _resolucao_do_oracledb(cfg: DatabaseConfig) -> dict:
    """O que o `oracledb` resolveu: protocolo, conferencia de nome, e se o contexto e o do produto."""
    import oracledb
    assert hasattr(oracledb, "ConnectParams"), (
        "o `oracledb` renomeou `ConnectParams`: a prova de canal desta PR perdeu a resolucao do driver "
        "e NAO pode passar vazia -- refaca contra a forma nova"
    )
    argumentos = argumentos_de_conexao(cfg)
    params = oracledb.ConnectParams(host="127.0.0.1", port=1521, service_name="b", **argumentos)
    return {
        "protocolo": params.protocol,
        "confere_o_nome": params.ssl_server_dn_match,
        "contexto_e_o_do_produto": params.ssl_context is argumentos.get("ssl_context"),
        "verify_mode": argumentos["ssl_context"].verify_mode if "ssl_context" in argumentos else None,
        "no_endereco": "PROTOCOL=tcps" in params.get_connect_string(),
    }


def test_oracle_verificado_pede_tcps_e_confere_o_nome(autoridades):
    """`tcps` no endereco, `ssl_server_dn_match` ligado e `CERT_REQUIRED` no contexto do produto.

    O produto deixou de montar o endereco por `oracledb.makedsn`, que escrevia `PROTOCOL=TCP` FIXO
    (medido): endereco em claro vence qualquer parametro de TLS passado ao lado, entao pedir TLS era
    impossivel enquanto o endereco viesse de la.

    Motivo esperado, se falhar: alguem voltou a montar o endereco por `makedsn`.
    """
    cfg = DatabaseConfig(tipo="oracle", host="127.0.0.1", canal=CANAL_VERIFICADO, ca=str(autoridades["ca"]))
    assert _resolucao_do_oracledb(cfg) == {"protocolo": "tcps", "confere_o_nome": True,
                                           "contexto_e_o_do_produto": True,
                                           "verify_mode": ssl.CERT_REQUIRED, "no_endereco": True}


def test_oracle_sem_verificar_pede_tcps_e_nao_confere():
    """`tcps` com `ssl_server_dn_match` desligado e `CERT_NONE`: cifra e nao confere."""
    cfg = DatabaseConfig(tipo="oracle", host="127.0.0.1", canal=CANAL_SEM_VERIFICAR)
    assert _resolucao_do_oracledb(cfg) == {"protocolo": "tcps", "confere_o_nome": False,
                                           "contexto_e_o_do_produto": True,
                                           "verify_mode": ssl.CERT_NONE, "no_endereco": True}


def test_oracle_em_claro_pede_tcp():
    """`tcp` no endereco e contexto nenhum: nao ha canal cifrado para negociar."""
    cfg = DatabaseConfig(tipo="oracle", host="127.0.0.1", canal=CANAL_CLARO)
    assert _resolucao_do_oracledb(cfg) == {"protocolo": "tcp", "confere_o_nome": False,
                                           "contexto_e_o_do_produto": True, "verify_mode": None,
                                           "no_endereco": False}


# ------------------------------------------------------------------------------------------------
# SQL Server: a validacao do proprio `pymssql`, e a ausencia MEDIDA do parametro de certificado
# ------------------------------------------------------------------------------------------------
_CERTIFICADO_NO_PYMSSQL = ("ca", "cafile", "ssl", "ssl_ca", "sslmode", "trust_server_certificate",
                           "verify", "tls")


def test_sqlserver_nao_oferece_verificacao_e_diz_por_que():
    """A postura verificada NAO EXISTE neste tipo, e escolhe-la levanta erro NOMEANDO o motivo.

    A ausencia e MEDIDA, nao suposta: a assinatura de `pymssql.connect` nao tem parametro nenhum de
    certificado. E a resposta do produto a uma postura que ele nao sabe cumprir e o erro -- cair para
    a proxima da lista seria o produto escolhendo "sem verificar" sozinho, que e o ponto 1 da decisao
    do dono e o defeito que esta PR conserta.

    Motivo esperado, se falhar: ou o `pymssql` ganhou parametro de certificado -- e ai a postura passa
    a ser possivel e a tabela do produto tem de mudar com uma medida junto --, ou alguem fez o produto
    rebaixar a postura em silencio.
    """
    import pymssql
    parametros = set(inspect.signature(pymssql.connect).parameters)
    assert "encryption" in parametros, (
        "o `pymssql` nao tem mais `encryption`: o produto nao tem como pedir criptografia a ele, e "
        "esta prova NAO pode passar vazia"
    )
    assert not parametros & set(_CERTIFICADO_NO_PYMSSQL), (
        f"o `pymssql` ganhou parametro de certificado ({sorted(parametros & set(_CERTIFICADO_NO_PYMSSQL))}): "
        "a postura verificada passou a ser possivel em SQL Server e a tabela `CANAL` precisa dizer isso"
    )
    assert CANAL_VERIFICADO in CANAL["sqlserver"]["indisponivel"]
    with pytest.raises(ValueError) as erro:
        DatabaseConfig(tipo="sqlserver", host="127.0.0.1", canal=CANAL_VERIFICADO)
    assert "pymssql" in str(erro.value)
    # E o padrao tambem levanta: nao ha caminho em que o tipo caia calado numa postura mais fraca.
    with pytest.raises(ValueError):
        DatabaseConfig(tipo="sqlserver", host="127.0.0.1")


def test_sqlserver_pede_criptografia_por_parametro_que_o_driver_valida():
    """`encryption=require` e `encryption=off`, e os dois sao validados PELO PROPRIO `pymssql`.

    A validacao e local: o driver recusa valor fora da lista dele antes de qualquer conexao, entao da
    para medir sem servidor que o valor que o produto escreve e um valor que o driver entende. O que
    continua sem medida e se o aperto de mao fecha -- e PR 1.4, com conta real.

    Motivo esperado, se falhar: o produto escreveu um valor que este wheel nao aceita, ou parou de
    escrever o parametro e voltou a herdar a configuracao do FreeTDS embutido.
    """
    import pymssql
    escrito = {postura: argumentos_de_conexao(DatabaseConfig(tipo="sqlserver", host="127.0.0.1", canal=postura))
               for postura in (CANAL_SEM_VERIFICAR, CANAL_CLARO)}
    assert escrito == {CANAL_SEM_VERIFICAR: {"encryption": "require"}, CANAL_CLARO: {"encryption": "off"}}
    # O instrumento: o driver recusa valor invalido com a lista dele na mensagem, e e dessa lista que
    # sai o conjunto aceito. Lista derivada do driver, nao escrita aqui.
    with pytest.raises(ValueError) as erro:
        pymssql.connect(server="127.0.0.1", encryption="valor-que-nao-existe")
    aceitos = set(re.findall(r"'([a-z]+)'", str(erro.value)))
    assert {"require", "off"} <= aceitos, f"o `pymssql` mudou os valores de `encryption`: {sorted(aceitos)}"


# ------------------------------------------------------------------------------------------------
# Firebird e os tipos sem canal
# ------------------------------------------------------------------------------------------------
def test_firebird_nao_tem_tls_nenhum_e_o_produto_escreve_a_cifra_de_linha():
    """O `firebirdsql` NAO FALA TLS, e a medida e a ausencia do modulo `ssl` no pacote inteiro.

    Por isso o Firebird nao oferece postura nenhuma na tela: nenhuma das tres pode ser cumprida por
    parametro. A unica protecao de caminho e a cifra de linha do proprio Firebird, que o SERVIDOR
    negocia e que segue em claro, sem erro, quando o servidor nao a oferece. O produto escreve
    `wire_crypt=True` para nao herdar o padrao, e declara que o canal nao e autenticado.

    Motivo esperado, se falhar: ou o `firebirdsql` ganhou TLS -- e ai o Firebird sai desta classe e
    passa a ter postura, com medida junto --, ou alguem prometeu, na tabela `CANAL`, verificacao que
    o driver nao tem.
    """
    import firebirdsql
    pasta = Path(firebirdsql.__file__).resolve().parent
    # RECURSIVO, e isso e conserto medido: esta varredura dizia "o pacote inteiro" e lia so a RAIZ
    # (`glob`), deixando de fora o subpacote de assincronia. A auditoria varreu recursivo e achou
    # limpo, entao nao havia defeito de comportamento -- havia DECLARACAO ACIMA DA MEDIDA, que e a
    # classe mais repetida desta serie. Entre encolher a frase e alargar a varredura, alarguei a
    # varredura: a frase e a que o produto precisa que seja verdade.
    arquivos = sorted(pasta.rglob("*.py"))
    assert len(arquivos) >= 5, f"nao achei o fonte do `firebirdsql` para varrer: {len(arquivos)} arquivos"
    # E a varredura TEM de alcancar mais que a raiz: subpacote que nasca depois nao pode ficar fora
    # sem ninguem notar. Medido neste ambiente: o pacote tem subpasta com fonte dentro.
    assert any(arquivo.parent != pasta for arquivo in arquivos), (
        "a varredura do `firebirdsql` nao alcancou nenhum subpacote; ou o pacote ficou plano, e ai "
        "esta afirmacao envelheceu, ou a varredura voltou a ler so a raiz"
    )
    com_ssl = [a.name for a in arquivos if re.search(r"^\s*import ssl\b|^\s*from ssl import", a.read_text(encoding="utf-8", errors="replace"), re.M)]
    assert not com_ssl, (
        f"o `firebirdsql` passou a importar o modulo `ssl` ({com_ssl}): ele pode ter ganhado TLS, e a "
        "declaracao de `CANAL['firebird']` precisa ser remedida"
    )
    parametros = set(inspect.signature(firebirdsql.connect).parameters)
    assert "wire_crypt" in parametros, "o `firebirdsql` nao tem mais `wire_crypt`: a declaracao precisa ser remedida"
    assert not parametros & set(_CERTIFICADO_NO_PYMSSQL) - {"ssl"}, f"o `firebirdsql` ganhou parametro de certificado: {sorted(parametros)}"
    assert CANAL["firebird"]["aplica"] is False and CANAL["firebird"]["porque"]
    for postura in POSTURAS:
        cfg = DatabaseConfig(tipo="firebird", host="127.0.0.1", canal=postura)
        assert cfg.canal == CANAL_NAO_SE_APLICA
        assert argumentos_de_conexao(cfg) == {"wire_crypt": True}
        assert registro_do_canal(cfg)["verificado"] is False


@pytest.mark.parametrize("tipo", [t for t in DATABASES if not CANAL[t]["aplica"] and t != "firebird"])
@pytest.mark.parametrize("postura", POSTURAS)
def test_tipo_sem_canal_declara_que_nao_se_aplica(tipo, postura, tmp_path):
    """Tipo sem canal responde `nao_se_aplica` A QUALQUER postura, e com motivo escrito.

    Nao e omissao: SQLite e DuckDB leem arquivo deste computador, e no ODBC o canal nasce do texto de
    conexao do analista. O produto nao escreve parametro de TLS nenhum nestes tres, e o dossie diz
    isso em vez de calar.

    Motivo esperado, se falhar: alguem passou a escrever parametro de canal num tipo que nao o tem, ou
    tirou o motivo da tabela e deixou a celula muda.
    """
    cfg = DatabaseConfig(tipo=tipo, host="127.0.0.1", caminho=str(tmp_path / "base"), odbc="x", canal=postura)
    assert cfg.canal == CANAL_NAO_SE_APLICA
    assert argumentos_de_conexao(cfg) == {}
    assert CANAL[tipo]["porque"], f"o tipo {tipo} nao aplica postura e nao diz por que"
    registro = registro_do_canal(cfg)
    assert registro["verificado"] is False and registro["governado_pelo_produto"] is False
    assert registro["observacao"] == CANAL[tipo]["porque"]


# ------------------------------------------------------------------------------------------------
# A matriz, a particao e a nao-vacuidade do instrumento
# ------------------------------------------------------------------------------------------------
def _casos_deste_arquivo() -> set[str]:
    """Os nomes de caso definidos NESTE arquivo, derivados por `ast` e nao listados a mao."""
    arvore = ast.parse(ESTE_ARQUIVO.read_text(encoding="utf-8"))
    return {no.name for no in arvore.body if isinstance(no, ast.FunctionDef) and no.name.startswith("test_")}


def test_a_matriz_cobre_todo_tipo_por_toda_postura():
    """A matriz e TIPO x POSTURA, total e sem celula vazia -- e a completude NAO sai dela mesma.

    O conjunto esperado e o PRODUTO CARTESIANO de `DATABASES` por `POSTURAS`, que e a referencia
    externa: tipo novo no produto, ou postura nova, deixa este caso vermelho nomeando a celula que
    falta. Guarda derivada da propria tabela mediria a si mesma.

    E o rotulo "medido" tem de ser VERDADEIRO: o nome do caso de cada celula medida e resolvido por
    `ast` contra as funcoes deste arquivo. Celula que se declara medida e aponta para caso inexistente
    reprova -- cobertura em granularidade de rotulo mente, cobertura por caso nomeado nao.
    """
    esperado = {(tipo, postura) for tipo in DATABASES for postura in POSTURAS}
    assert set(MATRIZ) == esperado, (
        f"celulas faltando: {sorted(esperado - set(MATRIZ))}; celulas a mais: {sorted(set(MATRIZ) - esperado)}"
    )
    casos = _casos_deste_arquivo()
    assert len(casos) >= 15, f"o instrumento encolheu: {len(casos)} casos neste arquivo"
    for celula, (classe, referencia) in MATRIZ.items():
        assert classe in (MEDIDO, DECLARADO), f"{celula}: classe desconhecida {classe!r}"
        if classe == MEDIDO:
            assert referencia in casos, f"{celula} diz medida pelo caso {referencia!r}, que nao existe neste arquivo"
        else:
            assert len(referencia) > 40, f"{celula} e declarada sem dizer o que a mediria"


def test_o_que_falta_medir_esta_escrito_tipo_por_tipo():
    """O que NAO foi medido tambem particiona: todo tipo tem entrada, vazia so quando nada falta.

    Celula sem medida que nao diz o que a mediria e celula vazia com outra roupa. Os quatro tipos com
    texto aqui sao a lista de perguntas da PR 1.4, a da conta real.

    Motivo esperado, se falhar: tipo novo no produto sem uma linha dizendo o que falta medir nele.
    """
    assert set(PARA_SERVIDOR_REAL) == set(DATABASES), (
        f"tipos sem linha de pendencia: {sorted(set(DATABASES) - set(PARA_SERVIDOR_REAL))}"
    )
    pendentes = {tipo for tipo, texto in PARA_SERVIDOR_REAL.items() if texto}
    assert pendentes == {"mysql", "oracle", "sqlserver", "firebird"}, f"mudou o que falta medir: {sorted(pendentes)}"
    for tipo in pendentes:
        assert "mediria" in PARA_SERVIDOR_REAL[tipo], f"a pendencia de {tipo} nao diz qual medida a resolve"


def test_o_instrumento_nao_passa_vazio():
    """Se a resolucao de um driver sumir ou mudar de nome, esta prova fica VERMELHA, nunca verde.

    O custo de acoplar prova a interno de driver e este, e ele esta dito de proposito. Os quatro
    internos tocados, e o que acontece quando o driver subir de versao:

      - `pg8000.core._make_socket`: se sumir, `_canal_efetivo_do_postgres` reprova com mensagem
        propria e os seis casos de PostgreSQL ficam vermelhos. O conserto e refazer o ajudante contra
        o sitio novo, nunca apagar os casos.
      - `pymysql.connections.Connection(defer_connect=True)` com `ssl`, `_ssl_required` e `ctx`: se
        um deles sumir, `_resolucao_do_pymysql` reprova nomeando o atributo.
      - `oracledb.ConnectParams`: se sumir, `_resolucao_do_oracledb` reprova nomeando a classe.
      - a validacao de `encryption` do `pymssql`: o caso de SQL Server deriva do proprio driver a
        lista de valores aceitos; se o driver parar de validar, a `ValueError` nao acontece e o caso
        fica vermelho.

    Este caso e o controle positivo dos quatro: ele afirma que cada sitio EXISTE hoje. Sem ele,
    "nenhum caso falhou" seria indistinguivel de "o instrumento nao le nada".

    Motivo esperado, se falhar: subida de versao de driver. E achado, e se reporta -- nao se ajusta a
    tabela do produto para bater com o driver novo sem medir de novo.
    """
    import oracledb
    import pg8000.core
    import pymssql
    import pymysql
    assert callable(getattr(pg8000.core, "_make_socket", None))
    assert "defer_connect" in inspect.signature(pymysql.connections.Connection.__init__).parameters
    assert callable(getattr(oracledb, "ConnectParams", None))
    assert "encryption" in inspect.signature(pymssql.connect).parameters


def test_a_tabela_de_canal_particiona_as_posturas_em_todo_tipo():
    """Em todo tipo que aplica, o que o produto CUMPRE e o que ele RECUSA particionam as tres posturas.

    Total e disjunta: postura sem entrada nenhuma nao tem afirmacao, e postura nas duas tem duas que
    se contradizem. E toda postura recusada tem de trazer o motivo MEDIDO, nao a palavra "nao".

    Motivo esperado, se falhar: alguem acrescentou postura ou tipo e deixou uma celula muda.
    """
    assert set(CANAL) == set(DATABASES), f"tipos sem declaracao de canal: {sorted(set(DATABASES) - set(CANAL))}"
    for tipo, entrada in CANAL.items():
        cumpre, recusa = set(entrada["posturas"]), set(entrada["indisponivel"])
        assert not cumpre & recusa, f"{tipo}: posturas em dois lados: {sorted(cumpre & recusa)}"
        if entrada["aplica"]:
            assert cumpre | recusa == set(POSTURAS), f"{tipo}: posturas sem afirmacao: {sorted(set(POSTURAS) - cumpre - recusa)}"
            assert not entrada["porque"], f"{tipo} aplica postura e nao deveria ter motivo geral"
            assert CANAL_CLARO in cumpre, f"{tipo}: todo tipo com canal tem de saber ficar em claro"
            for postura, motivo in entrada["indisponivel"].items():
                assert len(motivo) > 80, f"{tipo}/{postura}: recusa sem motivo medido"
            for postura, faz in entrada["posturas"].items():
                assert len(faz) > 40, f"{tipo}/{postura}: sem dizer o que o produto escreve"
        else:
            assert not cumpre and not recusa, f"{tipo} nao aplica postura e mesmo assim declara alguma"
            assert len(entrada["porque"]) > 60, f"{tipo} nao aplica postura e nao diz por que"
        assert posturas_de(tipo) == tuple(p for p in POSTURAS if p in cumpre)


def test_a_postura_padrao_e_a_mais_forte_e_nenhum_caminho_a_rebaixa():
    """O padrao e "exigir e verificar", e nenhuma entrada do produto cai numa postura mais fraca.

    Esta e a forma TABULAR do ponto 1: valor vazio, ausente ou desconhecido ou vira o padrao mais
    forte, ou levanta erro. Nunca vira a proxima postura da lista.

    Motivo esperado, se falhar: alguem pos um `or` que escolhe a postura disponivel mais proxima.
    """
    assert POSTURA_PADRAO == CANAL_VERIFICADO
    for entrada in ("", None, 0, False):
        assert normalizar_postura("postgresql", entrada) == CANAL_VERIFICADO
        with pytest.raises(ValueError):
            normalizar_postura("sqlserver", entrada)
    for invalido in ("tls", "sim", "preferir", True, "EXIGIR_E_VERIFICAR"):  # flag-morta-de-proposito
        with pytest.raises(ValueError):
            normalizar_postura("postgresql", invalido)


def test_a_flag_antiga_de_tls_nao_sobrevive_em_lugar_nenhum():
    """O booleano `tls` nao existe mais em arquivo versionado nenhum -- nem como campo, nem na tela.

    A varredura e sobre a arvore VERSIONADA inteira, e nao so sobre o `databases.py`: conserto que
    arrumou a copia citada e deixou as irmas ja voltou como achado nesta serie. Mencao em PROSA
    (comentario que explica por que o booleano saiu) e permitida e necessaria; o que reprova e o
    booleano vivo -- campo, chave de dicionario, atributo ou propriedade de estado da tela.

    Motivo esperado, se falhar: alguem reintroduziu a flag, ou um arquivo novo nasceu com ela.
    """
    saida = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True)
    versionados = [RAIZ / nome for nome in saida.stdout.splitlines() if nome]
    assert len(versionados) > 100, f"a varredura leu {len(versionados)} arquivos versionados; algo esta errado"
    # Forma VIVA da flag, e nao a palavra: `tls` como campo, chave, atributo ou argumento.
    vivo = re.compile(r"""(?<![\w.])tls\s*(?::\s*bool|=\s*(?:True|False|false|true)|\s*\)|,)|["']tls["']\s*[:,]|\.tls\b""")  # flag-morta-de-proposito
    # A VIRGULA da alternativa de chave entrou por MEDIDA do controle positivo la embaixo: a forma que
    # a tela tinha de verdade era um `set` com a chave entre aspas e VIRGULA depois, e a primeira
    # versao deste padrao -- que exigia dois-pontos -- NAO a enxergava. Guarda que nao pega a forma
    # que existia no dia anterior nao e guarda, e foi o CONTROLE que disse isso, nao a leitura do padrao.
    #
    # A LINHA QUE DEFINE O PADRAO E PERMITIDA, e ela precisa disso porque o padrao CASA CONSIGO
    # MESMO: a ultima alternativa dele contem, como TEXTO, um ponto seguido de `tls`.
    #
    # MEDIDO, e e achado do proprio instrumento: esta guarda passou VERDE na primeira execucao local
    # e reprovou no primeiro CI. O motivo nao foi o CI ser diferente -- foi que, na hora da execucao
    # local, o arquivo ainda nao estava versionado e `git ls-files` nao o enxergava. Guarda que varre
    # o versionado e roda antes de o proprio arquivo ser versionado mede um universo sem ela dentro.
    #
    # O permitido e POR LINHA MARCADA, e so neste arquivo -- nao do arquivo inteiro: `tls` vivo em
    # qualquer linha SEM a marca, aqui ou em qualquer outro arquivo, continua reprovando. Permitido
    # largo demais e falha aberta, que e pior que guarda ausente.
    #
    # SAO CINCO, e cada uma carrega a forma morta por um motivo diferente: a definicao do padrao (ele
    # casa consigo mesmo), o controle positivo (que precisa conter o que mede), a lista de entradas
    # invalidas de `normalizar_postura` (em que a palavra antiga e justamente o que tem de ser
    # recusado) e as DUAS cenas da configuracao gravada na forma anterior, que precisam alimentar o
    # produto com a chave morta para provar que ele a DESCARTA em vez de honra-la. A contagem exata e
    # o que impede a marca de virar seis sem ninguem notar.
    #
    # As duas ultimas entraram NESTA RODADA, e entraram PELA GUARDA: o caso da forma anterior nasceu
    # alimentando o produto com a chave morta sem marca nenhuma, e esta guarda o reprovou -- com razao.
    # A marca e a saida honesta; montar a chave por concatenacao, para a guarda nao enxerga-la, seria
    # dobrar a guarda em vez de usa-la, e a guarda esta certa.
    #
    # E a guarda cobrou DUAS vezes: a primeira versao deste proprio comentario citava a forma viva como
    # exemplo, sem marca, e reprovou tambem. Por isso aqui se fala da "chave morta" e nunca se a
    # escreve -- comentario que exemplifica o proibido e mais uma ocorrencia do proibido.
    MARCA = "# flag-morta-de-proposito"
    marcadas = {numero for numero, linha in enumerate(ESTE_ARQUIVO.read_text(encoding="utf-8").splitlines(), 1)
                if linha.rstrip().endswith(MARCA)}
    assert len(marcadas) == 5, f"esperava CINCO linhas marcadas neste arquivo e achei {len(marcadas)}: {sorted(marcadas)}"
    permitido = {(ESTE_ARQUIVO.relative_to(RAIZ).as_posix(), numero) for numero in marcadas}
    achados = []
    for arquivo in versionados:
        if arquivo.suffix in {".png", ".jpg", ".ico", ".woff", ".woff2", ".zip", ".docx", ".gpkg"}:
            continue
        try:
            texto = arquivo.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        nome = arquivo.relative_to(RAIZ).as_posix()
        for numero, linha in enumerate(texto.splitlines(), 1):
            if "mbedtls" in linha or (nome, numero) in permitido:
                continue
            if vivo.search(linha):
                achados.append(f"{nome}:{numero}")
    assert not achados, f"a flag `tls` continua viva em: {achados}"
    # CONTROLE POSITIVO: o padrao TEM de enxergar as quatro formas vivas que o produto tinha. Sem
    # isto, "zero achados" e indistinguivel de "o padrao parou de casar qualquer coisa" -- que e
    # exatamente o risco de ter acabado de acrescentar um permitido a ele.
    for cena in ("    tls: bool = False", '        "tls": True,', 'set("tls", e.target.checked)', "if cfg.tls else None"):  # flag-morta-de-proposito
        assert vivo.search(cena), f"o padrao deixou de enxergar a forma viva: {cena!r}"


def test_os_campos_de_conexao_saem_da_dataclass_e_incluem_o_certificado():
    """A lista de campos aceitos e DERIVADA da dataclass, e o campo de CA chega ao driver.

    Lista escrita a mao descarta em silencio o campo novo, e foi por ela que `ca` quase nao chegou:
    `Service._config` filtrava por um conjunto literal que nao tinha `ca`, e o valor sumia sem erro.

    Motivo esperado, se falhar: alguem voltou a escrever o conjunto a mao, ou acrescentou campo
    secreto sem o declarar em `CAMPOS_SECRETOS`.
    """
    from dataclasses import fields
    todos = {f.name for f in fields(DatabaseConfig)}
    assert set(CAMPOS_DE_CONEXAO) | set(CAMPOS_SECRETOS) == todos
    assert not set(CAMPOS_DE_CONEXAO) & set(CAMPOS_SECRETOS)
    assert {"canal", "ca"} <= set(CAMPOS_DE_CONEXAO)
    cfg = config_de({"tipo": "postgresql", "canal": CANAL_SEM_VERIFICAR, "ca": "", "inventado": "x"})
    assert cfg.canal == CANAL_SEM_VERIFICAR and not hasattr(cfg, "inventado")


def test_arquivo_de_ca_ausente_levanta_erro_em_vez_de_cair_na_loja(tmp_path):
    """Arquivo de CA informado e inexistente LEVANTA ERRO; nao cai calado na loja do sistema.

    Cair na loja daria uma conexao que o analista acredita ancorada no certificado dele e nao esta --
    e com a aparencia de sucesso, que e pior que a falha.

    Motivo esperado, se falhar: alguem pos `cafile=cfg.ca or None` sem conferir o disco.
    """
    cfg = DatabaseConfig(tipo="postgresql", host="127.0.0.1", canal=CANAL_VERIFICADO,
                         ca=str(tmp_path / "nao-existe.pem"))
    with pytest.raises(ValueError) as erro:
        argumentos_de_conexao(cfg)
    assert "CA" in str(erro.value)


def test_o_dossie_registra_a_postura_de_toda_conexao_e_nunca_o_endereco(tmp_path):
    """O dossie guarda a postura de TODA conexao, inclusive das verificadas, e so a FORMA.

    Registro que so aparece no caso ruim e sinalizador, nao e registro: o que vale e a particao. E o
    registro nao carrega endereco, nome de maquina nem o caminho do arquivo de CA -- so se havia um.

    Motivo esperado, se falhar: alguem passou a registrar so a postura fraca, ou pos um valor dentro
    do registro.
    """
    from safe_analytics.audit_checks import lineage
    _chave, _cert, ca = _autoridade(tmp_path, "autoridade-do-analista")
    conexao = {"tipo": "postgresql", "host": "servidor-interno.exemplo.invalid", "banco": "b",
               "usuario": "u", "canal": CANAL_VERIFICADO, "ca": str(ca)}
    (entrada,) = lineage({"tipo": "banco", "conexao": conexao, "tabela": "vendas"})
    registro = entrada["canal"]
    assert registro["postura"] == CANAL_VERIFICADO and registro["verificado"] is True
    assert registro["ancora"] == "arquivo de CA informado pelo analista"
    # Gravado so o CODIGO: irmao `*_texto` dentro do dossie entraria no payload do selo.
    assert not [campo for campo in registro if campo.endswith("_texto")]
    texto = str(entrada)
    assert conexao["host"] not in texto and str(ca) not in texto and "autoridade-do-analista" not in texto
    # E a particao: as tres posturas aparecem no dossie, nao so a fraca.
    vistos = set()
    for postura in POSTURAS:
        (item,) = lineage({"tipo": "banco", "tabela": "v",
                           "conexao": {**conexao, "canal": postura, "ca": ""}})
        vistos.add(item["canal"]["postura"])
        assert item["canal"]["verificado"] is (postura == CANAL_VERIFICADO)
    assert vistos == set(POSTURAS)


def test_a_tela_diz_o_que_o_produto_cumpre():
    """O texto da tela sai do produto, e o aviso de cada postura fraca esta la.

    A caixa de ontem dizia "Exigir conexão criptografada (TLS)" e o produto nao conferia certificado
    nenhum em nenhum dos dois estados dela. Entao o que a tela mostra passa a sair de `/api/bancos`,
    e este caso vai pela porta que a tela usa -- nao pela constante.

    Motivo esperado, se falhar: alguem escreveu o rotulo direto no `App.jsx`, e os dois textos sobre a
    mesma coisa divergem no primeiro conserto.
    """
    from safe_analytics.service import Service
    tipos = {t["tipo"]: t for t in Service.database_types(None)}
    assert set(tipos) == set(DATABASES)
    for tipo, item in tipos.items():
        canal = item["canal"]
        assert canal["aplica"] is bool(CANAL[tipo]["aplica"])
        assert [o["codigo"] for o in canal["opcoes"]] == list(posturas_de(tipo))
        for opcao in canal["opcoes"]:
            assert opcao["rotulo"] == ROTULO_DE_POSTURA[opcao["codigo"]]
            assert opcao["aviso"] == AVISO_DE_POSTURA.get(opcao["codigo"], "")
    # As duas posturas fracas avisam o que se perde, e o aviso da do meio nomeia as DUAS perdas.
    aviso = AVISO_DE_POSTURA[CANAL_SEM_VERIFICAR]
    assert "consegue ler" in aviso and "é mesmo o seu" in aviso
    assert "não recomendado" not in aviso.lower(), "aviso solto sem dizer o que se perde"
    jsx = (RAIZ / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8")
    assert "fonte-canal" in jsx, "a tela deixou de ter a escolha de postura; os casos acima perderam o sentido"
    assert "type.canal.opcoes.map" in jsx, "a tela parou de montar as opcoes a partir do produto"
    # O RENDER DO AVISO, e nao a palavra. MEDIDO: a versao anterior deste caso procurava `.aviso`
    # solto no arquivo, e a tela tem `preview.avisos` em cinco outros lugares -- a mutacao que APAGOU
    # o paragrafo de aviso da postura passou VERDE por casar com `avisos`. Guarda que casa substring
    # de outro campo mede a si mesma. Agora o casamento exige as tres partes juntas: a postura
    # ESCOLHIDA, um paragrafo de aviso, e o texto vindo do produto.
    render = re.search(r"codigo === conn\.canal\)\?\.aviso.{0,400}?notice warning.{0,300}?\.aviso", jsx, re.S)
    assert render, (
        "a tela nao renderiza mais o aviso da postura escolhida num paragrafo de atencao; o ponto 3 da "
        "decisao do dono (a tela diz o que se perde) deixou de ser cumprido"
    )


def test_o_security_md_particiona_os_oito_tipos_na_afirmacao_de_tls():
    """As frases publicas do `SECURITY.md` sobre o canal PARTICIONAM os oito tipos, e batem com o codigo.

    Mesma forma da guarda de `leitura_no_banco`, e pelo mesmo motivo: a marca vem do CODIGO, o
    conjunto esperado vem do TEXTO, e as frases tem de ser totais e disjuntas. Particao que nao fecha
    e a classe mais repetida desta serie.

    Frase A, em "Controles implementados": quais tipos conferem o certificado do servidor na postura
    padrao. Frase B, em "Limites conhecidos": em qual o programa pede criptografia e nao ha como
    conferir. Frase C: em quais nao ha postura de canal no produto.

    Motivo esperado, se falhar: alguem mudou a tabela `CANAL` sem mexer no documento, ou o contrario.
    E "nao escreva promessa maior que a medida" tem forma aqui: tipo que o codigo poe na frase A tem
    de ter a postura verificada DISPONIVEL de verdade.
    """
    texto = (RAIZ / "SECURITY.md").read_text(encoding="utf-8")
    frase_a = next(l for l in texto.splitlines() if "conferem o certificado do servidor" in l)
    frase_b = next(l for l in texto.splitlines() if "Bancos sem conferência de certificado" in l)
    frase_c = next(l for l in texto.splitlines() if "Bancos sem postura de canal no produto" in l)
    # AS TRES FRASES TEM DE SER LINHAS DISTINTAS. Medido aqui mesmo, na primeira execucao: a frase A
    # trazia uma remissao com os titulos das outras duas, e as tres buscas caiam NA MESMA LINHA. A
    # particao fechava por acidente sobre um conjunto so, que e guarda que mede a si mesma.
    assert len({frase_a, frase_b, frase_c}) == 3, "as tres afirmacoes de canal cairam na mesma linha do SECURITY.md"
    confere = _tipos_citados(frase_a)
    sem_conferencia = _tipos_citados(frase_b)
    sem_postura = _tipos_citados(frase_c)
    assert confere and sem_conferencia and sem_postura
    assert (confere | sem_conferencia | sem_postura) == set(DATABASES), (
        f"tipos sem afirmacao de canal no SECURITY.md: {sorted(set(DATABASES) - confere - sem_conferencia - sem_postura)}"
    )
    for esquerda, direita, nome in ((confere, sem_conferencia, "A e B"), (confere, sem_postura, "A e C"),
                                    (sem_conferencia, sem_postura, "B e C")):
        assert not esquerda & direita, f"tipos nas frases {nome}: {sorted(esquerda & direita)}"
    # O lado do CODIGO, derivado da tabela, tem de dar os mesmos tres conjuntos.
    assert confere == {t for t in DATABASES if CANAL_VERIFICADO in CANAL[t]["posturas"]}
    assert sem_conferencia == {t for t in DATABASES if CANAL[t]["aplica"] and CANAL_VERIFICADO in CANAL[t]["indisponivel"]}
    assert sem_postura == {t for t in DATABASES if not CANAL[t]["aplica"]}


# Nome exibido -> chave de `DATABASES`. So a traducao mora aqui; QUAIS tipos estao de cada lado sai do
# texto do SECURITY.md, que e a referencia independente. Mesma tabela de
# `test_plataforma.py::test_a_marca_de_leitura_no_banco_concorda_com_o_security_md`, e as duas sao
# conferidas uma contra a outra em `test_a_traducao_de_nomes_concorda_com_a_do_outro_arquivo`.
_NOME_NO_SECURITY_MD = {
    "PostgreSQL": "postgresql", "MySQL": "mysql", "MariaDB": "mysql", "SQL Server": "sqlserver",
    "Oracle": "oracle", "Firebird": "firebird", "SQLite": "sqlite", "DuckDB": "duckdb",
    "ODBC": "odbc",
}


def _tipos_citados(frase: str) -> set[str]:
    return {chave for nome, chave in _NOME_NO_SECURITY_MD.items() if nome in frase}


def test_a_traducao_de_nomes_concorda_com_a_do_outro_arquivo():
    """A traducao nome-exibido -> tipo e a MESMA das duas guardas de `SECURITY.md`.

    Duas tabelas inversas que hoje sao iguais e amanha nao sao e a forma de defeito que esta serie ja
    pagou. Enquanto as duas guardas viverem em arquivos diferentes, esta igualdade e o que as prende.

    Motivo esperado, se falhar: alguem acrescentou um nome exibido em um arquivo so.
    """
    arvore = ast.parse((RAIZ / "tests" / "test_plataforma.py").read_text(encoding="utf-8"))
    atribuicao = next((no for no in arvore.body if isinstance(no, ast.Assign)
                       and any(getattr(alvo, "id", "") == "_NOME_NO_SECURITY_MD" for alvo in no.targets)), None)
    assert atribuicao is not None, (
        "`test_plataforma.py` nao tem mais `_NOME_NO_SECURITY_MD`: a outra guarda de SECURITY.md mudou "
        "de forma, e esta comparacao NAO pode passar vazia"
    )
    assert _NOME_NO_SECURITY_MD == ast.literal_eval(atribuicao.value)
    assert set(_NOME_NO_SECURITY_MD.values()) == set(DATABASES)


# ------------------------------------------------------------------------------------------------
# O REPASSE AO DRIVER: a postura calculada CHEGA ao connect de cada driver de rede
#
# POR QUE ESTA SECAO EXISTE, e e achado de auditoria sobre a propria prova desta PR. Ate `7b3cbe6` os
# casos acima exercitavam `argumentos_de_conexao` e NUNCA chamavam `databases.connect`. MEDIDO, e
# remedido nesta rodada restaurando a prova daquele commit em vez de herdar o numero: largar o
# `**canal` de qualquer um dos cinco `connect` de rede deixava os 37 casos VERDES -- as cinco mutacoes
# uma a uma, 37 passed cada, e as cinco juntas, 37 passed.
#
# O ALCANCE, dito com precisao, porque e aqui que a frase facil mente: `databases.connect` nao estava
# sem chamador nenhum na suite -- `tests/test_plataforma.py` chega nele por `list_tables` e
# `open_database`. So que SEMPRE com `tipo="sqlite"`, e o ramo de sqlite e justamente um dos que NAO
# recebem `**canal`. Entao o que faltava nao era chamada de `connect`: era chamada de um `connect` DE
# REDE, e dessas nao havia nenhuma. (`scripts/test_bancos.py` tambem importa de `databases`, e nao
# entra na conta: `testpaths` e `tests`, entao a suite nao o coleta.)
#
# Instrumento que nao alcanca o que diz medir, no exato ponto que importa: o produto CALCULA a postura
# certa (provado la em cima) e nada provava que ela CHEGA ao driver. Repasse que cai devolve o driver
# ao padrao DELE, que e o defeito que esta PR conserta -- canal criptografado e nao autenticado --,
# agora com os casos verdes e o dossie dizendo "verificado".
#
# COMO ESTA SECAO MEDE, e por que nao e a conta de novo: ela intercepta o `connect` DO DRIVER, manda
# `databases.connect` rodar, e compara o que CHEGOU ao driver com o que `argumentos_de_conexao`
# PROMETE -- os dois lados passam pela mesma canonicalizacao, entao divergencia entre eles reprova.
# A conta nao e reimplementada em lugar nenhum daqui: se ela mudar, os dois lados mudam juntos e o
# caso continua afirmando a IGUALDADE, que e a propriedade que interessa.
# ------------------------------------------------------------------------------------------------
def _config_de_teste(tipo: str, postura: str, pasta) -> DatabaseConfig:
    """Uma configuracao sintetica do tipo pedido. Endereco de teste, nunca de maquina."""
    return DatabaseConfig(tipo=tipo, host="127.0.0.1", banco="b", usuario="u", canal=postura,
                          caminho=str(pasta / "base"), odbc="x")


def _conexao_falsa():
    """Conexao de mentira que aguenta o que `connect` faz depois de chamar o driver.

    O produto executa a sessao de leitura logo apos conectar (`SET SESSION ...`), e em MySQL ele usa
    o cursor como gerenciador de contexto. Sem isto, o caso morreria no lugar errado -- depois do
    ponto que ele quer medir -- e a mensagem nao falaria do canal.
    """
    class _Cursor:
        def __init__(self):
            self.executado = []

        def execute(self, sql, *resto):
            self.executado.append(sql)

        def __enter__(self):
            return self

        def __exit__(self, *_lixo):
            return False

    class _Conexao:
        def __init__(self):
            self._cursor = _Cursor()

        def cursor(self):
            return self._cursor

        def commit(self):
            pass

    return _Conexao()


def _forma_do_argumento(valor):
    """A FORMA de um argumento de canal, comparavel entre dois objetos diferentes.

    Dois `SSLContext` montados pela mesma conta sao objetos distintos e nunca sao iguais por `==`;
    o que precisa ser igual e o que eles FAZEM. Entao o contexto vira a tripla que decide o canal --
    conferir o nome, o modo de verificacao, e quais raizes ele carrega -- e todo o resto passa como
    esta. `False` e `None` NAO colapsam: sao valores diferentes para o `pg8000`, e essa diferenca e
    metade desta PR.
    """
    if isinstance(valor, ssl.SSLContext):
        raizes = tuple(sorted(item["subject"][0][0][1] for item in valor.get_ca_certs()))
        return ("contexto-ssl", valor.check_hostname, int(valor.verify_mode), raizes)
    return ("valor", repr(valor))


def _forma(argumentos: dict) -> dict:
    return {chave: _forma_do_argumento(valor) for chave, valor in argumentos.items()}


# tipo -> (modulo do driver, atributo que `databases.connect` chama). O caminho e o que o PRODUTO
# usa, verbatim: `pg8000.dbapi.connect`, e nao `pg8000.connect`.
DRIVER_DO_TIPO = {
    "postgresql": ("pg8000.dbapi", "connect"),
    "mysql": ("pymysql", "connect"),
    "sqlserver": ("pymssql", "connect"),
    "oracle": ("oracledb", "connect"),
    "firebird": ("firebirdsql", "connect"),
}


def _tipos_que_recebem_canal_no_fonte() -> set[str]:
    """Os tipos cujo ramo de `connect` repassa `**canal`, DERIVADO por `ast` do fonte do produto.

    E a referencia externa deste bloco: a lista nao e escrita aqui nem lida de `DRIVER_DO_TIPO`. Ramo
    novo de rede que nasca sem repasse, ou com repasse e sem caso, reprova em
    `test_todo_caminho_que_repassa_canal_tem_testemunha`.

    A leitura e por ramo: dentro de `connect`, cada `if cfg.tipo == "<x>"` e o tipo daquele trecho, e
    o trecho e vasculhado atras de chamada com `**canal`. O ramo final sem `if` e o `odbc`.
    """
    fonte = (RAIZ / "src" / "safe_analytics" / "databases.py").read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    funcao = next((no for no in arvore.body if isinstance(no, ast.FunctionDef) and no.name == "connect"), None)
    assert funcao is not None, (
        "`databases.connect` sumiu ou mudou de forma: esta derivacao perdeu o sitio em que o produto "
        "repassa o canal, e NAO pode passar vazia"
    )
    com_repasse = set()
    for no in funcao.body:
        if not isinstance(no, ast.If):
            continue
        teste = ast.unparse(no.test)
        if not teste.startswith("cfg.tipo == "):
            continue
        tipo = ast.literal_eval(teste.removeprefix("cfg.tipo == "))
        for interno in ast.walk(no):
            if isinstance(interno, ast.Call) and any(
                    kw.arg is None and getattr(kw.value, "id", None) == "canal" for kw in interno.keywords):
                com_repasse.add(tipo)
    assert com_repasse, "a derivacao nao achou repasse nenhum; a leitura por ramo perdeu o fio"
    return com_repasse


def _o_que_chegou_ao_driver(monkeypatch, cfg: DatabaseConfig) -> dict:
    """Manda `databases.connect` rodar com o driver interceptado e devolve os argumentos recebidos.

    O gancho e o `connect` DO DRIVER, no caminho que o produto usa. Se o produto parar de chamar esse
    caminho, o gancho nao e tocado e `chegou` fica vazio -- e o caso reprova dizendo isso, em vez de
    passar por nao ter medido nada.
    """
    modulo, atributo = DRIVER_DO_TIPO[cfg.tipo]
    importlib.import_module(modulo)
    chegou: dict = {}

    def gancho(*posicionais, **nomeados):
        chegou.update(nomeados)
        chegou["__chamado__"] = True
        chegou["__posicionais__"] = len(posicionais)
        return _conexao_falsa()

    monkeypatch.setattr(f"{modulo}.{atributo}", gancho)
    databases.connect(cfg)
    assert chegou.pop("__chamado__", False), (
        f"o produto nao chamou {modulo}.{atributo} para o tipo {cfg.tipo}: o gancho nao foi tocado, "
        "entao este caso nao mediu nada -- conserte o gancho, nao o apague"
    )
    chegou.pop("__posicionais__", None)
    return chegou


def _universo_de_chaves_de_canal(tipo: str, pasta) -> set[str]:
    """Todas as chaves que a conta escreve para este tipo, em QUALQUER postura dele. Derivado.

    E o recorte do que conta como "argumento de canal" na comparacao de fronteira. Derivado da conta,
    nunca listado: chave de canal nova nasce dentro do universo no mesmo dia em que nasce na conta, e
    chave de OUTRA postura vazando para esta cai dentro do recorte e reprova.
    """
    chaves: set[str] = set()
    for postura in (posturas_de(tipo) or (POSTURA_PADRAO,)):
        chaves |= set(argumentos_de_conexao(_config_de_teste(tipo, postura, pasta)))
    assert chaves, f"{tipo}: a conta nao escreve chave de canal nenhuma; o recorte ficaria vazio"
    return chaves


# Os pares (tipo, postura) que EXISTEM, derivados do produto: postura indisponivel levanta na
# construcao da configuracao, e caso PULADO nao vale -- `scripts/trava_ci.py` reprova qualquer pulado.
# O Firebird nao oferece postura nenhuma e entra com uma linha so, a que o produto normaliza.
PARES_DE_REPASSE = tuple((tipo, postura)
                         for tipo in sorted(DRIVER_DO_TIPO)
                         for postura in (posturas_de(tipo) or (POSTURA_PADRAO,)))


def test_os_pares_de_repasse_cobrem_cada_tipo_por_cada_postura_que_existe():
    """Doze pares, e a conta fecha por tipo. Par que some leva a testemunha dele junto, sem reprovar.

    A contagem nao e piso: ela e a soma das posturas DISPONIVEIS de cada caminho de rede -- tres em
    PostgreSQL, MySQL e Oracle, duas em SQL Server (a verificada nao existe la, medido) e uma no
    Firebird (que nao oferece nenhuma, e entra pela postura normalizada).

    Motivo esperado, se falhar: postura que apareceu ou sumiu num tipo sem a tabela `CANAL` dizer, ou
    caminho de rede novo.
    """
    por_tipo = {tipo: sum(1 for t, _ in PARES_DE_REPASSE if t == tipo) for tipo in DRIVER_DO_TIPO}
    assert por_tipo == {"postgresql": 3, "mysql": 3, "oracle": 3, "sqlserver": 2, "firebird": 1}, por_tipo
    assert len(PARES_DE_REPASSE) == 12, len(PARES_DE_REPASSE)
    for tipo, postura in PARES_DE_REPASSE:
        DatabaseConfig(tipo=tipo, host="127.0.0.1", canal=postura, odbc="x")  # nenhum par levanta


@pytest.mark.parametrize(("tipo", "postura"), PARES_DE_REPASSE)
def test_a_postura_chega_ao_connect_do_driver(tipo, postura, monkeypatch, tmp_path):
    """O que CHEGA ao driver e exatamente o que a postura manda escrever -- por tipo e por postura.

    Esta e a testemunha do REPASSE, e ela e de fronteira: o gancho fica no `connect` do driver, e o
    caso compara o que chegou la com o que `argumentos_de_conexao` promete. Nao ha conta
    reimplementada: os dois lados passam pela mesma canonicalizacao, e a afirmacao e a IGUALDADE.

    A comparacao e de CONJUNTO DE CHAVES e de FORMA, nao de subconjunto: argumento de canal que
    sumiu no caminho reprova, e argumento de canal A MAIS tambem. O recorte do que conta como
    "argumento de canal" e o UNIVERSO do tipo -- a uniao das chaves que a conta escreve em QUALQUER
    postura dele --, e nao as chaves desta postura: recortar pelas desta postura deixaria passar
    chave de OUTRA postura vazando no caminho. Em Oracle isso tem dente de verdade: `em_claro` promete
    duas chaves e o universo tem tres, entao `ssl_context` aparecendo numa conexao em claro reprova.
    Os argumentos que nao sao de canal (usuario, senha, endereco, tempo limite) ficam de fora do
    recorte porque nao pertencem a este universo, e nao por serem listados a mao.

    Motivo esperado, se falhar: alguem largou o `**canal` do `connect` daquele tipo -- e ai o driver
    volta ao padrao DELE, que e o defeito que esta PR conserta --, ou o produto passou a escrever no
    driver coisa diferente do que a tabela `CANAL` declara.
    """
    cfg = _config_de_teste(tipo, postura, tmp_path)
    prometido = argumentos_de_conexao(cfg)
    universo = _universo_de_chaves_de_canal(tipo, tmp_path)
    assert set(prometido) <= universo, (
        f"{tipo}/{postura}: a postura promete {sorted(set(prometido) - universo)} fora do universo do "
        "tipo; a derivacao do universo perdeu uma postura"
    )
    chegou = _o_que_chegou_ao_driver(monkeypatch, cfg)
    doador = {chave: valor for chave, valor in chegou.items() if chave in universo}
    assert set(doador) == set(prometido), (
        f"{tipo}/{postura}: o driver recebeu as chaves de canal {sorted(doador)} e a postura manda "
        f"escrever {sorted(prometido)}. Chave de canal que nao chega e repasse caido, e repasse caido "
        "devolve o driver ao padrao dele."
    )
    assert _forma(doador) == _forma(prometido), (
        f"{tipo}/{postura}: o que chegou ao driver nao e o que a postura promete.\n"
        f"  chegou:    {_forma(doador)}\n"
        f"  prometido: {_forma(prometido)}"
    )


# Os tipos em que a distincao se poe: DOIS ou mais posturas disponiveis. Derivado, e com a contagem
# presa logo abaixo -- conjunto que encolhe em silencio faz o caso de distincao sumir sem reprovar.
TIPOS_COM_ESCOLHA = tuple(tipo for tipo in sorted(DRIVER_DO_TIPO) if len(posturas_de(tipo)) >= 2)


def test_os_tipos_com_escolha_de_postura_sao_quatro():
    """A distincao se poe em QUATRO dos cinco caminhos de rede; no Firebird nao se poe, e por motivo.

    Firebird fica de fora porque nao oferece postura nenhuma (o driver nao fala TLS, medido acima), e
    nao porque alguem o esqueceu. Este caso e o que prende essa diferenca: tipo que ganhar escolha, ou
    perder, muda o numero e reprova aqui.
    """
    assert TIPOS_COM_ESCOLHA == ("mysql", "oracle", "postgresql", "sqlserver"), TIPOS_COM_ESCOLHA
    assert posturas_de("firebird") == (), "o Firebird passou a oferecer postura; remeca a declaracao"


@pytest.mark.parametrize("tipo", TIPOS_COM_ESCOLHA)
def test_as_posturas_chegam_ao_driver_DIFERENTES_umas_das_outras(tipo, monkeypatch, tmp_path):
    """As posturas disponiveis chegam ao driver como coisas DISTINTAS. Sem isto, a igualdade e vazia.

    Se as tres posturas chegassem iguais ao driver, o caso acima passaria comparando o mesmo valor
    consigo mesmo em toda celula -- e um repasse constante, que ignorasse a escolha do analista,
    passaria verde. Este caso e o que impede essa vacuidade: ele exige que o canal que chega MUDE com
    a postura.

    Motivo esperado, se falhar: o produto passou a mandar a mesma coisa ao driver em duas posturas,
    ou a canonicalizacao parou de distinguir o que distingue o canal.
    """
    formas = {}
    for postura in posturas_de(tipo):
        cfg = _config_de_teste(tipo, postura, tmp_path)
        formas[postura] = _forma(_o_que_chegou_ao_driver(monkeypatch, cfg))
    assert len(formas) >= 2, f"{tipo}: menos de duas posturas disponiveis; a comparacao nao se poe"
    distintas = {tuple(sorted(forma.items())) for forma in formas.values()}
    assert len(distintas) == len(formas), (
        f"{tipo}: duas posturas chegam IGUAIS ao driver: {formas}. A igualdade do caso de repasse "
        "seria vazia, e um repasse que ignorasse a escolha do analista passaria verde."
    )


def test_todo_caminho_que_repassa_canal_tem_testemunha():
    """Os cinco caminhos de rede sao DERIVADOS do fonte, e cada um tem caso de repasse.

    Tres conjuntos, e eles tem de coincidir: (1) os tipos cujo ramo de `connect` repassa `**canal`,
    lidos por `ast` do fonte do produto; (2) os tipos para os quais `argumentos_de_conexao` escreve
    alguma coisa em alguma postura; (3) os tipos com gancho de driver nesta prova. Lista a mao
    descarta em silencio o ramo novo, e e por isso que nenhum dos tres e escrito aqui.

    Motivo esperado, se falhar: ramo de rede novo em `connect` sem repasse, com repasse e sem gancho,
    ou tipo que deixou de escrever argumento de canal sem sair da tabela.
    """
    no_fonte = _tipos_que_recebem_canal_no_fonte()
    escrevem = set()
    for tipo in DATABASES:
        for postura in POSTURAS:
            try:
                cfg = DatabaseConfig(tipo=tipo, host="127.0.0.1", canal=postura, odbc="x")
            except ValueError:
                continue  # postura indisponivel neste tipo: levanta, e isso ja tem caso proprio
            if argumentos_de_conexao(cfg):
                escrevem.add(tipo)
    assert no_fonte == escrevem, (
        f"o fonte repassa canal em {sorted(no_fonte)} e a conta escreve argumento para "
        f"{sorted(escrevem)}. Tipo que escreve e nao repassa e repasse caido; tipo que repassa e nao "
        "escreve e repasse morto."
    )
    assert no_fonte == set(DRIVER_DO_TIPO), (
        f"caminho de rede sem testemunha de repasse: {sorted(no_fonte - set(DRIVER_DO_TIPO))}; "
        f"gancho sem caminho no fonte: {sorted(set(DRIVER_DO_TIPO) - no_fonte)}"
    )


# ------------------------------------------------------------------------------------------------
# O MOTIVO MEDIDO CHEGA A QUEM PRECISA DELE
#
# Escrever o motivo medido e depois troca-lo por "Dados invalidos." na porta e a mesma classe de
# defeito desta PR, so que no texto: o produto sabe e nao diz. MEDIDO antes do conserto: o motivo da
# postura indisponivel do SQL Server tem centenas de caracteres e o repasse de erro do servidor so
# deixava passar `ValueError` com menos de 90 -- entao o analista lia "Dados invalidos.".
#
# QUEM LE ISTO, tipicamente, e alguem cuja fonte GRAVADA parou de abrir: ela foi salva antes de a
# postura existir, cai no padrao (o mais forte) e o tipo dela nao sabe cumprir esse padrao. Falhar
# fechado esta certo e nao se afrouxa -- o defeito era o silencio, nao a recusa.
# ------------------------------------------------------------------------------------------------
TIPOS_SEM_A_POSTURA_PADRAO = tuple(tipo for tipo in sorted(DATABASES)
                                  if CANAL[tipo]["aplica"] and POSTURA_PADRAO in CANAL[tipo]["indisponivel"])


def test_so_o_sql_server_nao_cumpre_a_postura_padrao():
    """Um tipo so, e por medida: e nele que a fonte gravada na forma anterior para de abrir.

    Derivado da tabela, nao escrito: tipo novo que entre sem cumprir o padrao aparece aqui e ganha
    caso de mensagem junto, em vez de ficar sem aviso nenhum.
    """
    assert TIPOS_SEM_A_POSTURA_PADRAO == ("sqlserver",), TIPOS_SEM_A_POSTURA_PADRAO


@pytest.mark.parametrize("tipo", TIPOS_SEM_A_POSTURA_PADRAO)
def test_configuracao_na_forma_anterior_diz_o_que_houve_e_o_que_escolher(tipo):
    """Fonte salva ANTES da postura: a recusa vem com o que aconteceu e com as opcoes que existem.

    A forma anterior e a `conexao` sem `canal` nenhum -- e tambem a que ainda carrega o booleano
    `tls`, que o produto descarta como qualquer chave desconhecida. Nos dois casos a postura cai no
    padrao e o tipo nao sabe cumpri-la.

    Motivo esperado, se falhar: alguem fez a recusa voltar a ser muda, ou tirou as opcoes da frase --
    e ai o analista fica sabendo que nao pode, sem saber o que pode.
    """
    for anterior in ({"tipo": tipo, "host": "h", "banco": "b", "usuario": "u"},
                     {"tipo": tipo, "host": "h", "banco": "b", "usuario": "u", "tls": True},  # flag-morta-de-proposito
                     {"tipo": tipo, "host": "h", "banco": "b", "usuario": "u", "tls": False}):  # flag-morta-de-proposito
        with pytest.raises(PosturaIndisponivel) as erro:
            config_de(anterior)
        frase = str(erro.value)
        assert DATABASES[tipo]["nome"] in frase, f"a frase nao diz de que banco se trata: {frase}"
        assert "precisa que você escolha" in frase, f"a frase nao diz o que aconteceu: {frase}"
        for disponivel in posturas_de(tipo):
            assert ROTULO_DE_POSTURA[disponivel] in frase, (
                f"a frase nao oferece a postura {disponivel}, que existe neste tipo: {frase}"
            )
        assert CANAL[tipo]["indisponivel"][POSTURA_PADRAO] in frase, (
            f"a frase perdeu o motivo medido: {frase}"
        )


@pytest.mark.parametrize("tipo", TIPOS_SEM_A_POSTURA_PADRAO)
def test_o_motivo_chega_inteiro_pela_porta_do_servidor(tipo, tmp_path):
    """O motivo atravessa o repasse de erro do servidor INTEIRO, e nao truncado nem trocado.

    Vai pela porta que o analista usa (`POST /api/tabelas`), e nao pela excecao: mensagem certa que
    nao atravessa a camada nao diz nada a ninguem -- foi exatamente esse o defeito.

    O repasse generico de `ValueError` continua cortando em 90 caracteres, e isso esta certo: ele
    protege de mensagem de motor, que pode citar dado. O que mudou e que esta classe tem caminho
    proprio, porque o texto dela e montado so da tabela do produto.

    Motivo esperado, se falhar: alguem tirou o ramo proprio do `_guard`, ou passou a truncar o motivo
    para caber no limite generico -- que e o conserto que o dono proibiu.
    """
    from fastapi.testclient import TestClient
    from safe_analytics.server import create_app
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    servico = Service(tmp_path / "pendrive" / "workspace")
    try:
        servico.vault = Vault.create(servico.workspace, "frase-de-teste-123")
        cliente = TestClient(create_app(servico, "token-unico", 1), headers={"origin": "http://testserver"})
        cliente.get("/entrar?t=token-unico", follow_redirects=False)
        resposta = cliente.post("/api/tabelas", json={"conexao": {"tipo": tipo, "host": "h", "banco": "b", "usuario": "u"}})
        assert resposta.status_code == 400, resposta.text
        recebido = resposta.json()["detail"]
        esperado = _frase_de_postura_indisponivel(tipo, POSTURA_PADRAO)
        assert recebido == esperado, (
            f"a mensagem nao chegou inteira.\n  chegou ({len(recebido)}): {recebido}\n"
            f"  esperado ({len(esperado)}): {esperado}"
        )
        assert len(recebido) > 300, (
            f"a mensagem chegou com {len(recebido)} caracteres: curta demais para ser o motivo medido"
        )
        assert "Dados inválidos" not in recebido
    finally:
        servico.shutdown()


def test_a_tela_deriva_a_postura_padrao_do_produto():
    """A tela NAO escreve o padrao: ela usa o que o produto publica em `canal.padrao`.

    MEDIDO antes do conserto: `exigir_e_verificar` aparecia escrito a mao DUAS vezes no `App.jsx`,
    sem ligacao com a constante -- o dia em que o padrao mudasse, a tela nao mudaria junto e ninguem
    reprovaria.

    Motivo esperado, se falhar: literal da postura de volta na tela, ou o produto parou de publicar o
    padrao.
    """
    from safe_analytics.service import Service
    for item in Service.database_types(None):
        assert item["canal"]["padrao"] == POSTURA_PADRAO, item["tipo"]
    jsx = (RAIZ / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8")
    vivos = [numero for numero, linha in enumerate(jsx.splitlines(), 1)
             if POSTURA_PADRAO in linha and not linha.lstrip().startswith(("//", "*", "/*"))]
    assert not vivos, (
        f"a tela voltou a escrever a postura padrao a mao, nas linhas {vivos}; ela tem de vir de "
        "`canal.padrao`"
    )
    assert "canal.padrao" in jsx, "a tela parou de usar o padrao publicado pelo produto"
