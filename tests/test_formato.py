"""O modulo de formato: pt-BR identico ao de antes, en-US definido, e o que ele NAO consegue.

Esta e a bateria do passo 5. Ela afirma tres coisas e MEDE uma quarta:

  1. EM PORTUGUES NADA MUDOU. Para cada forma que existia no repositorio -- a troca de tres passos
     com o `X` no meio, a troca de milhar, o `str(round(...))` e o `rstrip("0").rstrip(".")` --, a
     forma antiga e a nova dao o mesmo texto, caractere por caractere, numa tabela de valores. Esta e
     a prova que cobre os sitios que o golden dos documentos nao alcanca.
  2. `en-US` EXISTE E ESTA DEFINIDO, inclusive o dialeto de CSV, com as tres escolhas afirmadas uma a
     uma. Nada do produto o usa ainda, e e por isso que ele precisa de teste: definicao sem uso e
     definicao que ninguem conferiu.
  3. AS DUAS IMPLEMENTACOES TEM A MESMA API, comparada por igualdade exata de nomes, e concordam numa
     tabela de valores -- rodada de verdade, no `node`.
  4. ONDE ELAS NAO CONCORDAM, e isso e FURO DECLARADO COM CASO EXECUTAVEL, nao nota de rodape. Cada
     furo abaixo afirma a divergencia que existe hoje: se alguem "consertar" um deles sem decidir, o
     caso fica vermelho e a decisao e tomada na hora, em vez de o produto mudar de numero calado.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from datetime import date, datetime

import pytest

from safe_analytics import formato
from safe_analytics.report import fatia_da_rosca

RAIZ = __import__("pathlib").Path(__file__).resolve().parents[1]
MODULO_JS = (RAIZ / "frontend" / "src" / "formato.js").as_uri()

# Valores de prova. Incluem o que quebra formatacao: zero, negativo, zero negativo, o que arredonda
# para cima, o que arredonda para baixo, o que passa do milhar e o que passa do bilhao.
VALORES = (0, 1, 2, -2, 1.5, -1.5, 0.3141, -0.31, 1234.56, 1234.0, 97905, 13449529.68,
           0.004, -0.004, 1e9, 1e6, 999.999, 0.0001, 100.0, 42.0, 6.8, -0.0)


# ------------------------------------------------------------------------------------------------
# 1. Em portugues nada mudou: as quatro formas antigas, reproduzidas caractere por caractere.
# ------------------------------------------------------------------------------------------------

def _antigo_tres_trocas(valor, casas):
    """A forma das sete auxiliares: `f"{v:,.Nf}"` e o malabarismo de tres trocas com o `X` no meio."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _antigo_em_linha(valor, casas):
    """A forma dos sitios em linha: `f"{v:.Nf}"`, sem agrupamento, e a troca do decimal."""
    return f"{valor:.{casas}f}".replace(".", ",")


def _antigo_milhar(valor):
    """A forma do inteiro: `f"{v:,}"` e a troca so do separador de milhar."""
    return f"{valor:,}".replace(",", ".")


def _antigo_arredonda(valor, casas=2):
    """A forma de `nivel.py`: `str(round(v, n))`, que nunca deixa o decimal cair."""
    return str(round(valor, casas)).replace(".", ",")


def _antigo_compacto(valor, casas):
    """A forma de `report._compact`: tira zero a direita E o ponto, sem milhar."""
    return f"{valor:.{casas}f}".rstrip("0").rstrip(".").replace(".", ",")


@pytest.mark.parametrize("valor", VALORES)
@pytest.mark.parametrize("casas", (0, 1, 2, 3))
def test_a_forma_de_tres_trocas_da_o_mesmo_texto(valor, casas):
    """EIXO 1: a forma das sete auxiliares antigas, para todo valor e toda contagem de casas."""
    assert formato.numero(valor, casas) == _antigo_tres_trocas(valor, casas), (
        f"valor {valor!r} com {casas} casa(s): o modulo mudou o texto que o relatorio imprime"
    )


@pytest.mark.parametrize("valor", VALORES)
@pytest.mark.parametrize("casas", (0, 1, 2, 3))
def test_a_forma_em_linha_sem_milhar_da_o_mesmo_texto(valor, casas):
    """EIXO 1: a forma dos sitios EM LINHA -- `f"{v:.Nf}"` sem agrupamento, mais a troca do decimal.

    E a forma de `audit_checks`, `capacidade`, `ficha` e `evidence`, que nunca agruparam.

    A versao anterior deste docstring dizia que `audit_checks.robustness` e "um dos sitios que o golden
    dos documentos nao alcanca". ERRADO, e medido pela auditoria (N6): o golden ALCANCA esse sitio --
    `numero(v, 2, milhar=False)` e chamado durante a geracao dos entregaveis e produz "1,00" no dossie.
    O caso continua certo e util; a frase sobre o alcance e que estava errada, e e a mesma classe de
    imprecisao que esta serie vem fechando. Quem diz quanto do inventario o golden alcanca agora e o
    numero pinado em `tests/test_golden_documentos.py::ALCANCE_MEDIDO` (25 de 40), e nao prosa solta.
    """
    assert formato.numero(valor, casas, milhar=False) == _antigo_em_linha(valor, casas), (
        f"valor {valor!r} com {casas} casa(s), sem milhar"
    )


@pytest.mark.parametrize("valor", [v for v in VALORES if isinstance(v, int)])
def test_a_forma_do_inteiro_da_o_mesmo_texto(valor):
    """EIXO 1: `audit_report.num` e `report._fmt` para inteiro."""
    assert formato.inteiro(valor) == _antigo_milhar(valor), f"inteiro {valor!r}"


@pytest.mark.parametrize("valor", [float(v) for v in VALORES])
def test_a_forma_de_str_round_da_o_mesmo_texto_para_float(valor):
    """EIXO 1: `nivel._comma`, com `minimo=1` -- a casa decimal nunca cai, nem quando e zero.

    Para FLOAT, que e o que os tres sitios de `nivel.py` recebem. Para `int` as duas formas divergem,
    e esse e um furo declarado, com caso proprio mais abaixo.
    """
    assert formato.numero(valor, 2, milhar=False, minimo=1) == _antigo_arredonda(valor), f"float {valor!r}"


@pytest.mark.parametrize("valor", VALORES)
@pytest.mark.parametrize("casas", (1, 2))
def test_a_forma_do_compacto_da_o_mesmo_texto(valor, casas):
    """EIXO 1: `report._compact`, com `minimo=0` -- a casa decimal cai inteira quando e zero."""
    assert formato.numero(valor, casas, milhar=False, minimo=0) == _antigo_compacto(valor, casas), (
        f"valor {valor!r} com {casas} casa(s)"
    )


def test_o_percentual_nao_multiplica_por_cem():
    """EIXO 1: `percentual` recebe pontos percentuais, nao fracao.

    Motivo esperado, se falhar: alguem fez a funcao multiplicar por dentro, e metade das chamadas do
    produto -- as que ja guardam o valor multiplicado -- passou a imprimir numero cem vezes maior.
    """
    assert formato.percentual(42.0) == "42,0%"
    assert formato.percentual(0.42) == "0,4%"
    assert formato.percentual(42.0, 2) == "42,00%"


def test_as_duas_politicas_de_milhar_do_percentual_existem():
    """EIXO 1: as auxiliares agrupavam e os sitios em linha nao. Uniformizar mudaria um dos dois."""
    assert formato.percentual(1234.5, 1) == "1.234,5%"
    assert formato.percentual(1234.5, 1, milhar=False) == "1234,5%"


def test_a_data_de_saida_e_a_de_antes():
    """EIXO 1: `data` e `data_hora` escrevem o que os cinco sitios de saida escreviam."""
    momento = datetime(2026, 12, 31, 23, 45, 7)
    assert formato.data(momento) == f"{momento:%d/%m/%Y}" == "31/12/2026"
    assert formato.data_hora(momento) == f"{momento:%d/%m/%Y %H:%M}" == "31/12/2026 23:45"
    assert formato.data(date(2026, 1, 2)) == "02/01/2026"


