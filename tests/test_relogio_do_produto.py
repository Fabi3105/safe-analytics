"""O relogio do produto: um instante so, e nenhuma leitura de relogio fora da gaveta.

O QUE ESTA PR CONSERTOU, e o que este arquivo PRENDE. Ate `9f49bdc` o `profiler` decidia o que era
"data futura" lendo `now()` DENTRO do SQL do DuckDB -- o relogio da parede da maquina -- enquanto o
documento entregue carimbava outro instante. O dossie dizia "Ultima atualizacao da analise:
2026-12-31 23:45:07 UTC" e, na mesma pagina, apontava "datas futuras" numa coluna cuja data maxima e
2026-12-28. Documento que declara a hora em que foi produzido e mede "futuro" contra outra hora se
contradiz por dentro.

A PROVA NAO E QUE O APONTAMENTO SUMIU. Que ele sumiu e consequencia do calendario, e provar
consequencia de calendario e provar que hoje e hoje. O que estes casos medem e que o apontamento
**nao depende mais do relogio da parede**:

  - `test_o_apontamento_aparece_quando_o_instante_carimbado_fica_antes_da_data_futura`: com o instante
    carimbado posto antes das datas da base, o apontamento APARECE, com a contagem exata. Sem este
    caso o conserto poderia ter simplesmente matado a emissao, e um apontamento que nunca sai casa
    com qualquer produto.
  - `test_mexer_no_relogio_da_parede_nao_muda_nada_com_o_instante_carimbado_igual`: o que mede o
    VAZAMENTO. Mesmo instante carimbado, relogio ambiente movido para dois extremos: contagem
    identica. Sob o codigo anterior este caso reprovava, e isso nao e afirmacao -- o controle
    positivo abaixo roda a forma ANTIGA da consulta na mesma base e mostra que ela responde outro
    numero.

E o inventario de quem le relogio e DERIVADO, nunca mantido a mao: era uma lista de sete modulos
escrita a mao, e o oitavo -- o que vazava -- nao estava nela. Veja
`test_toda_leitura_de_relogio_do_produto_esta_numa_gaveta`.
"""

from __future__ import annotations

import ast
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from safe_analytics import profiler, relogio
from safe_analytics.cleaning import clean_source
from safe_analytics.connectors import open_source
from safe_analytics.profiler import profile_source
from test_negocio import grava

RAIZ = Path(__file__).resolve().parents[1]
FONTE_DO_PRODUTO = RAIZ / "src" / "safe_analytics"

# A base dos casos de instante: datas ancoradas num dia FIXO, longe de qualquer relogio real, para
# que nenhum caso daqui possa envelhecer como envelheceu o golden. `ANCORA` nao e "hoje" nem deriva
# de "hoje": e uma data escolhida, e os instantes carimbados sao postos em volta dela.
ANCORA = date(2030, 6, 15)
DIAS_DA_BASE = (-30, -20, -10, -3, 0, 3, 10, 20)


@pytest.fixture
def base(tmp_path):
    """Oito datas em volta da ancora: cinco ate a ancora e tres depois dela."""
    linhas = [[i + 1, f"{100 + i}.00", ANCORA + timedelta(days=dias)] for i, dias in enumerate(DIAS_DA_BASE)]
    caminho = grava(tmp_path / "base.csv", ["pedido_id", "valor", "data_evento"], linhas)
    fonte = open_source(caminho, all_text=True)
    clean_source(fonte)
    yield fonte
    fonte.close()


def _coluna_de_data(perfil: dict) -> dict:
    return next(c for c in perfil["detalhe_colunas"] if c["nome"] == "data_evento")


def _instante(dia: date) -> datetime:
    return datetime(dia.year, dia.month, dia.day, 12, 0, 0, tzinfo=timezone.utc)


