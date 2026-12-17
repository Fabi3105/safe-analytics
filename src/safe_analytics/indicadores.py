"""Comparacao entre periodos e margem de erro dos indicadores, tudo dentro do SQL do painel.

O indicador continua devolvendo `valor` na primeira coluna. Quando ha meses suficientes, a mesma
conta e repetida para os 3 meses mais recentes (`recente`) e para um periodo de referencia
(`anterior`): os mesmos meses do ano anterior, com 15 meses ou mais, ou os 3 meses anteriores.
Medias e taxas ganham `margem`, a metade da faixa de 95% de confianca.
"""

from __future__ import annotations

from datetime import date

from . import formato, mensagens

Z95 = 1.96
RECENT = 3
MIN_MONTHS = 6
YEAR_MONTHS = 15
# `MONTHS` SAIU NA PR D DO PASSO 7, e a saida e medida: o unico consumidor dela era `_label`, que
# montava "out a dez/2026" por f-string, e esse texto passou a sair do catalogo (`periodo.mes.NN`).
# Tabela sem consumidor e peso morto, e peso morto e porta de tras -- bastaria alguem voltar a ler
# dela para o nome do mes nascer fora do catalogo de novo, sem nenhuma varredura olhando.
# A LEGENDA DA MARGEM, nas DUAS formas desde a PR D do passo 7: a constante continua congelada em
# portugues (ela e o texto GRAVADO de quem nao regenerar) e a CHAVE e de onde a renderizacao por
# idioma a tira. As duas sao conferidas uma contra a outra por igualdade em
# `tests/test_catalogo_do_resumo.py` -- o mesmo desenho de `rotulos_auditoria.ENUMS` <-> `enum.*`.
MARGIN_CAPTION = "A margem de erro (95%) mostra quanto o número pode variar só pelo acaso."
CHAVE_DA_MARGEM = "painel.legenda.margem"
# A JANELA DA COMPARACAO, pelas mesmas duas formas. `periodo.janela` e reusada de proposito: ela ja e
# `"{msg_inicio} a {msg_fim}"`, que e exatamente a forma que `_label` escrevia a mao.
CHAVE_DA_JANELA = "painel.janela.contra"
CHAVE_DO_INTERVALO = "periodo.janela"
CHAVE_DO_MES = "periodo.mes."
CHAVE_DO_MES_COM_ANO = "periodo.rotulo_do_mes"


def shift(iso: str, months: int) -> str:
    """Primeiro dia do mes deslocado: shift('2018-09-01', -3) e '2018-06-01'."""
    total = int(iso[:4]) * 12 + int(iso[5:7]) - 1 + months
    return date(total // 12, total % 12 + 1, 1).isoformat()


def _label(start: str, end: str) -> str:
    """O intervalo de uma janela JA EM TEXTO, em portugues, para o campo GRAVADO no cofre."""
    return mensagens.render(_label_mensagens(start, end), mensagens.IDIOMA_PADRAO)


def _mes(iso: str, com_ano: bool) -> dict:
    """Um mes como ESPECIFICACAO: `out` sozinho, ou `out/2026` quando o ano precisa aparecer.

    O ANO E NUMERO SEM AGRUPAMENTO, como em `negocio._month`: `2.026` nao e ano em lingua nenhuma. A
    chave do mes e a mesma do periodo (`periodo.mes.NN`): duas tabelas de nome de mes no catalogo
    seriam duas fontes para a mesma escolha.

    E A REGRA PASSOU A SER CUMPRIDA, e nao so escrita: ate `d7c797c` esta linha dizia `milhar=False`,
    que em `en-US` a convencao do idioma sobrepoe -- o ano saia `Jan/2,025` no documento, medido pela
    PR C. `formato.NUNCA` e o estado que nenhuma convencao sobrepoe. Veja o bloco de `NUNCA` em
    `formato.py` e o inventario por sentido em `tests/test_formato_unico.py`.
    """
    mes = mensagens.especificacao(f"{CHAVE_DO_MES}{iso[5:7]}")
    if not com_ano:
        return mes
    return mensagens.especificacao(CHAVE_DO_MES_COM_ANO, msg_mes=mes,
                                   num_ano=mensagens.numero(int(iso[:4]), 0, milhar=formato.NUNCA))


def _label_mensagens(start: str, end: str) -> dict:
    """O intervalo de uma janela como especificacao. O ano do inicio so aparece quando ele difere."""
    last = shift(end, -1)
    return mensagens.especificacao(CHAVE_DO_INTERVALO,
                                   msg_inicio=_mes(start, start[:4] != last[:4]),
                                   msg_fim=_mes(last, True))


def windows(period: dict | None) -> dict | None:
    """Janelas da comparacao, ou None quando o periodo e curto demais para comparar."""
    if not period or period.get("meses", 0) < MIN_MONTHS:
        return None
    end = period["fim"]
    recent = (shift(end, -RECENT), end)
    if period["meses"] >= YEAR_MONTHS:
        previous = (shift(end, -RECENT - 12), shift(end, -12))
    else:
        previous = (shift(end, -2 * RECENT), recent[0])
    # AS DUAS FORMAS, lado a lado: `rotulo` e o texto GRAVADO (portugues, byte a byte o de `62c7703`)
    # e `rotulo_mensagens` e a especificacao que `service._readable` renderiza no idioma da analise.
    rotulo_mensagens = mensagens.especificacao(CHAVE_DA_JANELA,
                                               msg_recente=_label_mensagens(*recent),
                                               msg_anterior=_label_mensagens(*previous))
    return {"recente": recent, "anterior": previous,
            "rotulo": mensagens.render(rotulo_mensagens, mensagens.IDIOMA_PADRAO),
            "rotulo_mensagens": rotulo_mensagens}


def between(column_sql: str, start: str, end: str) -> str:
    return f"{column_sql} >= DATE '{start}' AND {column_sql} < DATE '{end}'"


def compose(make, full: str, recent: str | None = None, previous: str | None = None) -> str:
    """Junta o periodo inteiro e as duas janelas numa unica consulta de uma linha."""
    if recent is None or previous is None:
        return make(full)
    return f"SELECT a.*, r.valor AS recente, p.valor AS anterior FROM ({make(full)}) a, ({make(recent)}) r, ({make(previous)}) p"


def mean_margin(expr: str) -> str:
    return f"round({Z95} * stddev_samp({expr}) / sqrt(count({expr})), 2)"


def share_margin(hits: str, total: str) -> str:
    """Margem de uma proporcao em pontos percentuais."""
    p = f"({hits})::DOUBLE / nullif({total}, 0)"
    return f"round(100 * {Z95} * sqrt({p} * (1 - {p}) / nullif({total}, 0)), 2)"