@pytest.mark.parametrize("valor", (0, 1, 99, 100, 100.0, 1234, 1234.0, 1234.56, 0.5, -100.0, -1234.5, 99.999))
@pytest.mark.parametrize("visual", ({}, {"sufixo": "%"}, {"prefixo": "R$"}, {"sufixo": "pedidos"}))
def test_o_texto_da_meta_da_o_mesmo_texto_da_forma_antiga(valor, visual):
    """EIXO 1: `acompanhamento.number_text`, o unico sitio cujas casas sao CALCULADAS, nao recebidas.

    As tres bases sinteticas do golden nao tem meta definida, entao ele NAO passa por aqui -- medido,
    nao suposto, por `test_toda_forma_ou_e_alcancada_pelo_golden_ou_tem_caso_unitario_direto`. Este e
    o caso direto que o cobre, com o valor de antes e o de depois.

    A regra calculada e a parte delicada: zero casa quando o valor e inteiro E tem modulo de 100 para
    cima, duas casas no resto. Por isso a tabela tem 99, 100 e 100.0 lado a lado.
    """
    from safe_analytics.acompanhamento import number_text, target_text

    casas = 0 if float(valor).is_integer() and abs(valor) >= 100 else 2
    texto = _antigo_tres_trocas(valor, casas)
    sufixo = visual.get("sufixo") or ""
    prefixo = f"{visual['prefixo']} " if visual.get("prefixo") else ""
    antigo = f"{prefixo}{texto}{'%' if sufixo == '%' else f' {sufixo}' if sufixo else ''}"
    assert number_text(valor, visual) == antigo, f"valor {valor!r} com visual {visual!r}"
    assert target_text({"valor": valor, "sentido": "maior"}, visual) == f"meta ≥ {antigo}"


def test_a_fatia_da_rosca_da_o_mesmo_texto_da_forma_antiga():
    """EIXO 1: o percentual dentro da fatia da rosca, que NENHUM golden le.

    O texto e desenhado pelo matplotlib dentro do PNG, entao nem o extrator do .docx nem o do PDF o
    alcancam. Sem este caso, trocar `autopct="%1.1f%%"` mais a troca de ponto por uma funcao mudaria o
    grafico do relatorio sem nada ficar vermelho.
    """
    for parte in (0.0, 0.05, 1.0, 12.5, 33.333333, 42.3, 99.95, 100.0):
        antigo = ("%1.1f%%" % parte).replace(".", ",")
        assert fatia_da_rosca(parte) == antigo, f"fatia {parte!r}"


# ------------------------------------------------------------------------------------------------
# 1b. A TABELA DE CASAS DECIMAIS POR SITIO, pinada -- o risco que o plano nomeou.
# ------------------------------------------------------------------------------------------------

def test_a_tabela_de_casas_por_sitio_e_exata_nos_dois_sentidos():
    """Forma de arredondamento que mudou reprova NOMEANDO o sitio, mesmo sem mudar numero hoje.

    MOTIVO DESTE TESTE EXISTIR, medido e nao imaginado: a mutacao do eixo 04 (o padrao de casas de
    `perguntas._num` de 2 para 0) passava pela suite INTEIRA sem nada ficar vermelho. A tabela de
    casas era DERIVADA do fonte e nunca comparada com nada -- medicao sem igualdade nao mede.

    Agora ela e comparada nos dois sentidos: forma nova reprova, e forma declarada que sumiu reprova
    tambem. Mexer no padrao de uma auxiliar vira decisao escrita, e nao deriva calado.
    """
    from formato_sitios import FORMAS_DECLARADAS, formas_medidas

    medidas = formas_medidas()
    sobrando = {k: v for k, v in medidas.items() if FORMAS_DECLARADAS.get(k) != v}
    faltando = {k: v for k, v in FORMAS_DECLARADAS.items() if medidas.get(k) != v}
    assert not sobrando and not faltando, (
        "a tabela de casas decimais por sitio divergiu do fonte.\n"
        + "".join(f"  medido e nao declarado (ou com outra contagem): {k} -> {v}\n" for k, v in sorted(sobrando.items()))
        + "".join(f"  declarado e nao medido (ou com outra contagem): {k} -> {v}\n" for k, v in sorted(faltando.items()))
        + "\nSe a mudanca for intencional, atualize FORMAS_DECLARADAS em tests/formato_sitios.py "
          "no mesmo commit e diga no corpo da PR qual numero do relatorio muda."
    )
    # 40 -> 41 no passo 6: `mensagens._render` escreve o `#` de um ramo de plural por `formato.inteiro`.
    # 41 -> 42 no passo 7, e a conta e de MIGRACAO e nao de crescimento: sairam as duas formas de
    # `negocio._num`/`_pct`, que formatavam na GRAVACAO, e entraram tres -- as duas de
    # `mensagens._render_numero`, que formata na LEITURA pelo idioma da analise, e a de
    # `negocio._num_texto`, que atende os dois campos GRAVADOS que nao passam por mensagem.
    # 42 -> 41 na PR A2: `nivel._comma` deixou de chamar `formato` -- ele devolve ESPECIFICACAO e
    # quem escreve o numero e `mensagens._render_numero`, na leitura, com o idioma da analise. E a
    # MESMA migracao de camada que `negocio._num`/`_pct` fizeram na PR #18, e com o mesmo efeito no
    # inventario: a forma sai daqui e a escrita passa a acontecer num sitio que ja esta no inventario.
    # 41 -> 34 na E3a (mecanismo do dossie): as sete formas de `evidence.py` sairam desta tabela
    # porque o modulo deixou de chamar `formato`. Elas nao sumiram do produto -- viraram
    # ESPECIFICACAO, que e a outra familia e tem inventario proprio em `tests/test_formato_unico.py`.
    # E a MESMA migracao de camada de `negocio._num`/`_pct` (PR #18) e de `nivel._comma` (PR A2), com o
    # mesmo efeito aqui: a forma sai desta tabela e a escrita passa a acontecer em
    # `mensagens._render_numero`, que ja esta no inventario.
    # 34 -> 35 na E2b: a contagem de medidas do LEIA-ME do pacote do Power BI passou a sair por
    # `formato.numero(..., 0, milhar=False, idioma=idioma)`. Ela ja era escrita antes -- por `str()`,
    # dentro de uma f-string --, entao a forma nao e nova no produto: o que e novo e ela estar DENTRO
    # do inventario, com a escolha de agrupamento declarada. Em portugues o texto sai igual, e e por
    # isso que o golden do LEIA-ME nao se move.
    assert len(FORMAS_DECLARADAS) == 35, (
        f"{len(FORMAS_DECLARADAS)} formas; o corpo da PR e o relatorio citam este numero"
    )


def test_os_sitios_que_nenhuma_lista_nomeou_continuam_no_inventario():
    """Os sitios que a derivacao achou e que nenhuma lista a mao tinha, conferidos como DADO.

    Nenhuma lista escrita a mao sobreviveu nesta serie -- nem a do plano, nem a da revisao do plano.
    Os nove sitios de `ACHADOS_PELA_DERIVACAO` sao o resto: `joins.preview_join`,
    `nivel.preview_level` e as oito linhas de `report.py` alem do auxiliar `_fmt`.

    Este caso nao prova completude -- isso e a varredura com a particao total. Ele prende a MEMORIA
    de que a derivacao foi quem achou, de um jeito que reprova: se um destes sitios sair da tabela
    pinada, o registro fica vermelho em vez de virar nota historica errada.
    """
    from formato_sitios import ACHADOS_PELA_DERIVACAO, FORMAS_DECLARADAS

    presentes = {(arquivo, dono) for arquivo, dono, *_resto in FORMAS_DECLARADAS}
    sumidos = sorted(set(ACHADOS_PELA_DERIVACAO) - presentes)
    assert not sumidos, (
        "sitio(s) achado(s) pela derivacao que sairam da tabela pinada:\n"
        + "".join(f"  {a}:{d} -- {ACHADOS_PELA_DERIVACAO[(a, d)]}\n" for a, d in sumidos)
        + "Se a saida foi intencional, tire a entrada daqui no mesmo commit; se nao foi, o sitio "
          "deixou de passar pelo modulo de formato."
    )
    assert len(ACHADOS_PELA_DERIVACAO) == 8, (
        f"{len(ACHADOS_PELA_DERIVACAO)} sitios registrados; o corpo da PR cita este numero"
    )
    for (arquivo, dono), motivo in ACHADOS_PELA_DERIVACAO.items():
        assert (RAIZ / arquivo).exists(), f"{arquivo}: registro para arquivo que sumiu"
        assert len(motivo) > 30, f"{arquivo}:{dono}: motivo curto demais"