@pytest.mark.parametrize(
    "deslocamento, futuras_esperadas",
    [(-40, 8), (-25, 7), (-5, 5), (0, 3), (5, 2), (25, 0)],
)
def test_o_apontamento_aparece_quando_o_instante_carimbado_fica_antes_da_data_futura(
    base, deslocamento, futuras_esperadas
):
    """A contagem segue o INSTANTE CARIMBADO, e o apontamento sai exatamente quando ha o que apontar.

    A parametrizacao cobre os dois lados da fronteira de proposito: um caso em que a contagem e zero
    prova que a emissao sabe se calar, e os casos em que ela nao e zero provam que ela sabe falar. Um
    unico caso de cada lado seria piso, e piso concorda com uma regra que sempre responde o mesmo.
    """
    perfil = profile_source(base, momento=_instante(ANCORA + timedelta(days=deslocamento)))
    coluna = _coluna_de_data(perfil)
    assert coluna["estatisticas"]["futuras"] == futuras_esperadas, (
        f"com o instante carimbado em {deslocamento:+d} dias da ancora, a contagem de datas futuras "
        f"deveria ser {futuras_esperadas}"
    )
    codigos = [p["codigo"] for p in coluna["problemas"]]
    if futuras_esperadas:
        assert "datas_futuras" in codigos, (
            f"ha {futuras_esperadas} data(s) depois do instante carimbado e o apontamento nao saiu: "
            "a emissao parou de falar, e apontamento que nunca sai casa com qualquer produto"
        )
    else:
        assert "datas_futuras" not in codigos, (
            "nao ha data depois do instante carimbado e o apontamento saiu assim mesmo"
        )


def test_mexer_no_relogio_da_parede_nao_muda_nada_com_o_instante_carimbado_igual(base, monkeypatch):
    """O CASO QUE MEDE O VAZAMENTO: so o instante carimbado decide, e o relogio ambiente nao entra.

    Os dois extremos sao escolhidos para cair em lados OPOSTOS das datas da base -- um muito antes,
    outro muito depois. Se qualquer resto de leitura de relogio ambiente sobrevivesse no caminho, as
    duas execucoes responderiam numeros diferentes, e sao os dois extremos que garantem isso: com
    ambos do mesmo lado da base, um vazamento ainda passaria despercebido.
    """
    carimbado = _instante(ANCORA)
    respostas = []
    for ambiente in (datetime(2000, 1, 1, tzinfo=timezone.utc), datetime(2099, 1, 1, tzinfo=timezone.utc)):
        monkeypatch.setattr(relogio, "agora", lambda ambiente=ambiente: ambiente)
        perfil = profile_source(base, momento=carimbado)
        respostas.append(_coluna_de_data(perfil)["estatisticas"]["futuras"])
    assert respostas[0] == respostas[1] == 3, (
        f"a contagem mudou com o relogio ambiente ({respostas}) enquanto o instante carimbado ficou "
        "parado: sobrou leitura de relogio da parede no caminho do apontamento"
    )


def test_a_forma_antiga_da_consulta_responde_outro_numero_na_mesma_base(base):
    """CONTROLE POSITIVO do caso acima: ele consegue, de fato, reprovar.

    Sem isto, "a contagem nao muda com o relogio ambiente" poderia estar passando porque a consulta
    nao mede nada. Aqui a forma ANTIGA -- `now()` do SQL, o relogio da parede -- roda na MESMA base e
    e comparada com a nova sobre o MESMO instante carimbado. As duas discordam, e e essa discordancia
    que o conserto eliminou do produto. Se um dia elas concordarem, este controle reprova e avisa que
    o caso do vazamento virou tautologia -- por exemplo porque a ancora envelheceu e alcancou o
    relogio real.
    """
    carimbado = _instante(ANCORA)
    pela_parede = base.con.execute(
        'SELECT count(*) FILTER ("data_evento"::TIMESTAMP > now()::TIMESTAMP) FROM dados'
    ).fetchone()[0]
    pelo_carimbo = base.con.execute(
        'SELECT count(*) FILTER ("data_evento"::TIMESTAMP > ?::TIMESTAMP) FROM dados',
        [carimbado.replace(tzinfo=None)],
    ).fetchone()[0]
    assert pela_parede != pelo_carimbo, (
        f"a forma antiga e a nova responderam o mesmo numero ({pela_parede}): o caso do vazamento "
        "deixou de discriminar, e a ancora provavelmente alcancou o relogio real"
    )
    # O numero do instante carimbado se pina; o da PAREDE nao. Pinar o da parede recriaria aqui
    # exatamente o defeito que esta PR conserta -- um numero gravado que envelhece sozinho. O que
    # importa e que os dois DISCORDAM, e essa discordancia e o produto nao tem mais.
    assert pelo_carimbo == 3, f"esperado 3 pelo instante carimbado, veio {pelo_carimbo}"


