"""As frases que o cliente le, afirmadas INTEIRAS -- as que esta PR consertou e as vizinhas delas.

POR QUE ESTE ARQUIVO EXISTE. A auditoria da PR #11 mediu que duas frases entregues MUDARAM nesta PR,
e que nenhuma das duas tinha asserção nenhuma:

  - `evidence.DIVERGENCE_CAUSES['corte']` (A3): nenhuma das causas de divergencia tinha caso -- e sao
    TRES, nao quatro, medido (veja a nota na tabela abaixo),
    e o unico registro de execucao da string era a COLETA do pytest, por ser constante de modulo;
  - `ficha.multiplicity_note` (N1): o unico teste que executa o sitio afirma que o aviso EXISTE, e
    nao o que ele diz.

Nos dois, a forma antiga trocava a pontuacao da ORACAO INTEIRA, porque o `.replace` era sobre a
frase e nao sobre o numero:

    27d43df  `f"...{MAX_ROWS:,}...ordenação completa, as linhas..."` .replace(",", ".")
             -> "...ordenação completa. as linhas..."   (ponto no meio da oracao, minuscula depois)

    27d43df  `f"...dos dados. Com 5%...{expected:.1f}"` .replace(".", ",")
             -> "...dos dados, Com 5%..."               (virgula antes de maiuscula)

O texto novo e o CERTO, e por isso nao foi revertido. O que faltava era a frase deixar de ser
silenciosa: o dossie que o auditor le imprime essas frases, e mudar uma delas -- de proposito ou por
acidente -- tem de aparecer.

AFIRMA A FRASE INTEIRA, e nao a existencia dela. "O aviso aparece" passa verde com o aviso dizendo
qualquer coisa; foi exatamente assim que a troca de pontuacao atravessou a suite inteira.
"""

from __future__ import annotations

import pytest

from safe_analytics import formato
from safe_analytics.analysis import MAX_ROWS
from safe_analytics.evidence import DIVERGENCE_CAUSES
from safe_analytics.mensagens import CAMPO_DO_IRMAO
from safe_analytics.ficha import multiplicity_note

# ------------------------------------------------------------------------------------------------
# As TRES causas de divergencia, frase por frase. Nenhuma tinha asserção antes desta PR.
#
# MEDIDO, e corrige a auditoria e o item 2 do pedido, que falam em "as quatro causas":
# `DIVERGENCE_CAUSES` tem TRES chaves -- `instavel`, `corte` e `desatualizado` --, e tinha as
# mesmas tres em 27d43df. Nao existe quarta causa; `evidence.py:472` usa `desatualizado` como
# reserva quando a linha nao traz diagnostico, e e so isso. Escrevi quatro aqui primeiro,
# copiando o numero do pedido, e o proprio teste reprovou dizendo que a quarta nao existe.
#
# Elas sao impressas no dossie por `audit_report.py:262-263`, que monta
# "<titulo>: <causa>. <explicacao> Linhas guardadas: ... Como corrigir: <correcao>".
# ------------------------------------------------------------------------------------------------
CAUSAS = {
    "instavel": {
        "causa": "Consulta instável",
        "explicacao": "O painel deu respostas diferentes ao ser executado duas vezes seguidas, sem "
                      "nenhuma mudança nos dados. Isso acontece quando a ordenação tem empates ou "
                      "quando a consulta usa amostragem.",
        "correcao": "Edite o painel e complete a ordenação com uma coluna que desempate (por exemplo, "
                    "ORDER BY valor DESC, categoria), ou exclua o painel do relatório. Depois gere o "
                    "dossiê de novo.",
    },
    "corte": {
        # A frase do A3. O `6.000` sai de `formato.inteiro(MAX_ROWS)`, e a virgula de "completa, as"
        # e a oracao -- era ela que a forma antiga trocava por ponto.
        "causa": "Resultado cortado",
        "explicacao": "O painel devolve mais de 6.000 linhas e só as primeiras 6.000 são guardadas. "
                      "Sem uma ordenação completa, as linhas guardadas mudam a cada execução.",
        "correcao": "Edite o painel para agrupar ou resumir o resultado (por exemplo, com GROUP BY) ou "
                    "para limitar as linhas com uma ordenação completa. Se o painel não for "
                    "necessário, exclua-o.",
    },
    "desatualizado": {
        "causa": "Resultado guardado desatualizado",
        "explicacao": "Recalculado agora, o painel dá sempre o mesmo resultado, mas diferente do que "
                      "está guardado na análise. O resultado guardado veio de um cálculo anterior, "
                      "feito antes de alguma mudança em colunas, período, higienização, painel ou "
                      "versão do programa.",
        "correcao": "Clique em Atualizar a análise, aqui no dossiê ou na tela da análise, e gere o "
                    "dossiê de novo. Se a divergência continuar, revise o painel.",
    },
}


@pytest.mark.parametrize("chave", sorted(CAUSAS))
@pytest.mark.parametrize("campo", ("causa", "explicacao", "correcao"))
def test_a_frase_da_causa_de_divergencia_e_exatamente_esta(chave, campo):
    """A frase inteira, caractere por caractere, e nao a existencia dela.

    Motivo esperado, se falhar: alguem mudou o texto que o auditor le no dossie. Pode ser conserto --
    foi o caso nesta PR, em `corte` --, mas tem de ser decisao escrita, nao efeito colateral de uma
    troca de pontuacao feita por `.replace` sobre a frase toda.
    """
    assert DIVERGENCE_CAUSES[chave][campo] == CAUSAS[chave][campo], (
        f"a causa {chave!r}, campo {campo!r}, mudou de texto.\n"
        f"  esperado: {CAUSAS[chave][campo]!r}\n"
        f"  agora:    {DIVERGENCE_CAUSES[chave][campo]!r}"
    )