# Quais padroes de casas sao VIVOS (algum sitio os usa) e quais sao MORTOS (todo sitio passa o valor).
#
# O plano pareou `perguntas._num` (padrao 2) com `negocio._num` (padrao 0) como o risco de unificar
# errado. Medido, os dois lados NAO sao simetricos: o de `negocio` esta vivo e o de `perguntas` esta
# morto. Entao a mutacao de um reprova e a do outro e mutante equivalente -- nao e falta de guarda.
PADRAO_VIVO = {
    # 15 -> 14 no passo 6, e a conta esta medida: `negocio._rfm` formatava `lost[5]` DUAS vezes
    # (`_num(lost[5])` em dois pedacos da mesma frase, concatenados). Com a frase vindo do catalogo, o
    # valor e formatado uma vez e a mensagem interpola `{num_dias}` nos dois lugares. Uma chamada a
    # menos, o mesmo texto -- e o golden afirma que o texto e o mesmo.
    #
    # 14 -> 12 no passo 7, e as duas que sairam estao medidas: os dois sitios de `negocio.py` que
    # escrevem TEXTO GRAVADO e nao passam por mensagem (o sufixo do painel de nota e o aviso de papel)
    # passaram a chamar `_num_texto`, porque `_num` agora devolve ESPECIFICACAO. O padrao de 0 casas
    # continua vivo nos dois lados, e por isso os dois aparecem nesta tabela.
    ("negocio.py", "_num"): 12,
    # 2 -> 1 na PR D: o sufixo do painel de nota ("de 5") virou chave de catalogo
    # (`painel.unidade.escala`) com o numero como ESPECIFICACAO, entao ele nao passa mais por
    # `_num_texto`. O que sobra e o aviso de papel, que e do relatorio completo e esta fora do recorte
    # deste passo.
    ("negocio.py", "_num_texto"): 1,
    # `_br` virou `_num` na E3a, e a contagem NAO se mexeu: eram nove chamadas de um argumento so e
    # sao nove. A diferenca e de CAMADA e nao de numero -- `_br` devolvia a string ja formatada e
    # `_num` devolve ESPECIFICACAO, que `mensagens._render_numero` escreve na leitura, no idioma da
    # analise. O padrao de duas casas continua vivo, e e por isso que a linha continua nesta tabela:
    # quem escrever uma chamada nova sem `casas` continua ganhando duas, e isso continua medido.
    ("evidence.py", "_num"): 9,
    ("audit_report.py", "num"): 75,
}
PADRAO_MORTO = {
    ("perguntas.py", "_num"): "os 82 sitios de chamada passam `digits` explicito",
    ("insights.py", "_num"): "os 8 sitios de chamada passam `digits` explicito",
    ("acompanhamento.py", "number_text"): "as 5 chamadas passam o visual, e as casas sao CALCULADAS "
                                          "dentro da funcao, nao recebidas",
}


@pytest.mark.parametrize("modulo,funcao", sorted(PADRAO_VIVO) + sorted(PADRAO_MORTO))
def test_quais_padroes_de_casas_sao_vivos_e_quais_sao_mortos(modulo, funcao):
    """O risco do plano, medido por sitio de chamada em vez de assumido simetrico.

    Se um padrao MORTO ficar vivo (alguem escreve uma chamada sem `digits`), este caso reprova -- e a
    pessoa fica sabendo que acabou de dar comportamento a um numero que nao tinha nenhum. Se um padrao
    VIVO ficar morto, reprova tambem: a contagem deixou de descrever o repositorio.
    """
    import ast

    arvore = ast.parse((RAIZ / "src" / "safe_analytics" / modulo).read_text(encoding="utf-8"))
    sem_argumento = [no.lineno for no in ast.walk(arvore)
                     if isinstance(no, ast.Call) and isinstance(no.func, ast.Name)
                     and no.func.id == funcao and len(no.args) == 1 and not no.keywords]
    chave = (modulo, funcao)
    if chave in PADRAO_VIVO:
        assert len(sem_argumento) == PADRAO_VIVO[chave], (
            f"{modulo}:{funcao} tem {len(sem_argumento)} chamada(s) usando o padrao e declarei "
            f"{PADRAO_VIVO[chave]} (linhas {sem_argumento[:8]})"
        )
    else:
        assert not sem_argumento, (
            f"{modulo}:{funcao} esta declarado como padrao MORTO ({PADRAO_MORTO[chave]}) e ganhou "
            f"chamada(s) sem argumento nas linhas {sem_argumento}. O padrao acabou de ficar vivo: ou a "
            "chamada passa `digits`, ou a declaracao muda e o padrao precisa de caso proprio."
        )


# ------------------------------------------------------------------------------------------------
# 2. en-US existe, esta definido, e nada do produto o usa ainda.
# ------------------------------------------------------------------------------------------------

def test_os_dois_idiomas_tem_a_convencao_completa():
    """Idioma sem algum dos nove campos daria texto vazio no lugar do separador, calado.

    NOVE, e o numero agora e CONFERIDO. Este docstring dizia "sete campos" desde o passo 5 e o
    repositorio tinha OITO (`csv_bom` nunca entrou na conta), porque nada media: numero narrado sem
    nada que o sustente e a classe de defeito que esta serie vem fechando, e ele estava dentro da
    propria guarda de completude da convencao. Com o `agrupa_sempre` do passo 7 sao nove, e a contagem
    passa a reprovar quando divergir.

    O campo novo e `bool`, e por isso a conferencia separa texto de decisao: `False` E um valor
    declarado, e exigir que ele seja "preenchido" reprovaria no legitimo.
    """
    assert set(formato.CONVENCOES) == {"pt-BR", "en-US"}
    for idioma, modo in formato.CONVENCOES.items():
        for campo in formato.Convencao._fields:
            valor = getattr(modo, campo)
            assert valor is not None, f"{idioma}: campo {campo} ausente"
            if isinstance(valor, str):
                assert valor != "", f"{idioma}: campo {campo} vazio"
            else:
                assert isinstance(valor, bool), f"{idioma}: campo {campo} nao e texto nem decisao"
    assert len(formato.Convencao._fields) == 9, (
        f"a convencao tem {len(formato.Convencao._fields)} campos; o corpo da PR cita este numero"
    )


@pytest.mark.parametrize("valor,casas,esperado", [
    (1234.56, 2, "1,234.56"), (0.5, 1, "0.5"), (13449529.68, 2, "13,449,529.68"),
    (-1234.56, 2, "-1,234.56"), (100.0, 0, "100"),
])
def test_en_us_escreve_o_numero_na_convencao_americana(valor, casas, esperado):
    assert formato.numero(valor, casas, idioma="en-US") == esperado


def test_en_us_escreve_a_data_na_convencao_americana():
    """O dia 31 e escolha: com dia <= 12 as duas ordens dao data valida e o erro passaria plausivel."""
    momento = datetime(2026, 12, 31, 23, 45, 7)
    assert formato.data(momento, idioma="en-US") == "12/31/2026"
    assert formato.data(momento) == "31/12/2026"
    assert formato.data_hora(momento, idioma="en-US") == "12/31/2026 23:45"