# ---------------------------------------------------------------------------------------------
# O INVENTARIO DERIVADO: toda leitura de relogio do produto numa gaveta, por FORMA.
#
# POR QUE DERIVADO. A lista anterior de "modulos com relogio" era escrita a mao, tinha sete modulos, e
# o oitavo -- `profiler`, o que vazava -- nao estava nela. Lista a mao nao reprova o que ninguem
# lembrou de escrever nela. Esta varredura le o FONTE e cobra gaveta de cada ocorrencia que achar;
# ocorrencia nova sem gaveta reprova nomeando modulo e linha.

# Leitura de relogio em Python, pela forma da chamada.
CHAMADAS_DE_RELOGIO = {
    ("datetime", "now"), ("datetime", "utcnow"), ("date", "today"), ("datetime", "today"),
    ("time", "time"), ("time", "time_ns"),
}
# FORA DA VARREDURA, e declarado aqui porque excluir calado e como a regra larga engole prosa:
# `time.monotonic` mede DURACAO, nao instante de calendario. Ele nao tem data, nao pode ser carimbado
# num documento e nao pode decidir se uma data e futura -- o produto o usa para barra de progresso e
# tempo limite (medido: 12 ocorrencias em `app`, `connectors`, `progresso` e `service`, nenhuma perto
# de data). Declarar 12 motivos iguais encheria a gaveta de excecao sem medir nada. Que a exclusao
# continua ESTREITA -- que `time.time`, esse sim relogio de parede, segue sendo pego -- esta preso em
# `test_a_exclusao_do_contador_de_duracao_nao_solta_o_relogio_de_parede`.
DURACAO_NAO_E_RELOGIO = {("time", "monotonic"), ("time", "monotonic_ns"), ("time", "perf_counter")}
# Leitura de relogio dentro de SQL. Casada em literal de texto, que e onde o SQL do produto mora.
RELOGIO_EM_SQL = re.compile(r"\b(now|current_date|current_timestamp|current_time|today|localtimestamp)\b\s*(\(|$|\W)",
                            re.IGNORECASE)
# As palavras acima aparecem em SQL de verdade; `current_date` e companhia tambem aparecem em nome de
# coluna sintetica. O literal so conta como SQL se parecer SQL.
PARECE_SQL = re.compile(r"\b(SELECT|FROM|WHERE|FILTER|JOIN|GROUP\s+BY|HAVING)\b", re.IGNORECASE)

# GAVETA 2: as leituras DECLARADAS, com motivo. Chave por (modulo, forma), nunca por numero de linha
# -- linha anda com a edicao e um inventario presa a ela reprova por qualquer mexida de formatacao.
# Cada entrada diz POR QUE aquela leitura nao precisa do instante carimbado da analise.
DECLARADAS = {
    ("relogio.py", "datetime.now"):
        "A PROPRIA fonte de relogio do produto. E o unico lugar que pode ler o relogio do sistema; "
        "todo o resto chega aqui por `agora()`. Congelar este ponto congela o produto inteiro.",
    ("service.py", "datetime.now"):
        "Formacao de NOME DE ARQUIVO de exportacao (`_arquivo_para`), que carrega a hora para nao "
        "sobrescrever o arquivo anterior. Nao entra em documento nem em decisao: dois arquivos "
        "gerados no mesmo segundo colidirem e problema de nome, nao de conteudo entregue.",
    ("backup.py", "datetime.now"):
        "Carimbo e nome do pacote de BACKUP, que nao e entregavel de cliente e nao participa de "
        "nenhuma decisao do produto. O manifesto grava a hora local de proposito, para quem le o "
        "backup na maquina de onde ele saiu reconhecer quando o fez.",
    ("audit.py", "datetime.now"):
        "Hora do evento da TRILHA de auditoria, que e append-only e tem de registrar quando o evento "
        "aconteceu de verdade -- nao o instante da analise que o originou. Amarrar a trilha ao "
        "instante da analise faria dois eventos distantes gravarem a mesma hora.",
    ("acompanhamento.py", "datetime.now"):
        "Hora em que o ALERTA foi gerado, pelo mesmo motivo da trilha: e um fato do momento em que o "
        "alerta nasceu, e ele pode nascer fora de uma execucao de analise.",
    ("evidence.py", "datetime.now"):
        "`gerado_em` do dossie: a hora em que O DOCUMENTO foi montado, que e depois da analise e "
        "legitimamente diferente dela. O instante da ANALISE ja esta no mesmo dossie, em "
        "`escopo.dados_de`, e e esse que o apontamento de data futura usa.",
    ("exportacao.py", "datetime.now"):
        "`exportado_em` e o rodape do pacote exportado: a hora da EXPORTACAO, um ato posterior e "
        "separado da analise, que o usuario dispara quando quer.",
    ("audit_report.py", "datetime.now"):
        "O 'Emitido em' impresso na capa e no rodape: a hora da EMISSAO do documento, que e o que a "
        "frase promete ao leitor. Ela e congelada no golden junto com os outros modulos de entrega.",
    ("report.py", "datetime.now"):
        "O 'Emitido em' do relatorio, pelo mesmo motivo do dossie: e a hora da EMISSAO do documento, "
        "posterior a analise e legitimamente diferente dela, e e isso que a frase promete a quem le.",
    ("jornada.py", "datetime.now"):
        "O 'Gerado em' do script SQL entregue, que e a hora em que aquele arquivo foi escrito.",
}