def test_as_tres_causas_estao_todas_afirmadas():
    """Causa nova sem frase afirmada reprova, e causa que sumiu tambem.

    A contagem esta aqui porque o relatorio e o corpo da PR a citam: sao TRES, medidas, e
    nao as quatro que a auditoria e o pedido dizem.
    """
    assert len(DIVERGENCE_CAUSES) == 3, (
        f"{len(DIVERGENCE_CAUSES)} causas de divergencia; o relatorio cita tres, medidas"
    )
    assert set(DIVERGENCE_CAUSES) == set(CAUSAS), (
        f"as causas de divergencia mudaram: produto {sorted(DIVERGENCE_CAUSES)}, "
        f"afirmadas {sorted(CAUSAS)}"
    )
    for chave, campos in DIVERGENCE_CAUSES.items():
        # O IRMAO `{chave, args}` ENTROU NA E3a, ao lado do texto e nao no lugar dele. A comparacao
        # de campos passa a ser em duas partes, e a segunda e mais forte do que a de antes: os campos
        # de TEXTO sao os mesmos de sempre, e o irmao tem de cobrir EXATAMENTE esses campos -- irmao
        # que cobrisse de menos deixaria um campo sem idioma, e de mais seria chave sem consumidor.
        texto = {nome: valor for nome, valor in campos.items() if nome != CAMPO_DO_IRMAO}
        assert set(texto) == set(CAUSAS[chave]), f"{chave}: os campos de texto mudaram"
        assert CAMPO_DO_IRMAO in campos, f"{chave}: perdeu o irmao {{chave, args}}"
        assert set(campos[CAMPO_DO_IRMAO]) == set(CAUSAS[chave]), (
            f"{chave}: o irmao cobre {sorted(campos[CAMPO_DO_IRMAO])} e os campos de texto sao "
            f"{sorted(CAUSAS[chave])}")


def test_a_frase_do_corte_tem_a_virgula_da_oracao_e_o_numero_agrupado():
    """O A3, dito como propriedade e nao so como igualdade de string.

    Duas coisas na mesma frase, e elas sao independentes: o MILHAR do numero (que vem de
    `formato.inteiro`) e a VIRGULA da oracao (que e portugues, e que a forma antiga comia). Afirmar as
    duas separadamente diz qual das duas quebrou, quando quebrar.
    """
    frase = DIVERGENCE_CAUSES["corte"]["explicacao"]
    assert f"mais de {formato.inteiro(MAX_ROWS)} linhas" in frase, "o numero deixou de ser agrupado"
    assert "6.000" in frase, "o agrupamento do milhar sumiu da frase"
    assert "ordenação completa, as linhas" in frase, (
        "a virgula da oracao virou ponto -- e a regressao que o `.replace(',', '.')` de 27d43df "
        "causava, trocando a pontuacao da frase inteira junto com o separador de milhar"
    )
    assert "completa. as" not in frase


# ------------------------------------------------------------------------------------------------
# O aviso de multiplicidade, frase inteira. O N1.
# ------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("count,esperado", [
    (10, "Esta é a 10ª pergunta sobre esta versão dos dados. Com 5% de significância, cerca de 0,5"
         " resultado(s) \"confirmado(s)\" podem ser só acaso. Trate achados novos como hipóteses e "
         "confirme os importantes em outro período ou em dados novos."),
    (30, "Esta é a 30ª pergunta sobre esta versão dos dados. Com 5% de significância, cerca de 1,5"
         " resultado(s) \"confirmado(s)\" podem ser só acaso. Trate achados novos como hipóteses e "
         "confirme os importantes em outro período ou em dados novos."),
    (100, "Esta é a 100ª pergunta sobre esta versão dos dados. Com 5% de significância, cerca de 5,0"
          " resultado(s) \"confirmado(s)\" podem ser só acaso. Trate achados novos como hipóteses e "
          "confirme os importantes em outro período ou em dados novos."),
])
def test_o_aviso_de_multiplicidade_diz_exatamente_isto(count, esperado):
    """A frase inteira E o numero dentro dela.

    O unico teste que executava este sitio antes desta PR afirmava que o aviso aparece, e nao o que
    ele diz -- entao somar 1 ao numero, ou trocar o ponto final da primeira oracao por virgula,
    passava pela suite inteira.
    """
    assert multiplicity_note(count) == esperado


def test_o_aviso_de_multiplicidade_tem_o_ponto_da_primeira_oracao():
    """O N1, dito como propriedade: a pontuacao que a forma antiga comia."""
    frase = multiplicity_note(10)
    assert "dos dados. Com 5%" in frase, (
        "o ponto final da primeira oracao virou virgula -- a regressao que o `.replace('.', ',')` de "
        "27d43df causava ao trocar a pontuacao da frase inteira junto com o decimal"
    )
    assert "dos dados, Com" not in frase


def test_o_aviso_de_multiplicidade_nao_aparece_antes_de_dez_perguntas():
    """O limiar faz parte do contrato da frase: abaixo de dez, nao ha aviso nenhum."""
    assert multiplicity_note(9) is None
    assert multiplicity_note(0) is None
    assert multiplicity_note(10) is not None