def test_en_us_mantem_o_relogio_de_24_horas():
    """DECISAO, nao esquecimento: `%I:%M %p` imprimiria "PM", texto de interface, e isso e o passo 6."""
    assert "%p" not in formato.CONVENCOES["en-US"].data_hora
    assert "%I" not in formato.CONVENCOES["en-US"].data_hora
    assert formato.CONVENCOES["en-US"].data_hora.endswith("%H:%M")


# ------------------------------------------------------------------------------------------------
# 2b. AS DUAS NAO-MUDANCAS DELIBERADAS DO PASSO 7, presas por teste para ninguem "consertar" depois.
#
# Nenhuma das duas muda uma linha do produto. Elas existem AQUI, como caso executavel e docstring
# datada, porque "decidimos manter" guardado so na memoria de quem decidiu e exatamente o que a
# proxima pessoa desfaz de boa-fe, achando que esta consertando um descuido.
# ------------------------------------------------------------------------------------------------

def test_o_carimbo_utc_e_iso_nos_dois_idiomas_por_decisao():
    """DECISAO DO DONO, 2026-12-15, NAO-MUDANCA DELIBERADA: o carimbo tecnico segue ISO em todo idioma.

    A pergunta aberta desde o passo 5 era "o carimbo UTC se localiza em `en-US`?". A resposta e NAO:
    ele e CARIMBO TECNICO, nao data de leitura, e o `UTC` escrito ao lado ja diz que nao e hora local.
    Localiza-lo daria `12/31/2026 23:45:07` em ingles -- outra ordem, sem ganho nenhum para quem le, e
    um instante que deixa de ser ordenavel como texto.

    O campo ja era igual nos dois idiomas em `81b789b`, com o comentario "provisorio e declarado" ao
    lado. O que muda nesta PR e o STATUS: sai o provisorio, entra a decisao datada, e este caso fica
    vermelho se alguem trocar a forma de um dos dois lados.

    Motivo esperado, se falhar: alguem "corrigiu" `en-US` para `%m/%d/%Y` ou para `%I:%M %p`.
    """
    assert formato.CONVENCOES["en-US"].carimbo == formato.CONVENCOES["pt-BR"].carimbo == "%Y-%m-%d %H:%M:%S"
    # E a forma e ISO de verdade: ano primeiro, com quatro digitos, e segundo no fim.
    momento = datetime(2026, 12, 31, 23, 45, 7)
    for idioma in sorted(formato.CONVENCOES):
        assert formato.carimbo_utc(momento, idioma=idioma) == "2026-12-31 23:45:07", idioma
    # E O STATUS MUDOU NO FONTE, nos dois runtimes: ate `81b789b` os dois modulos declaravam o campo
    # como "PROVISORIO E DECLARADO". Palavra de status que sobrevive a decisao e convite para a proxima
    # pessoa reabrir o assunto, entao ela sai e a data entra no lugar.
    for arquivo in (RAIZ / "src" / "safe_analytics" / "formato.py",
                    RAIZ / "frontend" / "src" / "formato.js"):
        fonte = arquivo.read_text(encoding="utf-8")
        # A FORMA EXATA do status antigo, e nao a palavra solta: os dois modulos CONTAM a historia do
        # campo ("nao e mais o valor provisorio que este comentario declarava ate 81b789b"), e proibir a
        # palavra proibiria contar a historia. O que nao pode voltar e a DECLARACAO.
        assert "PROVISORIO E DECLARADO" not in fonte.upper(), (
            f"{arquivo.name} voltou a declarar a convencao como provisoria; a decisao de 2026-12-15 "
            "fechou o assunto do carimbo"
        )
        assert "2026-12-15" in fonte, f"{arquivo.name} nao cita a data da decisao"


# ------------------------------------------------------------------------------------------------
# 2c. O AGRUPAMENTO DE MILHAR E CONVENCAO DE IDIOMA (decisao do dono, 2026-12-15).
#
# ESTAS DUAS PROVAS SAO A INVERSAO das duas caracterizacoes do primeiro commit desta PR, que afirmavam
# o contrario -- `en-US` nao agrupava com `milhar=False` e a `Convencao` tinha sete campos -- e ficavam
# verdes na `main`. A ordem fica provada pelo historico e a inversao aparece no diff.
#
# POR QUE NAO `xfail`: o CI entrega o JUnit XML a `scripts/trava_ci.py`, que reprova QUALQUER
# `<skipped>` nomeando o caso, e o pytest grava `xfail` como `<skipped type="pytest.xfail">`. Prova de
# ordem por `xfail` deixaria o CI vermelho por construcao. Caracterizacao invertida nao precisa de
# marca nenhuma e deixa a ordem no historico.
# ------------------------------------------------------------------------------------------------

def test_o_agrupamento_de_milhar_vem_da_convencao_do_idioma():
    """`milhar=False` diz que AQUELE SITIO nao agrupa; a convencao do idioma tem a ultima palavra.

    Os sitios do produto que passam `milhar=False` existem porque a forma antiga de cada um nunca
    agrupava, e em ingles isso entregava `1234.5` dentro de frase inglesa -- numero grande sem
    agrupamento, que em `en-US` se le como erro de digitacao. A decisao do dono e que o agrupamento
    passa a ser convencao de IDIOMA, por uma porta so (`Convencao.agrupa_sempre`, honrada dentro de
    `formato.agrupamento`), e nenhum deles muda.

    QUANTOS SAO NAO SE ESCREVE AQUI: ate `d7c797c` esta linha dizia "os 21 sitios" e a derivacao por
    `ast` mediu outro numero, porque a PR do catalogo de mensagens migrou dois sitios de camada. A
    contagem, por sentido e por modulo, esta pinada em `tests/test_formato_unico.py`.

    Motivo esperado, se falhar: alguem tirou o `modo.agrupa_sempre` de `agrupamento`, ou mexeu no campo
    de um dos dois idiomas. Nos dois casos o ingles volta a entregar numero grande sem agrupamento.
    """
    assert formato.numero(1234.5, 1, milhar=False, idioma="en-US") == "1,234.5"
    assert formato.percentual(1234.5, 1, milhar=False, idioma="en-US") == "1,234.5%"
    # E EM PORTUGUES NADA MUDA, que e o que esta PR nao faz em nenhum commit: a convencao do `pt-BR` e
    # falsa, entao o sitio continua mandando.
    assert formato.numero(1234.5, 1, milhar=False) == "1234,5"
    assert formato.percentual(1234.5, 1, milhar=False) == "1234,5%"
    # E com `milhar=True` os dois idiomas agrupam, como sempre agruparam.
    assert formato.numero(1234.5, 1) == "1.234,5"
    assert formato.numero(1234.5, 1, idioma="en-US") == "1,234.5"


def test_a_convencao_declara_o_agrupamento_nos_dois_idiomas():
    """O campo existe nos dois, com o valor de cada um afirmado -- e SEM padrao na classe.

    Padrao faria um idioma novo herdar o agrupamento do portugues calado, e a pergunta nunca seria
    feita. Sem padrao, quem acrescentar `de-DE` tem de dizer o que ele faz.

    Motivo esperado, se falhar: o campo sumiu de um dos dois lados, ou ganhou padrao.
    """
    assert formato.Convencao._fields == ("milhar", "decimal", "data", "data_hora", "carimbo",
                                         "csv_separador", "csv_decimal", "csv_bom", "agrupa_sempre")
    assert formato.Convencao._field_defaults == {}, (
        "a convencao ganhou padrao; idioma novo passaria a herdar escolha em silencio"
    )
    assert formato.CONVENCOES["pt-BR"].agrupa_sempre is False
    assert formato.CONVENCOES["en-US"].agrupa_sempre is True