def _modulos_do_produto() -> list[Path]:
    return sorted(p for p in FONTE_DO_PRODUTO.rglob("*.py") if "__pycache__" not in p.parts)


def _forma(no: ast.Attribute) -> tuple[str, str] | None:
    """A forma da chamada como (objeto, atributo), resolvida sem executar nada."""
    if isinstance(no.value, ast.Name):
        return (no.value.id, no.attr)
    if isinstance(no.value, ast.Attribute):
        return (no.value.attr, no.attr)
    return None


def _leituras_de_relogio() -> list[tuple[str, int, str, str]]:
    """Toda leitura de relogio do produto: (modulo, linha, forma, especie). Derivada do fonte."""
    achadas = []
    for caminho in _modulos_do_produto():
        texto = caminho.read_text(encoding="utf-8")
        arvore = ast.parse(texto)
        for no in ast.walk(arvore):
            if isinstance(no, ast.Attribute):
                forma = _forma(no)
                if forma in CHAMADAS_DE_RELOGIO:
                    achadas.append((caminho.name, no.lineno, f"{forma[0]}.{forma[1]}", "python"))
            # SQL do produto mora em literal de texto, inclusive dentro de f-string.
            if isinstance(no, ast.Constant) and isinstance(no.value, str):
                if PARECE_SQL.search(no.value) and RELOGIO_EM_SQL.search(no.value):
                    achadas.append((caminho.name, no.lineno, "sql", "sql"))
    return achadas


def test_toda_leitura_de_relogio_do_produto_esta_numa_gaveta():
    """A PARTICAO TOTAL: cada leitura passa pelo instante carimbado ou esta declarada com motivo.

    Esta e a guarda que a lista a mao nao conseguia ser. Ela nao sabe quais modulos "tem relogio" --
    ela pergunta ao fonte e cobra gaveta do que achar. Modulo novo que leia relogio reprova aqui no
    commit em que entrar, e nao no proximo vermelho de calendario.
    """
    sem_gaveta = [
        (modulo, linha, forma) for modulo, linha, forma, _especie in _leituras_de_relogio()
        if (modulo, forma) not in DECLARADAS
    ]
    assert not sem_gaveta, (
        "leitura(s) de relogio sem gaveta: "
        + "; ".join(f"{modulo}:{linha} ({forma})" for modulo, linha, forma in sem_gaveta)
        + ". Ou a leitura passa a receber o instante carimbado da analise (veja `relogio.agora` e o "
        "`momento` de `profile_source`), ou entra em DECLARADAS com o motivo escrito. Nao ha terceira "
        "gaveta: foi uma leitura sem gaveta que fez o dossie se contradizer por dentro."
    )


def test_nenhuma_leitura_de_relogio_do_produto_vive_dentro_de_SQL():
    """A FORMA que vazou, prendida sozinha: relogio dentro de SQL nao passa por `agora()`.

    Leitura em Python da para congelar por monkeypatch; dentro do SQL, nao -- ela esta a um processo
    de distancia, e foi exatamente por isso que o congelamento do relogio do golden nao a alcancou e
    ninguem viu. Esta e a unica forma que nao ganha excecao declarada.
    """
    em_sql = [(modulo, linha) for modulo, linha, _forma, especie in _leituras_de_relogio() if especie == "sql"]
    assert not em_sql, (
        "relogio lido dentro de SQL em: "
        + "; ".join(f"{modulo}:{linha}" for modulo, linha in em_sql)
        + ". O instante tem de chegar como PARAMETRO da consulta, vindo do instante carimbado -- "
        "`now()` no SQL e o relogio da parede e nenhum congelamento de teste o alcanca."
    )