# ------------------------------------------------------------------------------------------------
# 2d. O TERCEIRO ESTADO DE `milhar`: o sitio que nao escreve grandeza (decisao do Mestre, 2026-12-17).
#
# O defeito que ele conserta foi MEDIDO pela PR C: com o catalogo `en-US` no lugar, o ano saia
# `Jan/2,025` no documento entregue. A regra ja estava escrita em TRES sitios do produto -- "`2.024` nao
# e ano em lingua nenhuma" -- e o caminho ingles nao a honrava, porque `milhar=False` colapsava duas
# intencoes e `agrupa_sempre` sobrepunha as duas.
# ------------------------------------------------------------------------------------------------

def test_o_terceiro_estado_de_milhar_nao_agrupa_em_idioma_nenhum():
    """`NUNCA` e o estado que NENHUMA convencao sobrepoe, afirmado nos dois idiomas por valor.

    E A DIFERENCA COM `False` NA MESMA ASSERCAO, de proposito: os dois sao "nao agrupa" em portugues e
    so se separam em `en-US`. Afirmar so `NUNCA` deixaria passar uma implementacao que tratasse os dois
    iguais -- e tratar os dois iguais E o defeito.

    Motivo esperado, se falhar: alguem fez `NUNCA` passar pela mesma porta de `False`, e o ano voltou a
    agrupar em ingles; ou fez `False` virar `NUNCA`, e o `+14,774.7%` do aceite (h) parou de sair.
    """
    for idioma in sorted(formato.CONVENCOES):
        assert formato.numero(2024, 0, milhar=formato.NUNCA, idioma=idioma) == "2024", idioma
        assert formato.numero(1234.5, 1, milhar=formato.NUNCA, idioma=idioma) in ("1234,5", "1234.5"), idioma
    # E O MESMO VALOR, no MESMO idioma, pelos dois estados: em `en-US` eles divergem, e e essa
    # divergencia que separa os dois sentidos.
    assert formato.numero(2024, 0, milhar=formato.NUNCA, idioma="en-US") == "2024"
    assert formato.numero(2024, 0, milhar=False, idioma="en-US") == "2,024"
    # E em portugues os dois coincidem, que e por que o defeito nunca apareceu no entregue de hoje.
    assert formato.numero(2024, 0, milhar=formato.NUNCA) == formato.numero(2024, 0, milhar=False) == "2024"
    # `percentual` herda por chamar `numero`, e isso e afirmado e nao suposto.
    assert formato.percentual(2024, 0, milhar=formato.NUNCA, idioma="en-US") == "2024%"
    assert formato.percentual(2024, 0, milhar=False, idioma="en-US") == "2,024%"


def test_agrupamento_recusa_valor_fora_dos_tres_estados():
    """Valor fora dos tres ESTOURA, como idioma desconhecido estoura -- e pelo mesmo motivo.

    Sem a recusa, `milhar="nuncaa"` e um texto nao vazio, logo verdadeiro, e `milhar or ...` o leria
    como "agrupa sempre": um erro de digitacao no sitio ligaria o agrupamento em TODO idioma, calado, e
    com a cara de quem pediu o contrario. `1` e `0` tambem sao recusados, e nao lidos como booleano.

    Motivo esperado, se falhar: alguem trocou a comparacao por verdade do valor, ou tirou a recusa.
    """
    for ruim in ("nuncaa", "NUNCA", "", 1, 0, None, 1.0):
        with pytest.raises(ValueError, match="Agrupamento de milhar desconhecido"):
            formato.numero(1234.5, 1, milhar=ruim)
    # E os tres validos NAO estouram, nos dois idiomas -- recusa que recusa tudo reprova no legitimo.
    for bom in formato.MILHAR:
        for idioma in sorted(formato.CONVENCOES):
            formato.numero(1234.5, 1, milhar=bom, idioma=idioma)
    assert formato.MILHAR == (True, False, formato.NUNCA)
    # E A COMPARACAO COM `NUNCA` E POR VALOR E NAO POR IDENTIDADE: o estado chega do JSON do cofre, e
    # `json.loads` devolve um `str` NOVO. Com `is`, o ano gravado reprovaria no legitimo -- e o caso
    # abaixo e a cena exata, com o texto vindo de fora do interpretador.
    de_fora = json.loads('{"milhar": "nunca"}')["milhar"]
    assert de_fora is not formato.NUNCA and de_fora == formato.NUNCA
    assert formato.numero(2024, 0, milhar=de_fora, idioma="en-US") == "2024"


def test_idioma_desconhecido_estoura_em_vez_de_cair_no_padrao():
    """Cair no padrao mostraria numero em portugues para quem pediu outra lingua, com cara de certo."""
    for chamada in (lambda: formato.numero(1.5, 2, idioma="de-DE"),
                    lambda: formato.inteiro(1, idioma="de-DE"),
                    lambda: formato.percentual(1.5, idioma="de-DE"),
                    lambda: formato.data(date(2026, 1, 1), idioma="de-DE"),
                    lambda: formato.data_hora(datetime(2026, 1, 1), idioma="de-DE"),
                    lambda: formato.dialeto_csv("de-DE")):
        with pytest.raises(ValueError, match="de-DE"):
            chamada()


# ------------------------------------------------------------------------------------------------
# 3. O dialeto de CSV: as tres escolhas, uma asercao por escolha, nos dois idiomas.
# ------------------------------------------------------------------------------------------------

def test_o_dialeto_de_hoje_nao_muda():
    """O pacote do Power BI continua saindo igual: `;`, decimal com virgula e BOM.

    O passo 2 unificou isto e o passo 5 nao mexe nele. Se este caso ficar vermelho, um arquivo que ja
    foi entregue a clientes passou a abrir diferente no Excel.
    """
    dialeto = formato.dialeto_csv()
    assert dialeto.separador == ";"
    assert dialeto.decimal == ","
    assert dialeto.bom is True
    assert formato.dialeto_csv("pt-BR") == dialeto, "o padrao tem de ser pt-BR"


def test_o_dialeto_en_us_tem_as_tres_escolhas_declaradas():
    """As tres escolhas de `en-US`, cada uma afirmada, mesmo que nada as use ainda."""
    dialeto = formato.dialeto_csv("en-US")
    # 1. SEPARADOR: virgula, que e o separador de lista do Excel em ingles.
    assert dialeto.separador == ","
    # 2. DECIMAL: ponto.
    assert dialeto.decimal == "."
    # 3. BOM: SIM, e isto e decisao e nao copia do pt-BR. O BOM diz ao Excel que o arquivo e UTF-8, e
    #    sem ele o Excel de QUALQUER idioma abre acento quebrado. Ele e marca de codificacao, nao
    #    convencao de locale -- das tres escolhas, duas mudam com o idioma e esta nao muda.
    assert dialeto.bom is True


def test_o_separador_do_csv_nunca_colide_com_o_decimal():
    """Separador igual ao decimal partiria toda celula numerica em duas. Vale para idioma novo."""
    for idioma in formato.CONVENCOES:
        dialeto = formato.dialeto_csv(idioma)
        assert dialeto.separador != dialeto.decimal, f"{idioma}: separador e decimal iguais"


# ------------------------------------------------------------------------------------------------
# 4. As duas implementacoes: mesma API, e concordancia medida.
# ------------------------------------------------------------------------------------------------

sem_node = pytest.mark.skipif(shutil.which("node") is None, reason="node indisponivel")


def _rodar_no_node(tmp_path, corpo: str, dados) -> object:
    """Roda um pedaco de JavaScript contra o modulo de verdade e devolve o JSON que ele imprime.

    Os dados vao por ARQUIVO e nao por argumento: a tabela cruzada tem mais de mil casos, e o Windows
    reprova linha de comando longa com "o nome do arquivo ou a extensao e muito grande" -- o que
    parece defeito do teste e e limite do sistema.
    """
    entrada = tmp_path / "casos.json"
    entrada.write_text(json.dumps(dados), encoding="utf-8")
    script = tmp_path / "prova.mjs"
    script.write_text(
        f'import * as formato from "{MODULO_JS}";\n'
        'import { readFileSync } from "node:fs";\n'
        'const casos = JSON.parse(readFileSync(process.argv[2], "utf-8"));\n'
        f"{corpo}\n",
        encoding="utf-8")
    saida = subprocess.run(["node", str(script), str(entrada)], capture_output=True, text=True,
                           check=True, encoding="utf-8").stdout
    return json.loads(saida)