def test_a_varredura_pega_as_duas_formas_em_fonte_sintetico(tmp_path, monkeypatch):
    """CONTROLE POSITIVO da varredura: ela reprova fonte que lê relogio das duas maneiras.

    Varredura que nao pega nada passa verde com o produto inteiro vazando. Aqui um modulo sintetico
    com as duas formas -- Python e SQL -- e posto na frente dela, e as duas tem de aparecer. Sem este
    caso, um erro no `ast` ou um `re` que deixou de casar ficaria calado, que e como esta familia de
    defeito costuma voltar.
    """
    falso = tmp_path / "fonte"
    falso.mkdir()
    (falso / "vazando.py").write_text(
        "from datetime import datetime\n"
        "def carimba(con):\n"
        "    quando = datetime.now()\n"
        '    return con.execute("SELECT count(*) FROM dados WHERE d > now()"), quando\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(__import__(__name__), "FONTE_DO_PRODUTO", falso)
    achadas = _leituras_de_relogio()
    formas = {(modulo, forma) for modulo, _linha, forma, _e in achadas}
    assert ("vazando.py", "datetime.now") in formas, f"a varredura perdeu a leitura em Python: {achadas}"
    assert ("vazando.py", "sql") in formas, f"a varredura perdeu a leitura dentro de SQL: {achadas}"


def test_cada_gaveta_declarada_ainda_corresponde_a_uma_leitura_do_fonte():
    """A particao nao acumula entrada morta: declaracao que nao casa com nada SAI.

    Sem isto, `DECLARADAS` vira deposito -- uma leitura some do produto, o motivo dela fica para
    sempre, e o arquivo passa a descrever um produto que nao existe mais. Pior: a entrada morta
    continuaria ABSOLVENDO uma leitura futura que voltasse com a mesma forma no mesmo modulo, sem
    ninguem reler o motivo.
    """
    vivas = {(modulo, forma) for modulo, _linha, forma, _e in _leituras_de_relogio()}
    mortas = sorted(set(DECLARADAS) - vivas)
    assert not mortas, (
        f"declaracao(oes) sem leitura correspondente no fonte: {mortas}. A leitura saiu do produto; "
        "tire a entrada de DECLARADAS no mesmo commit."
    )


def test_todo_motivo_declarado_diz_por_que_aquela_leitura_nao_usa_o_instante_da_analise():
    """Motivo curto e motivo que nao existe. A gaveta de excecao so vale com a prosa escrita."""
    curtos = sorted(chave for chave, motivo in DECLARADAS.items() if len(motivo) < 80)
    assert not curtos, f"motivo curto demais em {curtos}: escreva por que esta leitura nao e a da analise"


def test_a_exclusao_do_contador_de_duracao_nao_solta_o_relogio_de_parede(tmp_path, monkeypatch):
    """A SEGUNDA METADE da exclusao de `time`: duracao sai, relogio de parede fica.

    `DURACAO_NAO_E_RELOGIO` e a unica regra deste arquivo que tira forma da varredura, e regra que
    tira e onde um alargamento futuro passa calado -- bastaria alguem acrescentar `("time", "time")`
    ali para o produto inteiro voltar a poder ler a parede sem gaveta. Este caso mede que a exclusao
    continua estreita: no MESMO modulo sintetico, `time.monotonic` nao e cobrado e `time.time` e.
    """
    falso = tmp_path / "fonte"
    falso.mkdir()
    (falso / "duas_formas.py").write_text(
        "import time\n"
        "def mede():\n"
        "    inicio = time.monotonic()\n"
        "    carimbo = time.time()\n"
        "    return inicio, carimbo\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(__import__(__name__), "FONTE_DO_PRODUTO", falso)
    formas = {forma for _m, _l, forma, _e in _leituras_de_relogio()}
    assert "time.time" in formas, (
        "a varredura deixou de pegar `time.time`, que E relogio de parede: a exclusao da duracao "
        "alargou e agora absolve o que ela nunca pode absolver"
    )
    assert "time.monotonic" not in formas, "o contador de duracao voltou a ser cobrado como relogio"