def _superficie_do_python() -> dict[str, str]:
    """Os nomes publicos DEFINIDOS em `formato.py`, com o tipo de cada um.

    `dir()` entrega tambem o que o modulo IMPORTOU (`date`, `datetime`, `NamedTuple`, `annotations`), e
    esses nao sao superficie dele. O filtro e por procedencia e nao por lista: callable ou classe conta
    so quando `__module__` e o proprio modulo; o resto, sem `__module__`, e constante.
    """
    from formato_sitios import CONSTANTE, FUNCAO

    achados: dict[str, str] = {}
    for nome in dir(formato):
        if nome.startswith("_"):
            continue
        valor = getattr(formato, nome)
        procedencia = getattr(valor, "__module__", None)
        if procedencia is not None and procedencia != formato.__name__:
            continue  # importado, nao e superficie deste modulo
        achados[nome] = FUNCAO if callable(valor) else CONSTANTE
    return achados


@sem_node
def test_as_duas_implementacoes_compartilham_a_mesma_superficie(tmp_path):
    """A TESTEMUNHA DE EQUIVALENCIA, e ela ALCANCA CONSTANTE -- achado da auditoria da PR do ano.

    ATE `248de9b` ELA COMPARAVA SEIS NOMES DE FUNCAO, POR SUBCONJUNTO. Medido por mutacao: tirar
    `NUNCA` do lado JavaScript, ou desexportar `agrupamento`, deixava os cinco modulos que leem
    `formato.js` VERDES -- o unico vermelho vinha de um caso avulso, e nao desta tabela. O nome dela
    prometia "a mesma API" e o que ela media eram seis nomes de uma API que ja tinha treze. Assercao
    que nao pode disparar e pior que ausencia, porque e citada como cobertura.

    AGORA SAO TRES PERGUNTAS, e as tres sao sobre a TABELA:

      1. toda entrada de `SUPERFICIE_COMPARTILHADA` existe NOS DOIS lados, com o MESMO tipo;
      2. a superficie de cada lado e a tabela mais `SO_NUM_RUNTIME`, e nada alem -- particao TOTAL,
         entao nome novo de um lado so obriga uma decisao em vez de entrar calado;
      3. toda CONSTANTE da tabela tem o mesmo VALOR nos dois runtimes.

    Motivo esperado, se falhar: um nome nasceu ou sumiu de um dos lados, mudou de tipo, ou uma
    constante divergiu de valor. O `camelCase` tambem reprova aqui, que era o motivo original.
    """
    from formato_sitios import API, CONSTANTE, FUNCAO, SO_NUM_RUNTIME, SUPERFICIE_COMPARTILHADA

    do_js = dict(_rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(Object.keys(formato).map((k) => '
        '[k, typeof formato[k] === "function" ? "funcao" : "constante"])));',
        []))
    do_py = _superficie_do_python()

    # 1. A TABELA EXISTE NOS DOIS, com o mesmo tipo.
    for nome, tipo in sorted(SUPERFICIE_COMPARTILHADA.items()):
        assert do_js.get(nome) == tipo, (
            f"`{nome}` esta declarado como {tipo} e o lado JavaScript entrega {do_js.get(nome)!r}"
        )
        assert do_py.get(nome) == tipo, (
            f"`{nome}` esta declarado como {tipo} e o lado Python entrega {do_py.get(nome)!r}"
        )

    # 2. A PARTICAO DE CADA LADO E TOTAL: tabela + o que e declarado de um lado so, e nada alem.
    permitido = set(SUPERFICIE_COMPARTILHADA) | set(SO_NUM_RUNTIME)
    assert set(do_js) - permitido == set(), (
        f"nome(s) novo(s) so no JavaScript: {sorted(set(do_js) - permitido)}. Declare em "
        "`SUPERFICIE_COMPARTILHADA` (e crie o gemeo) ou em `SO_NUM_RUNTIME`, com motivo."
    )
    assert set(do_py) - permitido == set(), (
        f"nome(s) novo(s) so no Python: {sorted(set(do_py) - permitido)}. Mesma decisao."
    )
    # E o que esta em `SO_NUM_RUNTIME` existe EM EXATAMENTE UM lado -- senao a declaracao mente.
    for nome, motivo in sorted(SO_NUM_RUNTIME.items()):
        assert (nome in do_py) != (nome in do_js), (
            f"`{nome}` esta declarado como de um runtime so e aparece em "
            f"{'ambos' if nome in do_py and nome in do_js else 'nenhum'}"
        )
        assert len(motivo) > 60, f"{nome}: motivo curto demais"
    # E `API` continua sendo SUBCONJUNTO da superficie: duas listas que discordam deixam uma sem dono.
    assert API <= set(SUPERFICIE_COMPARTILHADA)

    # 3. AS CONSTANTES TEM O MESMO VALOR. E aqui que `NUNCA` e `MILHAR` ficam presos pela tabela.
    constantes = sorted(n for n, t in SUPERFICIE_COMPARTILHADA.items() if t == CONSTANTE)
    valores_js = _rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(Object.fromEntries(casos.map((k) => [k, formato[k]]))));',
        constantes)
    for nome in constantes:
        esperado = getattr(formato, nome)
        if nome == "CONVENCOES":
            esperado = {idioma: dict(modo._asdict()) for idioma, modo in esperado.items()}
        elif isinstance(esperado, tuple):
            esperado = list(esperado)
        assert valores_js[nome] == esperado, (
            f"a constante `{nome}` divergiu entre os runtimes: js {valores_js[nome]!r}, python "
            f"{esperado!r}"
        )


@sem_node
def test_os_tres_estados_de_milhar_sao_distintos_e_concordam_nos_dois_runtimes(tmp_path):
    """A NAO-DEGENERESCENCIA da tabela, e ela fecha o terceiro eixo da bateria.

    As duas perguntas de cima comparam os dois lados. Elas NAO pegariam um colapso SIMETRICO: se
    alguem fizesse `NUNCA` valer `false` nos DOIS runtimes, os dois continuariam concordando -- e os
    dois estariam errados juntos. Entao a tabela tambem afirma que os tres estados sao MUTUAMENTE
    DISTINTOS de cada lado, e que a porta responde diferente para `False` e para `NUNCA` num idioma que
    agrupa sempre.

    A comparacao e sobre o PRODUTO CARTESIANO tres estados x dois idiomas, nos dois motores: seis
    respostas de cada lado, comparadas por igualdade.

    Motivo esperado, se falhar: alguem colapsou dois dos tres estados (nos dois lados ou em um), ou a
    porta de um dos runtimes parou de ler a convencao do idioma.
    """
    from formato_sitios import MILHAR_ESPERADO

    assert list(formato.MILHAR) == MILHAR_ESPERADO, (
        f"os tres estados de `milhar` mudaram: {formato.MILHAR}"
    )
    # DISTINTOS, dos dois lados. `True`/`False`/`"nunca"` nao podem colapsar nem por valor nem por tipo.
    distintos_js = _rodar_no_node(
        tmp_path,
        'const m = formato.MILHAR;\n'
        'console.log(JSON.stringify([new Set(m.map((x) => `${typeof x}:${x}`)).size, m.length]));',
        [])
    assert distintos_js == [3, 3], (
        f"o lado JavaScript nao tem tres estados distintos: {distintos_js}"
    )
    assert len({f"{type(x).__name__}:{x}" for x in formato.MILHAR}) == len(formato.MILHAR) == 3, (
        f"o lado Python nao tem tres estados distintos: {formato.MILHAR}"
    )
    # E A PORTA CONCORDA no produto cartesiano, afirmada por VALOR e nao por tipo.
    casos = [{"m": m, "i": idioma} for m in MILHAR_ESPERADO for idioma in sorted(formato.CONVENCOES)]
    js = _rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(casos.map((c) => '
        'formato.agrupamento(c.m, formato.convencao(c.i)))));',
        casos)
    py = [formato.agrupamento(c["m"], formato.CONVENCOES[c["i"]]) for c in casos]
    assert js == py, f"a porta divergiu entre os runtimes: js {js}, python {py}"
    # E A RESPOSTA DISCRIMINA: num idioma que agrupa sempre, `False` e `NUNCA` dao respostas OPOSTAS.
    agrupa = next(i for i, m in formato.CONVENCOES.items() if m.agrupa_sempre)
    assert formato.agrupamento(False, formato.CONVENCOES[agrupa]) is True
    assert formato.agrupamento(formato.NUNCA, formato.CONVENCOES[agrupa]) is False
    assert js[casos.index({"m": False, "i": agrupa})] is True
    assert js[casos.index({"m": formato.NUNCA, "i": agrupa})] is False


@sem_node
def test_o_agrupamento_por_idioma_concorda_nos_dois_runtimes(tmp_path):
    """(h) DO ACEITE: um lado da convencao sem o campo reprova NOMEANDO o idioma.

    O campo nasce nos DOIS runtimes de proposito, e o motivo esta medido nesta mesma serie: o `milhar`
    de `percentual` existiu em Python e nao em JavaScript durante dois passos inteiros, com a promessa
    "a mesma API" valendo no formato em que ela era medida (por nome). Aqui a comparacao e por VALOR do
    campo e por TEXTO do numero, rodada de verdade no `node`.
    """
    campos = _rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(Object.fromEntries(Object.entries(formato.CONVENCOES)'
        '.map(([k, v]) => [k, v.agrupa_sempre]))));',
        [])
    assert campos == {idioma: modo.agrupa_sempre for idioma, modo in formato.CONVENCOES.items()}, (
        f"as convencoes divergem no agrupamento: js {campos}, python "
        f"{ {i: m.agrupa_sempre for i, m in formato.CONVENCOES.items()} }"
    )
    # E o TEXTO, no regime em que o campo muda alguma coisa.
    casos = [{"idioma": idioma, "v": 1234.5, "casas": 1} for idioma in sorted(formato.CONVENCOES)]
    js = _rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(casos.map((c) => formato.numero(c.v, c.casas, '
        "{ milhar: false, idioma: c.idioma }))));",
        casos)
    py = [formato.numero(c["v"], c["casas"], milhar=False, idioma=c["idioma"]) for c in casos]
    assert js == py == ["1,234.5", "1234,5"], f"node {js} != python {py}"


@sem_node
def test_o_terceiro_estado_de_milhar_concorda_nos_dois_runtimes(tmp_path):
    """O ESTADO NOVO NASCE NOS DOIS RUNTIMES, e a concordancia e medida e nao prometida.

    O motivo e o de sempre nesta serie, e ele e medido: o `milhar` de `percentual` existiu em Python e
    nao em JavaScript durante dois passos inteiros, porque "a mesma API" era conferida por NOME. Aqui a
    comparacao e pelo VALOR da constante e pelo TEXTO que cada motor escreve, nos dois idiomas, rodada
    de verdade no `node`.

    A TELA AINDA NAO TEM CONSUMIDOR do estado novo, e e justamente por isso que ele precisa deste caso:
    campo que existe de um lado so fica invisivel ate alguem medir.

    Motivo esperado, se falhar: o estado nasceu de um lado so, mudou de texto num dos dois, ou a porta
    de um dos lados parou de separar `NUNCA` de `false`.
    """
    constante = _rodar_no_node(tmp_path, 'console.log(JSON.stringify(formato.NUNCA));', [])
    assert constante == formato.NUNCA, f"a constante divergiu: js {constante!r}, python {formato.NUNCA!r}"
    casos = [{"idioma": idioma, "v": 2024, "casas": 0} for idioma in sorted(formato.CONVENCOES)]
    js = _rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(casos.map((c) => [formato.numero(c.v, c.casas, '
        "{ milhar: formato.NUNCA, idioma: c.idioma }), formato.numero(c.v, c.casas, "
        "{ milhar: false, idioma: c.idioma })])));",
        casos)
    py = [[formato.numero(c["v"], c["casas"], milhar=formato.NUNCA, idioma=c["idioma"]),
           formato.numero(c["v"], c["casas"], milhar=False, idioma=c["idioma"])] for c in casos]
    # `en-US` vem antes de `pt-BR` na ordem alfabetica: em ingles os dois estados DIVERGEM (e essa
    # divergencia e o conserto), em portugues eles coincidem (e essa coincidencia e o nao-efeito).
    assert js == py == [["2024", "2,024"], ["2024", "2024"]], f"node {js} != python {py}"
    # E A RECUSA TAMBEM E DOS DOIS LADOS: valor fora dos tres estoura no `node` do mesmo jeito.
    recusou = _rodar_no_node(
        tmp_path,
        'let fora = false;\n'
        'try { formato.numero(1234.5, 1, { milhar: "nuncaa" }); } catch (e) '
        '{ fora = e.message.includes("Agrupamento de milhar desconhecido"); }\n'
        'console.log(JSON.stringify(fora));',
        [])
    assert recusou is True, (
        "o lado JavaScript nao recusa `milhar` fora dos tres estados; la um texto qualquer e "
        "verdadeiro e agruparia sempre, calado"
    )


# Empates exatos em binario, onde os tres motores (Python, `Intl` e `toFixed`) discordam. Ficam FORA
# da tabela de concordancia e ganham caso proprio logo abaixo.
EMPATES = ((0.5, 0), (2.5, 0), (-0.5, 0), (-2.5, 0), (1234.5, 0), (-1234.5, 0), (0.125, 2),
           (-0.125, 2), (2.675, 2), (1.005, 2), (0.15, 1), (0.25, 1), (0.35, 1), (-0.25, 1),
           (1.0625, 3))


def _empate(valor, casas) -> bool:
    """O valor cai exatamente no meio da ultima casa? Entao os motores podem divergir."""
    return (valor, casas) in EMPATES


@sem_node
def test_os_dois_motores_concordam_fora_do_empate_exato(tmp_path):
    """EIXO 3: a mesma tabela de valores pelos dois motores, nos dois idiomas.

    O que isto mede: `formato.py` formata com o Python e `formato.js` formata com o `Intl`. Os dois
    foram escolhidos de proposito -- trocar o motor do JavaScript mudaria o texto que a tela mostra
    hoje --, e por isso a concordancia nao pode ser SUPOSTA. Aqui ela e medida.
    """
    casos = [{"idioma": idioma, "v": v, "casas": casas, "minimo": minimo, "milhar": milhar}
             for idioma in sorted(formato.CONVENCOES)
             for v in VALORES
             for casas in (0, 1, 2, 3)
             for minimo in (None, 0, 1)
             for milhar in (True, False)
             if not _empate(v, casas)]
    js = _rodar_no_node(
        tmp_path,
        'console.log(JSON.stringify(casos.map((c) => formato.numero(c.v, c.casas, '
        "{ milhar: c.milhar, minimo: c.minimo, idioma: c.idioma }))));",
        casos)
    divergem = [(caso, texto) for caso, texto in zip(casos, js, strict=True)
                if formato.numero(caso["v"], caso["casas"], milhar=caso["milhar"],
                                  minimo=caso["minimo"], idioma=caso["idioma"]) != texto]
    assert not divergem, (
        f"{len(divergem)} de {len(casos)} caso(s) em que os dois motores escrevem o numero diferente:\n"
        + "\n".join(f"  {c['idioma']} v={c['v']} casas={c['casas']} minimo={c['minimo']} "
                    f"milhar={c['milhar']}: python="
                    f"{formato.numero(c['v'], c['casas'], milhar=c['milhar'], minimo=c['minimo'], idioma=c['idioma'])!r} "
                    f"js={t!r}" for c, t in divergem[:20])
    )
    assert len(casos) > 900, f"so {len(casos)} caso(s); a tabela encolheu e deixou de medir"


# ------------------------------------------------------------------------------------------------
# 5. OS FUROS, cada um com caso executavel que AFIRMA a divergencia que existe hoje.
#
# Nenhum destes e "deixa passar": e divida com endereco. Caso que afirma a divergencia e melhor que
# uma frase dizendo que ela existe, por dois motivos: ele prova que a medicao foi feita, e ele fica
# vermelho no dia em que alguem mudar o comportamento sem decidir.
# ------------------------------------------------------------------------------------------------

@sem_node
def test_furo_no_empate_exato_os_dois_motores_divergem(tmp_path):
    """FURO 1: Python arredonda para o PAR e o `Intl` arredonda para LONGE DO ZERO.

    `formato.numero(0.125, 2)` da "0,12" em Python e "0,13" em JavaScript. A divergencia ja existia em
    `27d43df` -- `report._fmt` (Python) contra `api.js fmt` (`Intl`) -- e esta PR nao a cria nem a
    conserta: consertar qualquer um dos lados MUDARIA numero em portugues, que e o que esta PR nao
    faz. Sai no passo 6 ou 7, com a decisao de qual dos dois e a convencao do produto.

    Este caso afirma que ela EXISTE. Se alguem alinhar os dois motores, ele fica vermelho, e a decisao
    aparece em vez de o relatorio mudar de numero em silencio.
    """
    casos = [{"v": v, "casas": c} for v, c in EMPATES]
    js = _rodar_no_node(tmp_path, "console.log(JSON.stringify(casos.map((c) => formato.numero(c.v, c.casas, { milhar: false }))));", casos)
    divergem = [(c["v"], c["casas"], formato.numero(c["v"], c["casas"], milhar=False), t)
                for c, t in zip(casos, js, strict=True)
                if formato.numero(c["v"], c["casas"], milhar=False) != t]
    assert len(divergem) >= 10, (
        f"so {len(divergem)} de {len(casos)} empate(s) divergem. Se os dois motores passaram a "
        "concordar, alguem mudou o arredondamento de um dos lados -- o que muda numero em portugues. "
        "Decida aqui: ou a mudanca e intencional e este furo sai, ou ela e regressao."
    )
    # E a direcao da divergencia e a medida: o Python para o par, o JavaScript para longe do zero.
    assert formato.numero(0.125, 2, milhar=False) == "0,12", "Python deixou de arredondar para o par"
    assert ("0,13" in [t for (v, c, _p, t) in divergem if (v, c) == (0.125, 2)]), (
        "JavaScript deixou de arredondar para longe do zero"
    )


def test_furo_nivel_comma_com_inteiro_divergiria_da_forma_antiga():
    """FURO 2: `str(round(v, 2))` com `int` nao tem casa decimal nenhuma, e `numero` tem.

    `str(round(0, 2))` e "0"; `formato.numero(0, 2, milhar=False, minimo=1)` e "0,0". Os tres sitios de
    `nivel.py` recebem `float` sempre -- medido: `corr()` devolve DOUBLE e `estatistica.spearman_ci`
    devolve `math.tanh`, que e `float` por definicao --, e por isso `_comma` chama `float(value)`
    antes. Este caso afirma a divergencia que existiria sem esse `float`.
    """
    for inteiro in (0, 1, 97905, -3):
        assert _antigo_arredonda(inteiro) != formato.numero(inteiro, 2, milhar=False, minimo=1), (
            f"{inteiro}: as duas formas passaram a concordar para int; o `float()` de `_comma` "
            "deixou de ser necessario e a justificativa dele precisa ser reescrita"
        )
    # E a garantia do tipo, medida na fonte: `spearman_ci` devolve `float`, nao `int`.
    from safe_analytics import estatistica as est

    intervalo = est.spearman_ci(0.0, 100)
    assert intervalo is not None and all(isinstance(x, float) for x in intervalo)
    assert isinstance(math.tanh(0), float)


@sem_node
def test_furo_a_data_da_tela_tem_virgula_e_a_do_documento_nao(tmp_path):
    """FURO 3: `api.fmtDate` escreve "31/12/2026, 20:45" e o documento escreve "31/12/2026 23:45".

    Medido, nao suposto: em pt-BR, `toLocaleString` com `dateStyle`/`timeStyle` poe VIRGULA entre a
    data e a hora. Por isso `fmtDate` NAO passou a chamar `formato.data_hora` -- unificar as duas
    mudaria texto em portugues na tela, e esta PR nao muda texto em portugues. O que `fmtDate` ganhou
    do modulo foi o IDIOMA, que deixou de estar escrito a mao.

    Sai no passo 6 ou 7, junto com a decisao de qual separador e o do produto.
    """
    tela, documento = _rodar_no_node(
        tmp_path,
        'const d = new Date("2026-12-31T23:45:07Z");\n'
        'console.log(JSON.stringify([d.toLocaleString(formato.IDIOMA_PADRAO, { dateStyle: "short", timeStyle: "short" }), formato.data_hora(d)]));',
        [])
    assert ", " in tela, "a tela deixou de separar data e hora com virgula; decida se o documento acompanha"
    assert ", " not in documento, "o documento ganhou virgula entre data e hora"
    assert tela.replace(", ", " ") == documento, (
        f"tela {tela!r} e documento {documento!r} diferem em mais do que o separador -- a divergencia "
        "cresceu e deixou de ser so um caractere"
    )


@sem_node
def test_furo_a_notacao_compacta_fica_fora_do_modulo(tmp_path):
    """FURO 4: "1,2 mi" tem uma PALAVRA dentro, e palavra e o catalogo de mensagens do passo 6.

    `api.fmtCompact` continua no `Intl` com `notation: "compact"`, e `report._compact` continua com os
    sufixos " mil", " mi" e " bi" escritos em `report.py`. Os dois sao texto em portugues; mover a
    escolha da palavra para o modulo de formato seria comecar o catalogo de mensagens aqui.

    O que o modulo ja da a eles e o idioma. Este caso afirma que a palavra ainda nao passa pelo modulo.
    """
    assert not hasattr(formato, "compacto"), "o modulo ganhou notacao compacta; o furo precisa sair"
    nomes = _rodar_no_node(tmp_path, 'console.log(JSON.stringify(Object.keys(formato)));', [])
    assert "compacto" not in nomes and "compact" not in nomes
    # E os sufixos continuam em report.py, onde o passo 6 vai acha-los.
    fonte = (RAIZ / "src" / "safe_analytics" / "report.py").read_text(encoding="utf-8")
    assert '" bi"' in fonte and '" mi"' in fonte and '" mil"' in fonte


def test_furo_o_texto_do_grafico_nao_e_alcancavel_por_extrator_de_texto():
    """FURO 5: eixo e rotulo de grafico viram PIXEL, e nenhum golden de texto os le.

    O grafico sai do matplotlib como PNG e entra no .docx e no PDF como imagem. Entao `fatia_da_rosca`
    e os formatadores de eixo de `report._chart` nao aparecem em no de texto nenhum, e a
    unica rede que eles tem e caso unitario direto -- que existe, logo acima.

    Este caso MEDE a cegueira, em vez de afirma-la: desenha a rosca e confere que a saida e PNG, isto
    e, que o texto dela nao e texto em lugar nenhum.
    """
    from safe_analytics.report import _chart

    painel = {"id": "p", "titulo": "Rosca", "tipo": "rosca", "visual": {"rotulos": True}}
    resultado = {"colunas": ["categoria", "valor"], "linhas": [["A", 60.0], ["B", 25.0], ["C", 15.0]]}
    png = _chart(painel, resultado, "#1c5cab")
    assert png is not None and png[:4] == b"\x89PNG", "a rosca deixou de ser PNG"
    # O texto da fatia NAO esta nos bytes como texto: se estivesse, um extrator o alcancaria.
    assert b"42,3%" not in png and b"60,0%" not in png
