"""O catalogo de mensagens: particao total dos literais do recorte, chaves nos dois sentidos, gramatica.

AS TRES PROVAS DE COMPLETUDE do passo 6, e cada uma com universo declarado, particao total e piso de
cegueira. A licao que governa este arquivo e a mesma que governa `tests/test_formato_unico.py`:
contagem certa sobre o conjunto errado e a forma que a lista a mao assume depois de fechada. Entao o
universo de cada prova se declara e se mede como se mede a contagem.

  (P1) PELO ARTEFATO, com pseudo-idioma -- fica em `tests/test_resumo_em_pseudo_idioma.py`, porque ela
       precisa GERAR os oito resumos e e cara. Ela pega o literal ESQUECIDO no fonte: um no em
       portugues sem o envelope do pseudo-idioma e sem classe.
  (P2) PELO FONTE, universo `ast` INTEIRO do recorte -- aqui. Ela pega o literal que (P1) nao alcanca,
       e esse conjunto e grande: medido, as quatro bases do golden executam TRES das doze funcoes de
       conclusao. Com um universo "o que rodou", 190 literais de `negocio.py` ficariam fora das duas
       provas ao mesmo tempo, e a PR diria "o resumo inteiro esta no catalogo" com nove funcoes nunca
       lidas.
  (P3) CHAVES NOS DOIS SENTIDOS -- aqui. Chave referenciada no codigo que nao existe no catalogo, e
       chave do catalogo que ninguem referencia, as duas reprovam.

E MAIS DUAS, que nao sao de completude mas de forma:

  (P4) OS `args` GRAVADOS NAO CARREGAM PORTUGUES, por regra derivada do NOME do argumento.
  (j)  AS ASSINATURAS do modulo de formato sao iguais nos dois runtimes, `carimbo_utc` incluido.

O QUE ESTE ARQUIVO NAO E. Ele le o FONTE, e fonte nao e artefato: um literal que esteja no catalogo e
mesmo assim saia errado no documento passa por aqui e e (P1) quem o pega. As duas provas nao se
substituem, e e por isso que sao duas.
"""

from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path
from typing import NamedTuple

import pytest

import recorte_do_resumo as rec
from safe_analytics import formato, mensagens, negocio, report
from safe_analytics.correlacao import strength
from safe_analytics.rotulos_auditoria import ENUMS

RAIZ = Path(__file__).resolve().parents[1]
PACOTE = RAIZ / "src" / "safe_analytics"
VETORES = Path(__file__).resolve().parent / "fixtures" / "mensagens_vetores.json"
MODULO_JS = (RAIZ / "frontend" / "src" / "mensagens.js").as_posix()
FORMATO_JS = (RAIZ / "frontend" / "src" / "formato.js").as_posix()

# O NOME DO IDIOMA INGLES, escrito uma vez. Ele nao esta em `IDIOMAS_DISPONIVEIS` enquanto o
# `en-US.json` nao existir, e as tabelas de COMPORTAMENTO por idioma (`REGRAS_DE_PLURAL`,
# `rotulos.GRAMATICAS`, `formato.CONVENCOES`) o conhecem antes disso -- e por isso que cada uma tem
# pino proprio contra `IDIOMAS_DISPONIVEIS`.
INGLES = "en-US"

CATALOGO = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO]
CHAVES = frozenset(CATALOGO.mensagens)
VALORES = frozenset(CATALOGO.mensagens.values())

sem_node = pytest.mark.skipif(shutil.which("node") is None, reason="node indisponivel")


# ================================================================================================
# (P2) A PARTICAO TOTAL DOS LITERAIS DO RECORTE
# ================================================================================================

# ------------------------------------------------------------------------------------------------
# AS CLASSES. Cada literal do recorte cai em EXATAMENTE uma, e quem nao cai em nenhuma reprova.
# ------------------------------------------------------------------------------------------------
CHAVE = "chave de catalogo"
# O NOME DESTA CLASSE DIZ "OU COINCIDE", e a qualificacao e conserto de um achado: ate a PR do rotulo
# de coluna por idioma ela se chamava so "valor de catalogo", e o nome AFIRMAVA MAIS DO QUE A MEDIDA
# SUSTENTA. Medido naquela PR: de 58 literais, 15 nao foram migrados para o catalogo nenhum -- eles sao
# o mesmo literal `"valor"`, chave de dicionario de papeis em `negocio.py`, e entraram aqui porque
# `rotulos.palavra.vl` e `rotulos.palavra.vlr` passaram a ter `"valor"` como valor e `classe()` confere
# `VALORES` ANTES de `_tecnico`. A particao continua TOTAL e o motivo ao lado de cada numero continua
# certo; o que estava errado era o nome prometer origem quando a classe tambem aceita coincidencia.
#
# A ORDEM DE `classe()` NAO FOI MEXIDA, e isso e decisao: reescrever uma particao medida para caber num
# caso novo e pior que a divergencia que ela produz. Quem quiser separar origem de coincidencia um dia
# precisa de uma classe nova com instrumento proprio, nao de uma troca de ordem.
VALOR = "valor de catalogo ou coincidencia de texto"
TECNICO = "tecnico por forma"
SQL = "fragmento de SQL"
ESTILO = "nome de estilo, de fonte ou de cor"
MARCACAO = "marcacao de XML"
DECLARADO = "declarado"

# Os tokens que fazem de um literal um fragmento de SQL. E GRAMATICA DE SQL, e nao lista de sitio: ela
# so muda quando o DuckDB muda, e nunca quando alguem acrescenta uma frase ao relatorio. Nenhum deles
# aparece em prosa em portugues -- e o teste `test_todo_token_de_sql_e_usado` cobra que cada um seja
# usado por algum literal de verdade, para a lista nao crescer com token que ninguem precisa.
TOKENS_SQL = (
    "SELECT", "FROM", "WHERE", " AND ", "GROUP BY", "ORDER BY", "HAVING", "FILTER", "DISTINCT",
    "WITH", "::", "DOUBLE", "VARCHAR", "NULL", "strftime", "date_trunc",
    "quantile_cont", "any_value", "count(", "sum(", "avg(", "var_samp(", "%Y-%m",
    # O ALIAS DE COLUNA DERIVADA, que entrou na PR A2 com `nivel.py`: `_within_pair` e o laco de
    # ranks de `level_reading` nomeiam `r1`, `r2`, `w1` e `w2` dentro da consulta, e nenhum dos
    # tokens acima aparece nesses pedacos (`percent_rank` e `rank() OVER` nao estavam na gramatica).
    # Ele e maiusculo e cercado de espaco: nenhuma prosa deste repositorio o contem, e a classe de
    # SQL continua recusando qualquer texto com acento.
    " AS ",
    # OS TOKENS QUE ENTRARAM NA PR D, com `negocio.build_panels`, `nivel.level_panels` e
    # `indicadores.windows` no recorte. Todos sao GRAMATICA do DuckDB e nenhum aparece em prosa deste
    # repositorio; `test_todo_token_de_sql_e_usado` cobra que cada um tenha ocorrencia de verdade.
    "CASE WHEN", "date_diff", "UNION ALL", " DESC", "LIMIT ", "median(", "round(", "greatest(",
    "row_number()", "nullif(",
)

MARCACAO_XML = re.compile(r"^\s*</?[A-Za-z][^>]*>\s*$")


class Declarado(NamedTuple):
    """Um literal do recorte que NAO vai para o catalogo: por que, e quando ele vai."""

    contagem: int
    motivo: str
    saida: str


# ------------------------------------------------------------------------------------------------
# CLASSE (iii): DECLARADO, com LITERAL EXATO, CONTAGEM e MOTIVO.
#
# Nenhum destes e "deixa passar". Cada um e divida com endereco, e contagem que muda reprova nomeando
# o literal -- quem acrescentar uma frase igual a uma destas tem de vir aqui dizer por que.
# ------------------------------------------------------------------------------------------------
DO_RELATORIO_COMPLETO = (
    "secao do RELATORIO COMPLETO: o ramo que a imprime so roda com `resumo=False`, e a superficie do "
    "relatorio completo esta declarada fora do recorte do passo 6 -- `perguntas[].resposta`, `focos` e "
    "os insights sao TEXTO GRAVADO no cofre sem par (chave, args), e migra-los precisa da decisao do "
    "dono sobre regenerar ou gravar o par daqui em diante"
)
SAIDA_DO_RELATORIO = "passo 8, com a decisao do dono sobre o texto gravado do relatorio completo"

LITERAIS_DECLARADOS: dict[str, Declarado] = {
    # ---- A marca do produto. Nome proprio: nao se traduz em lingua nenhuma.
    "Safe": Declarado(1, "metade do logotipo desenhado na capa do PDF (`Safe` em negrito, `Analytics` "
                         "em regular, duas chamadas de `drawString`). E NOME DO PRODUTO.",
                      "nunca: nome proprio nao se traduz"),
    "Safe ": Declarado(1, "a mesma palavra com o espaco, usada so para MEDIR a largura antes de "
                          "desenhar a segunda metade (`stringWidth`). Nao chega a ser desenhada.",
                       "nunca: nome proprio nao se traduz"),
    "Analytics": Declarado(1, "a outra metade do logotipo desenhado na capa do PDF, em peso regular "
                              "logo depois de `Safe`. E NOME DO PRODUTO, e nome proprio nao muda de "
                              "lingua -- traduzi-lo seria entregar um documento de outro produto.",
                           "nunca: nome proprio nao se traduz"),
    "  Safe Analytics": Declarado(1, "o logotipo do cabecalho do .docx, com os dois espacos que o "
                                     "separam do simbolo. E NOME DO PRODUTO.",
                                  "nunca: nome proprio nao se traduz"),
    # ---- Nomes de estilo do python-docx que a estrutura nao alcanca.
    "Title": Declarado(
        1, "nome de estilo do python-docx, numa TUPLA de configuracao (`for style, size, color in "
           "((\"Title\", 26, primary), ...)`) em vez de dentro de `document.styles[...]`. A regra "
           "estrutural le o subscrito e a chamada de construtor, e aqui o literal esta um `for` "
           "antes -- fechar isso exigiria seguir o valor da variavel, que e analise de fluxo.",
        "nao sai: nome de estilo de biblioteca nao e texto para leitor nenhum"),
    "Heading 1": Declarado(1, "o mesmo nome de estilo, pelo mesmo motivo da entrada `Title`: tupla de "
                              "configuracao que a regra estrutural nao alcanca sem analise de fluxo.",
                           "nao sai: nome de estilo de biblioteca"),
    "Heading 2": Declarado(1, "o mesmo nome de estilo, pelo mesmo motivo da entrada `Title`: tupla de "
                              "configuracao que a regra estrutural nao alcanca sem analise de fluxo.",
                           "nao sai: nome de estilo de biblioteca"),
    # ---- A mensagem de erro da API. Declarada pelo plano, com a cauda inteira delas.
    "Esta análise não tem resumo executivo.": Declarado(
        2, "mensagem de `ValueError`, uma em cada construtor. O plano do passo 6 declara as ~150 "
           "mensagens de erro da API fora do recorte: elas nao sao texto de ENTREGAVEL, sao resposta "
           "de API, e a superficie delas e a da interface.",
        "passo de UI, depois do 7"),
    # ---- As secoes que so o relatorio COMPLETO imprime.
    "Resumo": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    # A CONTAGEM CAIU PARA ZERO SEM O LITERAL SUMIR, e a declaracao FICA. `Resultados` continua
    # escrito duas vezes em `report.py` (o titulo da secao do relatorio completo), mas desde a E3a ele
    # e tambem o valor de `dossie.checklist.area.resultados`, e `classe()` resolve VALOR antes de
    # DECLARADO. Tirar a entrada apagaria o registro de que aquele titulo ainda e portugues no sitio;
    # deixa-la com a contagem medida mantem o registro e a conta fechada.
    "Resultados": Declarado(0, DO_RELATORIO_COMPLETO + " Desde a E3a ele casa pela classe VALOR (ele "
                               "virou tambem o rotulo de area do checklist do dossie), e por isso a "
                               "contagem DESTA classe e zero -- o literal continua no fonte.",
                            SAIDA_DO_RELATORIO),
    "Foco da análise": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Aprofundamentos": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Qualidade dos dados": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Decisões do analista": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Anexo de verificação": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Cada resultado pode ser reproduzido com a consulta abaixo. O hash confirma que o resultado não foi alterado.":
        Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Hash da fonte: ": Declarado(2, DO_RELATORIO_COMPLETO + ". No RESUMO a mesma frase ja sai por "
                                    "`resumo.hash_da_fonte`, com a versao dos dados junto",
                                 SAIDA_DO_RELATORIO),
    "SHA-256: ": Declarado(4, DO_RELATORIO_COMPLETO + ". E sigla, nao prosa", SAIDA_DO_RELATORIO),
    "Aprofundamento: ": Declarado(2, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "Resposta: ": Declarado(1, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "<b>Resposta:</b> ": Declarado(1, DO_RELATORIO_COMPLETO + " (a forma com marcacao, no PDF)",
                                   SAIDA_DO_RELATORIO),
    "Cuidado: ": Declarado(1, DO_RELATORIO_COMPLETO + ". No RESUMO a mesma palavra ja sai por "
                              "`resumo.conclusao.limite`", SAIDA_DO_RELATORIO),
    "<b>Cuidado:</b> ": Declarado(1, DO_RELATORIO_COMPLETO + " (a forma com marcacao, no PDF)",
                                  SAIDA_DO_RELATORIO),
    "Atenção: os dados mudaram depois desta resposta. Refaça a pergunta antes de usar.":
        Declarado(1, DO_RELATORIO_COMPLETO, SAIDA_DO_RELATORIO),
    "<b>Atenção:</b> os dados mudaram depois desta resposta. Refaça a pergunta antes de usar.":
        Declarado(1, DO_RELATORIO_COMPLETO + " (a forma com marcacao, no PDF)", SAIDA_DO_RELATORIO),
    # ---- Chave de linha de painel, gravada pelo SQL.
    "Classe A": Declarado(
        1, "CHAVE DE LINHA do painel ABC, escrita pelo SQL de `carteira.abc_sql` e lida de volta aqui "
           "por texto. Isto e identidade por ROTULO, que e exatamente o defeito que o passo 4 matou "
           "nos enums do dossie -- e esta medido, nao esquecido: a classe ABC ainda nao tem codigo. "
           "Ela nao chega ao resumo como texto (so o PERCENTUAL dela chega), e por isso nao e furo de "
           "traducao: e furo de identidade, da superficie de painel.",
        "passo 8 ou 9, com a superficie de painel: a classe ABC ganha codigo e o rotulo vai ao catalogo"),
    "Classe C": Declarado(1, "a outra chave de linha do painel ABC, lida de volta por texto pelo mesmo "
                             "motivo da entrada `Classe A`: a classe ABC ainda nao tem codigo, e a "
                             "identidade dela e o rotulo em portugues escrito pelo SQL.",
                          "passo 8 ou 9, com a superficie de painel"),
    # ---- OS ROTULOS DE FAIXA DE ATRASO, escritos PELO SQL do painel `n_atraso_nota`. Eles entraram na
    #      particao com `negocio.build_panels` (PR D) e sao a mesma classe de `Classe A`/`Classe C`: o
    #      SQL escreve a categoria em portugues e o painel a le de volta como DADO da consulta. Eles
    #      NAO chegam a texto de fluxo de entregavel nenhum -- sao categoria de EIXO, desenhada dentro
    #      do PNG pelo matplotlib --, e texto desenhado em PNG esta declarado fora do recorte desde o
    #      passo 5 (nenhum extrator de texto o alcanca).
    " <= 0 THEN '1. No prazo' WHEN ": Declarado(
        1, "a primeira faixa do `CASE` que o painel `n_atraso_nota` usa para agrupar as entregas. E "
           "CATEGORIA escrita pelo SQL e lida de volta como dado da consulta, e ela so aparece "
           "desenhada no PNG do grafico -- fora do alcance de extrator de texto, como o passo 5 ja "
           "declarava para todo texto de eixo.",
        "passo de graficos: precisa de outro instrumento que nao extrator de texto"),
    " <= 3 THEN '2. 1 a 3 dias de atraso' WHEN ": Declarado(
        1, "a segunda faixa do `CASE` que o painel `n_atraso_nota` usa para agrupar as entregas. E "
           "CATEGORIA escrita pelo SQL e lida de volta como dado da consulta, e ela so aparece "
           "desenhada no PNG do grafico -- fora do alcance de extrator de texto, como o passo 5 ja "
           "declarava para todo texto de eixo.",
        "passo de graficos: precisa de outro instrumento que nao extrator de texto"),
    " <= 7 THEN '3. 4 a 7 dias de atraso' WHEN ": Declarado(
        1, "a terceira faixa do `CASE` que o painel `n_atraso_nota` usa para agrupar as entregas. E "
           "CATEGORIA escrita pelo SQL e lida de volta como dado da consulta, e ela so aparece "
           "desenhada no PNG do grafico -- fora do alcance de extrator de texto, como o passo 5 ja "
           "declarava para todo texto de eixo.",
        "passo de graficos: precisa de outro instrumento que nao extrator de texto"),
    " <= 14 THEN '4. 8 a 14 dias de atraso' ELSE '5. 15 dias ou mais' END": Declarado(
        1, "a quarta e a quinta faixa do `CASE` que o painel `n_atraso_nota` usa para agrupar as entregas. E "
           "CATEGORIA escrita pelo SQL e lida de volta como dado da consulta, e ela so aparece "
           "desenhada no PNG do grafico -- fora do alcance de extrator de texto, como o passo 5 ja "
           "declarava para todo texto de eixo.",
        "passo de graficos: precisa de outro instrumento que nao extrator de texto"),
    # ---- AS DUAS METADES DO TITULO DO PAINEL DE APOIO DO FOCO DE NIVEL SAIRAM AQUI, e a saida e a
    #      CONDICAO que a propria declaracao escrevia ("passo 8 ou 9, com a superficie de painel").
    #      A PR D do passo 7 antecipou essa superficie por decisao do dono de 15/12: a f-string
    #      `f"Média de {right} por faixa de {left}"` virou `painel.nivel.media_por_faixa.titulo`, com
    #      o nome da coluna em `col_*`, e os dois literais deixaram de existir. A entrada some em vez
    #      de ficar com contagem zero: declaracao de literal que nao existe mais e carta branca
    #      guardada para o proximo literal com o mesmo texto -- e `test_toda_declaracao_corresponde_a`
    #      reprova orfa.
}


def _tecnico(texto: str) -> bool:
    """Tecnico POR REGRA: sem espaco, sem acento e sem maiuscula inicial.

    Identificador, chave de dicionario, fragmento de caminho. A regra e do plano e e deliberadamente
    estreita: ela nao tenta adivinhar o que e prosa, so afirma o que com certeza nao e.
    """
    if " " in texto:
        return False
    if any(ord(c) > 127 for c in unicodedata.normalize("NFD", texto)):
        return False
    letras = [c for c in texto if c.isalpha()]
    return not (letras and letras[0].isupper())


def _sql(texto: str) -> bool:
    """Fragmento de SQL, por token de GRAMATICA. Texto com acento nunca e SQL deste repositorio."""
    if any(ord(c) > 127 for c in texto):
        return False
    return any(token in texto for token in TOKENS_SQL)


def classe(literal: rec.Literal) -> str:
    """A classe de um literal do recorte. String vazia quando ele nao cai em nenhuma."""
    texto = literal.texto
    if texto in CHAVES or texto in rec.chaves_referenciadas():
        return CHAVE
    if any(texto.startswith(prefixo[:-1]) for prefixo in rec.chaves_referenciadas()
           if prefixo.endswith("*")):
        return CHAVE
    if texto in VALORES:
        return VALOR
    if literal.estrutural == rec.ESTILO:
        return ESTILO
    if _tecnico(texto):
        return TECNICO
    if _sql(texto):
        return SQL
    if MARCACAO_XML.match(texto):
        return MARCACAO
    if texto in LITERAIS_DECLARADOS:
        return DECLARADO
    return ""


# ------------------------------------------------------------------------------------------------
# OS PINOS. Medidos em 5754e46 mais esta PR, por IGUALDADE -- nunca piso.
# ------------------------------------------------------------------------------------------------
RECORTE_MEDIDO = {
    # 4 -> 5 no passo 7: `sigilo.py` entrou com `protect_view` e com a constante que guarda a chave da
    # nota de protecao de grupos pequenos. Ate `81b789b` essa nota era f-string em portugues fora do
    # catalogo, e o plano do passo 6 a declarava como furo da classe (iv).
    #
    # 5 -> 6 na PR A2: `nivel.py` entrou com os dez corpos do fecho de `level_reading`/`level_labels`,
    # as quatro funcoes chamadas de fora do modulo (`size_note`, `within_reading`,
    # `per_thousand_words` e `aviso_de_tamanho`) e as tres constantes que guardam chave de catalogo.
    #
    # 6 -> 7 na PR D: `indicadores.py` entrou com `windows` e as auxiliares da JANELA DA COMPARACAO,
    # que ate `62c7703` era f-string em portugues e que o pseudo-idioma contava na classe (v). Os
    # nomes subiram de 70 para 97 porque `negocio.py` ganhou o texto de painel (`build_panels`,
    # `_panel`, `_com_visual`, `_lower`, `_seasonal_projection` e seis constantes), `nivel.py` ganhou
    # os tres construtores de painel, `report.py` ganhou `_texto_do_tema` com a constante da chave, e
    # `indicadores.py` entrou com dez nomes -- a tabela `MONTHS` dele SAIU do produto na mesma PR, por
    # ficar sem consumidor quando o nome do mes passou a vir do catalogo.
    "modulos": 7,
    "nomes": 97,                 # funcoes e constantes declaradas em RECORTE
    "funcoes_de_conclusao": 12,  # derivadas: as que chamam `_finding`
    "chamadas_de_conclusao": 15, # tres delas chamam duas vezes
    "fecho_do_relatorio": 38,    # derivado de build_pdf/build_docx dentro de report.py
    "fecho_do_nivel": 11,        # derivado de level_reading/level_labels dentro de nivel.py
}

# Os numeros do PLANO eram teto e orientacao: ele cita "119 + 246 literais" por um criterio de
# contagem diferente (constante `str` fora de docstring com duas palavras ou acento). Este e o
# criterio de (P2) -- TODO literal com ao menos uma letra, f-string incluida -- e o numero e o medido.
# 997 ate o passo 6; 1012 com `sigilo.protect_view` e a constante dela no recorte; 1172 com
# `nivel.py` inteiro na PR A2 -- os 160 a mais sao quase todos IDENTIFICADOR e FRAGMENTO DE SQL
# (`choose_measures`, `_cross_sql` e `_within_pair` montam consulta), e nao prosa: a classe de prosa
# que entrou sao as DUAS metades do titulo do painel de apoio do foco, declaradas uma a uma.
# 1618 na PR D, com `negocio.build_panels`/`_panel`, `nivel.level_panels` e `indicadores.windows` no
# recorte: os 446 a mais sao quase todos IDENTIFICADOR e FRAGMENTO DE SQL (as consultas de painel, que
# sao a maior parte desses tres corpos). A prosa que entrou virou CHAVE, nao DECLARADO -- e e esse o
# ponto da PR; o unico declarado novo sao os quatro rotulos de faixa de atraso que o SQL escreve. Os
# doze nomes de mes de `indicadores.MONTHS` NAO estao entre eles: a tabela saiu do produto na mesma PR,
# por ter ficado sem consumidor.
LITERAIS_MEDIDOS = 1618


def _por_classe() -> dict[str, int]:
    contagem: dict[str, int] = {}
    for literal in rec.literais_do_recorte():
        contagem[classe(literal) or "SEM CLASSE"] = contagem.get(classe(literal) or "SEM CLASSE", 0) + 1
    return contagem


CLASSES_MEDIDAS = {
    # A PR D remediu as sete com `negocio.build_panels`/`_panel`/`_com_visual`, `nivel.level_panels` e
    # `indicadores.windows` dentro, e NENHUMA foi somada a medida anterior: a medida inteira foi
    # refeita. O que cresce e o que se esperava de corpos que montam CONSULTA -- TECNICO sobe com os
    # identificadores de coluna e de papel, SQL sobe com os pedacos das consultas de painel -- e CHAVE
    # sobe com as 67 chaves novas (`painel.*` e `marca.assinatura`) mais as que os sitios de painel
    # agora citam. DECLARADO sobe quatro, que sao os rotulos de faixa de atraso escritos pelo SQL, e
    # cai dois, que sao as metades do titulo do painel de nivel que viraram chave.
    # REMEDIDA NA E3a, e o movimento NAO vem do recorte do resumo: ele vem do CATALOGO. A classe de um
    # literal do recorte depende do catalogo inteiro (`classe()` pergunta se o texto e chave, se e
    # valor, se coincide com valor), entao acrescentar 223 valores novos reclassifica literais que
    # ninguem tocou. Medido: tres literais do recorte passaram de TECNICO/DECLARADO para VALOR porque
    # agora coincidem com um valor de `dossie.*`. A interseccao vazia entre superficies vale para
    # ARQUIVO e nao para CONTAGEM -- e esta e a terceira tabela em que isso aparece.
    TECNICO: 946,
    # 87 -> 75 com a saida de `indicadores.MONTHS`: os doze nomes de mes dela COINCIDIAM com o valor de
    # `periodo.mes.NN` no catalogo, e por isso caiam nesta classe e nao em TECNICO. Com a tabela fora do
    # produto, eles saem do recorte inteiro.
    # 75 -> 78: os tres literais acima. Dois sao `Resultados` (o titulo de secao do relatorio
    # completo, que virou `dossie.checklist.area.resultados`) e um e `Correlação não prova causa.`
    # (de `perguntas.py`, que virou `dossie.metodo.correlacao.causa` -- a mesma ressalva, escrita em
    # duas superficies).
    VALOR: 78,
    SQL: 224,
    CHAVE: 280,
    # 45 -> 43: as DUAS ocorrencias de `Resultados`, que saem de DECLARADO porque VALOR vem antes na
    # ordem das classes. A declaracao delas continua em LITERAIS_DECLARADOS, com contagem zero e o
    # motivo -- veja la: tirar a declaracao seria perder o registro de que aquele titulo de secao
    # ainda e portugues escrito em `report.py`.
    DECLARADO: 43,
    ESTILO: 41,
    MARCACAO: 6,
}


def test_a_guarda_de_premissa_do_recorte_passa():
    """EIXO 0, e ele vem primeiro: nome do recorte que nao existe no modulo reprova NOMEANDO.

    Motivo esperado, se falhar: alguem renomeou uma funcao e o recorte ficou apontando para o nome
    velho. Sem esta guarda, o nome velho viraria um corpo AUSENTE, a particao leria zero literal
    naquele corpo e a prova continuaria verde com a funcao inteira fora dela.
    """
    faltando = rec.nomes_que_faltam()
    assert not faltando, (
        "nome(s) do recorte que nao existem no modulo:\n" + "".join(f"  {n}\n" for n in faltando)
        + "Ou o nome mudou (atualize RECORTE no mesmo commit), ou a funcao sumiu."
    )


def test_as_funcoes_de_conclusao_sao_derivadas_e_batem_com_a_lista():
    """EIXO 1: a lista legivel e a derivacao por `ast` tem de concordar, NOS DOIS SENTIDOS.

    Motivo esperado, se falhar: entrou (ou saiu) uma funcao que chama `_finding`. Entrou e esta fora
    da lista: o recorte nao a estaria lendo, e os literais dela ficariam fora das tres provas. Saiu e
    continua na lista: a lista descreve um repositorio que nao existe mais.

    E E A DERIVACAO QUE MANDA. A lista existe para ser legivel; se ela mandasse, seria mais uma lista
    a mao -- a classe de defeito que esta serie pagou cinco vezes.
    """
    derivadas = rec.funcoes_de_conclusao()
    na_lista = {nome for nome in rec.RECORTE["negocio.py"] if nome in derivadas} | {
        nome for nome in derivadas if nome in rec.RECORTE["negocio.py"]}
    assert set(derivadas) == na_lista, (
        f"derivadas: {sorted(derivadas)}\nna lista do recorte: {sorted(na_lista)}"
    )
    medido = {"funcoes_de_conclusao": len(derivadas),
              "chamadas_de_conclusao": sum(derivadas.values())}
    assert medido == {k: RECORTE_MEDIDO[k] for k in medido}, (
        f"as conclusoes de negocio mudaram: medido {medido}, declarado "
        f"{ {k: RECORTE_MEDIDO[k] for k in medido} }.\n"
        "Doze funcoes e QUINZE chamadas: `_trend`, `_delay` e `_themes` chamam duas vezes cada."
    )


def test_o_fecho_do_relatorio_confere_a_lista_escrita_de_report_py():
    """EIXO 2: funcao que `build_pdf`/`build_docx` alcanca e que ninguem classificou reprova NOMEANDO.

    Motivo esperado, se falhar: alguem acrescentou uma funcao ao caminho do relatorio. Ou ela entra no
    recorte (se escreve texto para o leitor), ou entra em `FORA_DO_RECORTE` com motivo e condicao de
    saida. Lista escrita sem fecho derivado envelhece calada -- e foi assim que o nono sitio do passo
    4 passou.
    """
    fecho = rec.fecho_do_relatorio()
    no_recorte = set(rec.RECORTE["report.py"])
    declarada_fora = {dono for modulo, dono in rec.FORA_DO_RECORTE if modulo == "report.py"}

    sem_classificacao = sorted(fecho - no_recorte - declarada_fora)
    assert not sem_classificacao, (
        "funcao(oes) no fecho de build_pdf/build_docx sem classificacao:\n"
        + "".join(f"  report.py:{n}\n" for n in sem_classificacao)
        + "Ou ela entra em RECORTE, ou em FORA_DO_RECORTE com motivo e condicao de saida."
    )
    fantasmas = sorted(declarada_fora - fecho)
    assert not fantasmas, (
        f"declaracao de fora-do-recorte para funcao que o fecho nao alcanca mais: {fantasmas}"
    )
    nos_dois = sorted(no_recorte & declarada_fora)
    assert not nos_dois, f"funcao ao mesmo tempo no recorte e declarada fora: {nos_dois}"
    assert len(fecho) == RECORTE_MEDIDO["fecho_do_relatorio"], (
        f"o fecho tem {len(fecho)} funcao(oes) e o relatorio cita "
        f"{RECORTE_MEDIDO['fecho_do_relatorio']}"
    )
    for (modulo, dono), fora in sorted(rec.FORA_DO_RECORTE.items()):
        assert len(fora.motivo) > 60, f"{modulo}:{dono}: motivo curto demais"
        assert len(fora.saida) > 15, f"{modulo}:{dono}: sem condicao de saida escrita"


def test_o_fecho_do_nivel_confere_a_lista_escrita_de_nivel_py():
    """EIXO 2, DO OUTRO MODULO: funcao que `level_reading`/`level_labels` alcanca e ninguem
    classificou reprova NOMEANDO.

    O MESMO mecanismo do fecho de `report.py`, pela MESMA funcao (`rec.fecho`): duas copias do fecho,
    ainda que iguais no dia em que sao escritas, deixariam uma delas envelhecer sem nada ficar
    vermelho.

    Motivo esperado, se falhar: alguem acrescentou uma funcao ao caminho da analise por nivel. Ou ela
    entra no recorte (se escreve texto para o leitor), ou entra em `FORA_DO_RECORTE` com motivo e
    condicao de saida.

    `level_panels` NAO e raiz do fecho, de proposito: o titulo e a legenda de painel sao TEXTO DE
    PAINEL GRAVADO, classe (v) do pseudo-idioma, declarada fora do recorte ate a PR que migrar aquela
    superficie. As duas metades do titulo do painel de apoio do FOCO, que `level_reading` escreve,
    estao em `LITERAIS_DECLARADOS` pelo mesmo motivo.
    """
    fecho = rec.fecho_do_nivel()
    no_recorte = set(rec.RECORTE["nivel.py"])
    declarada_fora = {dono for modulo, dono in rec.FORA_DO_RECORTE if modulo == "nivel.py"}

    sem_classificacao = sorted(fecho - no_recorte - declarada_fora)
    assert not sem_classificacao, (
        "funcao(oes) no fecho de level_reading/level_labels sem classificacao:\n"
        + "".join(f"  nivel.py:{n}\n" for n in sem_classificacao)
        + "Ou ela entra em RECORTE, ou em FORA_DO_RECORTE com motivo e condicao de saida."
    )
    fantasmas = sorted(declarada_fora - fecho)
    assert not fantasmas, (
        f"declaracao de fora-do-recorte para funcao que o fecho nao alcanca mais: {fantasmas}"
    )
    assert not (no_recorte & declarada_fora), "funcao no recorte e declarada fora ao mesmo tempo"
    assert len(fecho) == RECORTE_MEDIDO["fecho_do_nivel"], (
        f"o fecho tem {len(fecho)} funcao(oes) e o relatorio cita "
        f"{RECORTE_MEDIDO['fecho_do_nivel']}"
    )
    # E AS DUAS RAIZES CONTINUAM SENDO AS DUAS: raiz que sumisse deixaria o fecho menor e a lista
    # escrita passaria a cobrir mais do que o fecho confere -- a forma silenciosa de afrouxar.
    assert {"level_reading", "level_labels"} <= fecho


def test_a_particao_dos_literais_do_recorte_e_total():
    """(P2), O ACEITE: literal de texto do recorte sem classe reprova NOMEANDO modulo, funcao e texto.

    Motivo esperado, se falhar: alguem escreveu uma frase nova em portugues dentro do recorte sem por
    no catalogo. E exatamente o acidente que esta prova existe para pegar, e ela o pega mesmo em
    funcao que nenhuma base do golden executa -- que e a metade do recorte que (P1) nao alcanca.
    """
    sem_classe = [literal for literal in rec.literais_do_recorte() if not classe(literal)]
    assert not sem_classe, (
        "literal(is) de texto dentro do recorte sem classe:\n"
        + "".join(f"  {x.modulo}:{x.dono}:{x.linha}  {x.texto!r}\n" for x in sem_classe)
        + "\nOu ele vira chave de catalogo, ou entra em LITERAIS_DECLARADOS com contagem, motivo e "
          "condicao de saida. Nao ha terceira porta."
    )


def test_os_numeros_do_recorte_e_das_classes_sao_exatos_e_nao_piso():
    """As contagens que o corpo da PR e o relatorio citam, por IGUALDADE.

    Motivo esperado, se falhar: o recorte cresceu ou encolheu. Piso nao e medida -- com piso, migrar
    metade do recorte e declarar a outra metade passaria verde.
    """
    medido_do_recorte = {
        "modulos": len(rec.RECORTE),
        "nomes": sum(len(nomes) for nomes in rec.RECORTE.values()),
        "funcoes_de_conclusao": len(rec.funcoes_de_conclusao()),
        "chamadas_de_conclusao": sum(rec.funcoes_de_conclusao().values()),
        "fecho_do_relatorio": len(rec.fecho_do_relatorio()),
        "fecho_do_nivel": len(rec.fecho_do_nivel()),
    }
    assert medido_do_recorte == RECORTE_MEDIDO, (
        f"o recorte mudou: medido {medido_do_recorte}, declarado {RECORTE_MEDIDO}"
    )
    literais = rec.literais_do_recorte()
    assert len(literais) == LITERAIS_MEDIDOS, (
        f"{len(literais)} literais com letra no recorte e o relatorio cita {LITERAIS_MEDIDOS}. "
        "Atualize no mesmo commit e diga no corpo da PR quanto mudou."
    )
    assert _por_classe() == CLASSES_MEDIDAS, (
        f"a particao por classe mudou: medido {_por_classe()}, declarado {CLASSES_MEDIDAS}"
    )


def test_todo_literal_declarado_tem_contagem_exata_motivo_e_saida():
    """Declaracao e divida com endereco: contagem que nao fecha reprova nomeando o literal.

    Motivo esperado, se falhar: alguem repetiu uma frase declarada num lugar novo (a contagem sobe) ou
    migrou uma delas (a contagem cai). Nos dois casos a declaracao deixou de descrever o repositorio.
    """
    # Conta so as ocorrencias que CAEM na classe DECLARADO. O mesmo texto pode aparecer tambem como
    # nome de estilo (`base["Title"]` dentro de `ParagraphStyle`), e ali ele ja esta classificado pela
    # estrutura: somar as duas faria a declaracao cobrar uma contagem que nao e a dela.
    contadas: dict[str, int] = {}
    for literal in rec.literais_do_recorte():
        if classe(literal) == DECLARADO:
            contadas[literal.texto] = contadas.get(literal.texto, 0) + 1
    erradas = {texto: (contadas.get(texto, 0), item.contagem)
               for texto, item in LITERAIS_DECLARADOS.items() if contadas.get(texto, 0) != item.contagem}
    assert not erradas, (
        "contagem de literal declarado que nao fecha (achado, declarado):\n"
        + "".join(f"  {t!r}: {v}\n" for t, v in sorted(erradas.items()))
    )
    for texto, item in sorted(LITERAIS_DECLARADOS.items()):
        assert len(item.motivo) > 60, f"{texto!r}: motivo curto demais"
        assert len(item.saida) > 15, f"{texto!r}: sem condicao de saida escrita"


def test_todo_token_de_sql_e_usado_por_algum_literal_de_verdade():
    """A gramatica de SQL nao pode crescer com token que ninguem precisa.

    Motivo esperado, se falhar: alguem acrescentou um token para fazer um literal passar. Token sem
    ocorrencia e a porta de tras desta particao -- bastaria declarar `"a"` como token de SQL para
    tudo virar SQL.
    """
    textos = [literal.texto for literal in rec.literais_do_recorte()]
    sem_uso = [token for token in TOKENS_SQL if not any(token in texto for texto in textos)]
    assert not sem_uso, (
        f"token(s) de SQL sem nenhuma ocorrencia no recorte: {sem_uso}. Token sem uso nao e gramatica, "
        "e permissao."
    )


# ------------------------------------------------------------------------------------------------
# A BATERIA: a particao tem de REPROVAR quando o defeito acontece, e PELO MOTIVO certo.
# ------------------------------------------------------------------------------------------------
CENAS_QUE_TEM_DE_REPROVAR = (
    ("frase em portugues", "As vendas subiram muito no período."),
    ("frase curta com acento", "Não há dados."),
    ("rotulo com maiuscula e espaco", "Total de Pedidos"),
    ("prosa sem acento", "the sales went up a lot"),
)


@pytest.mark.parametrize("nome,texto", CENAS_QUE_TEM_DE_REPROVAR, ids=[c[0] for c in CENAS_QUE_TEM_DE_REPROVAR])
def test_frase_plantada_no_recorte_nao_tem_classe(nome, texto):
    """A propriedade do instrumento: frase nova em portugues NAO cai em nenhuma classe.

    Sem isto, a particao poderia estar verde por classificar tudo -- e particao que concorda com
    qualquer repositorio nao mede nada. As cenas sao sinteticas e nao tocam o fonte.
    """
    plantado = rec.Literal("negocio.py", "_trend", 1, texto, "")
    assert not classe(plantado), (
        f"a cena {nome!r} foi classificada como {classe(plantado)!r}, e ela devia cair fora de todas "
        "as classes. A particao esta larga demais."
    )


def test_a_classe_tecnica_nao_engole_prosa_sem_acento():
    """A regra tecnica e ESTREITA de proposito: ela so afirma o que com certeza nao e prosa.

    `o_que` e identificador; `o que mede` e prosa. A diferenca e o espaco, e e so isso que a regra
    usa -- adivinhar prosa por lista de palavra seria a lista a mao de novo.
    """
    assert _tecnico("o_que")
    assert _tecnico("n_atraso_nota")
    assert not _tecnico("o que mede")
    assert not _tecnico("Indicador")
    assert not _tecnico("situação")


def test_o_sql_nunca_classifica_texto_com_acento():
    """Prosa em portugues com um token de SQL dentro continua sem classe.

    Cena: "Soma de valor NULL" tem `NULL` e tem acento em nada -- mas "Não há SELECT" tem acento, e a
    regra recusa de saida. O acento e o discriminador barato e seguro: o SQL deste repositorio e todo
    ASCII, medido.
    """
    assert _sql("SELECT 1 FROM dados")
    assert _sql(" AND ")
    assert not _sql("Não há SELECT para isto")
    assert not _sql("Período analisado")


# ================================================================================================
# (P3) AS CHAVES, NOS DOIS SENTIDOS
# ================================================================================================

def test_toda_chave_referenciada_existe_no_catalogo():
    """Chave que o codigo cita e que o catalogo nao tem estouraria em producao, no documento do cliente.

    Motivo esperado, se falhar: erro de digitacao numa chave, ou chave renomeada so de um lado.
    """
    referenciadas = rec.chaves_referenciadas()
    prefixos = {chave[:-1] for chave in referenciadas if chave.endswith("*")}
    exatas = {chave for chave in referenciadas if not chave.endswith("*")}
    faltando = sorted(chave for chave in exatas if chave not in CHAVES)
    assert not faltando, (
        "chave(s) referenciada(s) no codigo e ausente(s) do catalogo:\n"
        + "".join(f"  {c}\n" for c in faltando)
    )
    # A forma por f-string (`f"periodo.mes.{nn}"`) nao da para resolver por `ast`: o que da para
    # afirmar e que o PREFIXO tem pelo menos uma chave. Prefixo sem nenhuma chave e chave morta.
    for prefixo in sorted(prefixos):
        assert any(chave.startswith(prefixo) for chave in CHAVES), (
            f"o prefixo de chave {prefixo!r} nao casa com chave nenhuma do catalogo"
        )


# O TAMANHO DO CATALOGO, por prefixo de primeiro nivel e por total, PINADO POR IGUALDADE.
#
# O numero 214 circulava em prosa -- no plano do passo 7 e no corpo da PR #13 -- e nenhuma prova o
# sustentava: chave que entrasse ou saisse nao reprovava em lugar nenhum. Numero narrado sem nada que
# o sustente e a classe de defeito que esta serie ja pagou cinco vezes, e o marcador do README e a
# cicatriz dela. Entao ele vira pino, por prefixo (para "214 continua 214" nao esconder uma chave que
# trocou de familia) e por total.
# `nivel` entrou na PR A2 com 27 chaves (o aviso de tamanho e as duas formas do nome do campo, o
# limite de pessoas, as tres da conclusao, as sete do `o_que`, as duas do veredito de robustez, as
# quatro de "por mil", as seis de rotulo de coluna e a do foco), e `lista` subiu de 3 para 4 com
# `lista.espaco`, o separador das sentencas opcionais do `o_que`.
CHAVES_POR_PREFIXO = {"enum": 31, "lista": 4, "marca": 1, "negocio": 116, "nivel": 27,
                      "painel": 66,
                      # A FAMILIA DA E2a DO POS-PASSO 7: o cromo do painel HTML exportado --
                      # o que o `painel.jsx` desenha em tempo de execucao, que nenhum irmao
                      # `{chave, args}` cobria. 31 = o cabecalho e o rodape (9), o seletor de
                      # tema e a impressao (5), o aviso de fotografia, o bloco do resumo
                      # executivo (6), o cartao de indicador (5), o cartao de painel (4) e a
                      # mensagem de malha ausente.
                      "painel_html": 31,
                      "periodo": 14, "resumo": 50,
                      # A chave que o passo 7 acrescentou: a nota de protecao de grupos pequenos, que
                      # ate `81b789b` era f-string em portugues dentro de `sigilo.py`.
                      "sigilo": 1,
                      # A FAMILIA QUE A PR DO ROTULO DE COLUNA POR IDIOMA ACRESCENTOU: o texto de
                      # `rotulos.py`, que era a ultima superficie do resumo com portugues escrito
                      # dentro do codigo. 87 = 50 nomes de coluna (`PHRASES`) + 30 palavras
                      # (`PORTUGUESE`) + 4 molduras + 3 preposicoes. As duas ultimas familias nao
                      # estavam no plano, que modelava o modulo como "token -> palavra" e nao viu a
                      # maquina de concordancia; o inventario das gavetas em
                      # `tests/test_rotulos_por_idioma.py` tem a medida de cada item com a unidade e o
                      # instrumento ao lado.
                      "rotulos": 87,
                      # A FAMILIA QUE A E3a (mecanismo do dossie) ACRESCENTOU: 223 chaves do texto
                      # que o dossie de auditoria GRAVA -- os seis criterios, os nove resultados
                      # textuais de teste, as cinco dimensoes de aptidao, os motivos do parecer, as
                      # tres causas de divergencia, os vinte e dois itens do checklist com area,
                      # risco e recomendacao, a linhagem, as quatro situacoes da conciliacao e as 43
                      # da trilha de eventos. Zero traducao: o portugues sai byte a byte, e o ingles
                      # delas e a E3b. A `evidencia` de item de checklist NAO esta aqui -- ela e DADO
                      # por decisao do dono (17/12) e fica na gaveta `dado` do inventario.
                      "dossie": 223,
                      # A FAMILIA DA E2b: o texto do PACOTE DO POWER BI. 22 = as 20 do LEIA-ME
                      # (`exportacao.readme.*`: as 18 linhas com texto, mais a queda `base inteira`
                      # do rotulo de periodo, mais a linha NOVA sobre os nomes de medida) e as 2 do
                      # comentario da consulta do Power Query (`exportacao.power_query.*`).
                      #
                      # O DESPACHO DIZIA "13 linhas de hoje mais uma nova", e a medida sobre
                      # `b7b0df1` diz outra coisa: `exportacao._readme` monta 21 elementos de lista,
                      # dos quais 18 sao linha com texto (tres sao linha em branco entre blocos, e
                      # linha em branco nao vira chave -- nao ha o que traduzir nela, e uma chave de
                      # valor vazio e exatamente o que a pagina de revisao do dono nao consegue
                      # revisar). Divergencia reportada, nao ajustada para bater.
                      #
                      # OS NOVE NOMES DE MEDIDA NAO ESTAO AQUI, por decisao do dono de 17/12: em
                      # Power BI o nome da medida E o identificador, e po-lo no catalogo e o primeiro
                      # passo para traduzi-lo. Veja `tests/pinos_painel.py` e
                      # `tests/test_pacote_do_power_bi_por_idioma.py`.
                      "exportacao": 22}
# 215 ate `0def2ee`; 243 com as 27 chaves de `nivel.*` e `lista.espaco`, acrescentadas na PR A2; 330
# com as 87 de `rotulos.*`; 397 com as de `painel.*`; 620 com as 223 de `dossie.*` da E3a; 651 com
# as 31 de `painel_html.*` da E2a. O total NAO e escrito a mao: a asercao o confere contra a soma
# das familias E contra `len(CHAVES)`, que sai do arquivo de catalogo -- e o 651 foi REMEDIDO sobre
# o catalogo resultante do rebase, nao somado aos dois lados.
# 673 com as 22 de `exportacao.*` da E2b (o LEIA-ME e o comentario do Power Query do pacote).
CHAVES_MEDIDAS = 673


def test_o_tamanho_do_catalogo_e_pinado_por_prefixo_e_por_total():
    """Chave que entra ou sai reprova NOMEANDO a familia, e nao so o total.

    Motivo esperado, se falhar: o catalogo cresceu ou encolheu. Se foi de proposito, atualize os dois
    pinos no mesmo commit e diga no corpo da PR qual superficie entrou -- e o mesmo contrato do
    marcador do README.

    POR PREFIXO E NAO SO POR TOTAL, e a diferenca e medida: um total fecha por acidente quando uma
    chave sai de uma familia e outra entra em outra. Foi exatamente assim que a contagem de
    `FORA_DA_VARREDURA` fechou em 102 com uma entrada errada, em `tests/test_formato_unico.py`.
    """
    medido: dict[str, int] = {}
    for chave in CHAVES:
        prefixo = chave.partition(".")[0]
        medido[prefixo] = medido.get(prefixo, 0) + 1
    assert medido == CHAVES_POR_PREFIXO, (
        f"o catalogo mudou de tamanho por familia: medido {medido}, declarado {CHAVES_POR_PREFIXO}"
    )
    assert len(CHAVES) == CHAVES_MEDIDAS == sum(CHAVES_POR_PREFIXO.values()), (
        f"{len(CHAVES)} chaves no catalogo e esta declarado {CHAVES_MEDIDAS} "
        f"(soma dos prefixos: {sum(CHAVES_POR_PREFIXO.values())})"
    )


# ------------------------------------------------------------------------------------------------
# (k) AS FORMAS COM PARENTESES: a outra nao-mudanca deliberada do passo 7.
#
# `regra(s) ativa(s)` e `coluna(s)` sao as duas unicas chaves do catalogo que escrevem o plural entre
# parenteses em vez de usar a regra de plural da gramatica. A gramatica TEM `plural`, e por isso a
# vontade de "consertar" essas duas e permanente. O dono decidiu em 2026-12-15 que elas FICAM: a forma
# com parenteses e a que o produto entrega desde antes do catalogo, e troca-la mudaria portugues
# entregue -- que e o que nenhuma PR desta serie faz.
# ------------------------------------------------------------------------------------------------
# A TERCEIRA entra com a E3a, pelo MESMO motivo das duas primeiras e com a mesma decisao: a leitura
# de `_caution` do dossie escreve `coluna(s) precisam de revisao` desde antes do catalogo, e trocar a
# forma por plural de verdade mudaria portugues ENTREGUE -- que e o que nenhuma PR desta serie faz. A
# PR do dossie copiou a frase do sitio para a chave byte a byte, parentese incluido.
#
# (As outras formas com parentese que a E3a trouxe -- `item(ns)`, `painel(éis)`, `possível(is)` -- nao
# casam com o padrao `\w+\(s\)` desta guarda e por isso nao entram neste conjunto. Isso e propriedade
# do PADRAO e nao da decisao: a decisao vale para todas, e esta guarda so ve as de `(s)`.)
CHAVES_COM_PARENTESES = {"resumo.base.correcoes", "resumo.protecao.por_coluna",
                         "dossie.metodo.cuidado.leitura"}

# E as que usam PLURAL DE VERDADE. Sao tres desde a E3a.
#
# A TERCEIRA e `dossie.criterio.temporal.resultado`, e ela nasceu com plural de verdade pelo mesmo
# motivo que `sigilo.nota`: a forma antiga dela JA ERA uma escolha entre duas palavras
# (`'mês' if meses == 1 else 'meses'`), e nao um parentese. Migrar um ternario de palavra para
# `plural` nao muda o portugues entregue -- muda quem escolhe a palavra, do sitio para a gramatica.
#
# E o ramo dela NAO usa `#`: ele interpola `{num_meses}`, porque `#` chama `formato.inteiro`, que
# AGRUPA milhar, e a f-string de `d5180c8` escrevia a contagem crua. Com `#`, um periodo de mais de
# mil meses sairia `1.032 meses` onde o produto escrevia `1032 meses`. Medido pela cena `mil_meses`
# de `tests/test_frases_do_dossie.py`.
# A QUARTA entrou na E2a: `painel_html.grupos_pequenos`, o aviso de grupo pequeno do PAINEL exportado.
# Ela e irma da do resumo e nasceu com plural de verdade pelo mesmo motivo das outras duas que nao sao
# do resumo: a forma antiga dela JA ERA um ternario de palavra dentro do `painel.jsx`
# (`small === 1 ? "grupo tem" : "grupos tem"`), e nao um parentese. Migrar ternario de palavra para
# `plural` nao muda o portugues entregue.
#
# E O RAMO DELA TAMBEM NAO USA `#`, pelo mesmo motivo medido na chave do dossie: `#` chama
# `formato.inteiro`, que AGRUPA milhar, e o `{small}` do JSX saia cru pelo `String()` do React. Com
# `#`, uma analise com mais de mil grupos pequenos sairia `1.032 grupos tem` onde o produto escrevia
# `1032 grupos tem`. A contagem fica FORA da mensagem, interpolada pelo sitio, e por isso o portugues
# sai identico -- afirmado pelos seis goldens de painel.
CHAVES_COM_PLURAL_DE_VERDADE = {"resumo.grupos_pequenos.aviso", "sigilo.nota",
                                "dossie.criterio.temporal.resultado",
                                "painel_html.grupos_pequenos"}
PARENTESES = re.compile(r"\w+\(s\)")


def test_as_formas_com_parenteses_sao_decisao_nos_dois_idiomas():
    """DECISAO DO DONO, 2026-12-15, NAO-MUDANCA DELIBERADA: as duas chaves ficam com `(s)`.

    O conjunto e pinado POR IGUALDADE nos dois sentidos: chave nova com `(s)` reprova (alguem escreveu
    uma forma com parenteses onde cabia plural de verdade) e chave que perdeu o `(s)` reprova tambem
    (alguem "consertou" uma das tres e mudou o portugues entregue). Foi assim que a terceira entrou:
    a E3a nao a escolheu, ela reprovou aqui e a decisao foi registrada.

    E NENHUMA DAS DUAS USA `plural`: se usasse, o parentese seria decoracao em cima de uma regra que ja
    escolhe a palavra, e a frase sairia com as duas coisas.

    Vale para TODO catalogo que existir -- hoje so `pt-BR`; quando `en-US` entrar, a mesma prova cobra
    `rule(s)` e `column(s)` nas mesmas chaves, sem `plural`. A terceira ainda nao existe em `en-US`:
    ela esta em `pendentes.dossie`, e e por isso que este caso conta por catalogo e nao no total.

    Motivo esperado, se falhar: alguem trocou uma das duas por plural real, ou acrescentou uma forma
    com parenteses nova sem decidir.
    """
    for idioma, catalogo in sorted(mensagens.CATALOGOS.items()):
        achadas = {chave for chave, texto in catalogo.mensagens.items() if PARENTESES.search(texto)}
        # A DECISAO SO SE COBRA SOBRE O QUE O CATALOGO TEM. Chave que o traduzido ainda nao tem e
        # PENDENCIA DECLARADA, nao decisao desfeita: exigi-la aqui faria esta guarda reprovar toda PR
        # de mecanismo que acrescente chave ao padrao antes de o ingles dela existir -- e a pendencia
        # ja tem instrumento proprio (`pendentes.<superficie>`, derivado, em test_portao_de_idioma).
        # Entao: o que esta no catalogo tem de ser exatamente a decisao INTERSECTADA com ele, e o que
        # falta tem de estar na lista de pendencia daquele catalogo.
        pendentes = {chave for lista in catalogo.pendentes.values() for chave in lista}
        esperadas = {chave for chave in CHAVES_COM_PARENTESES
                     if chave in catalogo.mensagens or chave not in pendentes}
        assert achadas == esperadas, (
            f"{idioma}: as chaves com forma `(s)` mudaram.\n"
            f"  so no catalogo: {sorted(achadas - esperadas)}\n"
            f"  so na decisao: {sorted(esperadas - achadas)}"
        )
        faltando = sorted(CHAVES_COM_PARENTESES - achadas)
        assert all(chave in pendentes for chave in faltando), (
            f"{idioma}: chave(s) com forma `(s)` fora do catalogo E fora da pendencia: {faltando}")
        assert len(achadas) + len(faltando) == 3, (
            f"{idioma}: o conjunto esta pinado em 3 e mediu {len(achadas)} no catalogo mais "
            f"{len(faltando)} em pendencia")
        for chave in sorted(achadas):
            assert "plural" not in catalogo.mensagens[chave], (
                f"{idioma}:{chave} usa `plural` E forma com parenteses ao mesmo tempo"
            )
    # E a gramatica CONTINUA tendo plural de verdade, usado por quem precisa dele: a decisao e sobre
    # estas duas chaves, nao sobre a regra. Sem isto, "nao usa plural" passaria verde num catalogo que
    # tivesse perdido o plural inteiro. Sao DUAS chaves com plural desde o passo 7: a segunda e
    # `sigilo.nota`, que escolhe entre `linha` e `linhas` -- e ela nasceu ja com plural de verdade,
    # porque a forma antiga dela ja era um `if total == 1` e nao um parentese.
    com_plural = {chave for chave, texto in CATALOGO.mensagens.items() if "plural" in texto}
    assert com_plural == CHAVES_COM_PLURAL_DE_VERDADE, (
        f"as chaves com plural de verdade mudaram: {sorted(com_plural)}"
    )


def test_toda_chave_do_catalogo_e_referenciada_ou_e_de_familia_declarada():
    """O OUTRO SENTIDO: chave que ninguem usa e peso morto, e peso morto esconde chave errada.

    Motivo esperado, se falhar: alguem migrou um sitio de volta para literal e deixou a chave para
    tras, ou escreveu uma chave que nenhum codigo pede.

    As FAMILIAS existem porque `ast` nao resolve `f"periodo.mes.{nn}"`: a chave e montada em tempo de
    execucao. Cada familia e declarada com o prefixo e com a CONTAGEM EXATA de membros, para o
    "declarei uma familia" nao virar "declarei tudo".
    """
    familias = {
        "periodo.mes.": (12, "os doze meses, montados por `f\"periodo.mes.{text[5:7]}\"`"),
        "negocio.papel.": (15, "os quinze papeis de coluna, montados por `f\"negocio.papel.{role}\"`"),
        "negocio.forca.": (4, "as quatro forcas de correlacao, por `f\"negocio.forca.{codigo}\"`"),
        "negocio.entidade.": (2, "produtos e categorias, por `f\"negocio.entidade.{...}\"`"),
        "negocio.grande.": (5, "as tres unidades da notacao larga (mil, milhoes, bilhoes), a forma "
                               "sem unidade e a que junta numero e unidade"),
        "enum.": (31, "os vinte e nove pares (enum, codigo) mais as duas formas do aviso de valor "
                      "nao reconhecido, montados por `f\"enum.{enum}.{codigo}\"`"),
        "rotulos.coluna.": (50, "os cinquenta nomes de coluna de `rotulos.PHRASES`, montados por "
                                "`f\"{PREFIXO_DA_COLUNA}{name}\"` em `rotulos._base`"),
        "rotulos.palavra.": (30, "as trinta palavras acentuadas de `rotulos.PORTUGUESE`, montadas "
                                 "por `f\"{PREFIXO_DA_PALAVRA}{token}\"` em `rotulos._word`"),
        # ---- A E3a: as cinco familias do dossie montadas por codigo em tempo de execucao. Cada uma
        # tem UM lugar que monta a chave, e a contagem e o que prende o tamanho dela.
        "dossie.criterio.": (19, "os seis criterios, com `criterio`, `resultado` e `porque` cada "
                                 "(mais a segunda forma do resultado de abrangencia temporal), "
                                 "montados por `f\"dossie.criterio.{codigo}.{campo}\"` em "
                                 "`evidence._criterio`"),
        "dossie.metodo.": (50, "os nove sitios de `_result` com `metodo`, `hipotese`, `leitura` e as "
                               "ressalvas de cada um, mais a ressalva de amostra, montados por "
                               "`f\"dossie.metodo.{codigo}.{campo}\"` em `evidence._metodo`"),
        "dossie.aptidao.": (10, "as cinco dimensoes de `fitness`, com `nome` e `leitura`, montadas "
                                "por `f\"dossie.aptidao.{codigo}.{campo}\"` em `evidence._dimensao`"),
        "dossie.divergencia.": (13, "as tres causas de divergencia com quatro campos cada (a forma "
                                    "minuscula da causa e chave propria, porque a gramatica do "
                                    "catalogo nao tem funcao de caixa), mais a frase da sintese"),
        "dossie.checklist.": (74, "os vinte e dois itens com `pergunta` e, em dezenove deles, `risco` "
                                  "e `recomendacao`, mais os catorze rotulos de area, montados por "
                                  "`f\"dossie.checklist.{codigo}.{campo}\"` em `audit_checks._item`"),
        "dossie.conciliacao.status.": (4, "as quatro situacoes de uma linha de conciliacao, montadas "
                                          "por `f\"dossie.conciliacao.status.{codigo}\"` em "
                                          "`audit_checks._situacao`"),
        "dossie.trilha.evento.": (31, "os trinta e um nomes de evento da trilha, montados por "
                                      "`f\"dossie.trilha.evento.{codigo}\"` em "
                                      "`audit._mensagem_do_evento`"),
        "dossie.trilha.destino.": (5, "os cinco destinos de exportacao, montados por "
                                      "`f\"dossie.trilha.destino.{tipo}\"` em "
                                      "`audit._mensagem_do_destino`"),
        "dossie.trilha.detalhe.": (7, "os cinco pedacos de contagem do detalhe (montados por "
                                      "`f\"dossie.trilha.detalhe.{sufixo}\"` em `audit._contagens`), "
                                      "mais o pedaco de destino e o travessao do detalhe vazio"),
        # A PR D: a unidade do painel de pedidos e montada por `f"painel.unidade.{unit}"` em
        # `negocio.build_panels`, onde `unit` e `pedidos` ou `registros`. As outras tres chaves da
        # familia (`clientes`, `dias`, `escala`) sao citadas LITERALMENTE e `ast` as acha; a declaracao
        # cobre a familia inteira porque a contagem e o que prende o tamanho dela.
        "painel.unidade.": (5, "as cinco unidades de painel; `pedidos` e `registros` sao montadas por "
                               "`f\"painel.unidade.{unit}\"` em `negocio.build_panels`"),
        # A E2a: as 31 chaves do cromo do painel HTML sao citadas pelo `painel.jsx`, e `ast` nao
        # ve JavaScript. Quem as prende por IGUALDADE nos dois sentidos -- o que o painel le e o
        # que o recorte embute -- e `tests/test_painel_html_por_idioma.py`, que deriva as chaves
        # do proprio JSX pelo parser que COMPILA a tela. A declaracao aqui e a contagem, que e o
        # que impede "declarei uma familia" de virar "declarei tudo".
        "painel_html.": (31, "o cromo do painel HTML exportado, citado por `t(data.catalogo, ...)` "
                             "no `painel.jsx` e recortado por `exportacao.catalogo_do_painel`"),
        # A E2b: as duas familias do PACOTE DO POWER BI. `exportacao._readme` monta a chave por
        # `f"exportacao.readme.{sufixo}"` sobre `LINHAS_DO_README`, e `exportacao.power_query` monta a
        # dele sobre `LINHAS_DO_COMENTARIO` -- `ast` ve o prefixo e nao a chave, entao a declaracao
        # aqui e a CONTAGEM, que e o que impede "declarei uma familia" de virar "declarei tudo".
        #
        # O PREFIXO E ESCRITO INLINE NA CHAMADA, e nao por uma constante de modulo, e isso e escolha
        # com motivo: `chaves_por_modulo` (que e de onde `pendentes.painel` sai) so reconhece f-string
        # cujo PRIMEIRO pedaco e literal. Com o prefixo numa constante, as 22 chaves entrariam no
        # catalogo sem superficie nenhuma reivindica-las e a pendencia delas cairia na lista do
        # RESUMO, que e a lista do portao -- o mesmo furo que a E2a mediu no `painel.jsx`.
        "exportacao.readme.": (20, "as 18 linhas com texto do LEIA-ME do pacote, mais a queda do "
                                   "rotulo de periodo (`base inteira`) e a linha nova sobre os nomes "
                                   "de medida, montadas por `f\"exportacao.readme.{sufixo}\"` em "
                                   "`exportacao._readme`"),
        "exportacao.power_query.": (2, "as duas linhas do comentario de `carregar.pq`, montadas por "
                                       "`f\"exportacao.power_query.{sufixo}\"` em "
                                       "`exportacao.power_query`. A marca `// ` fica no sitio: ela e "
                                       "sintaxe da linguagem M, e traducao que a perdesse quebraria "
                                       "a consulta na mao do cliente"),
    }
    citadas = rec.chaves_citadas()
    de_familia = {chave for chave in CHAVES if any(chave.startswith(p) for p in familias)}
    sobrando = sorted(CHAVES - citadas - de_familia)
    assert not sobrando, (
        "chave(s) do catalogo que nenhum codigo referencia:\n" + "".join(f"  {c}\n" for c in sobrando)
        + "Ou ela ganha consumidor, ou sai do catalogo, ou entra numa familia declarada."
    )
    for prefixo, (quantas, motivo) in sorted(familias.items()):
        membros = [chave for chave in CHAVES if chave.startswith(prefixo)]
        assert len(membros) == quantas, (
            f"a familia {prefixo!r} tem {len(membros)} membro(s) e esta declarada com {quantas} "
            f"({motivo})"
        )


def test_nenhuma_chave_renderizada_deixa_marca_de_gabarito():
    """ANTI-VAZAMENTO: toda mensagem renderizada com argumento sintetico nao deixa `{` nem `a.b.c`.

    Motivo esperado, se falhar: um `{` desbalanceado numa mensagem, ou um argumento que ficou sem
    valor e saiu como o proprio nome. Os dois chegariam ao documento do cliente com cara de defeito.
    """
    vazando = []
    for chave, texto in sorted(CATALOGO.mensagens.items()):
        nos = mensagens.analisar(texto)
        args = _argumentos_sinteticos(nos)
        # POR `render` E NAO POR `t`, desde o passo 7: os argumentos sinteticos de `num_` sao
        # ESPECIFICACAO, que e a forma que o cofre guarda, e quem a resolve e `render`. Passa-los a
        # `t` mediria a forma que o produto nao grava mais.
        saida = mensagens.render(mensagens.especificacao(chave, **args), mensagens.IDIOMA_PADRAO)
        if "{" in saida or "}" in saida:
            vazando.append((chave, saida, "chave de gabarito no texto"))
        if re.search(r"\b[a-z_]+\.[a-z_]+\.[a-z_0-9]+\b", saida):
            vazando.append((chave, saida, "parece uma chave de catalogo vazada"))
    assert not vazando, "".join(f"  {c}: {s!r} ({m})\n" for c, s, m in vazando)


def _argumentos_sinteticos(nos: list) -> dict:
    """Um valor por argumento da mensagem, pelo PREFIXO do nome. Nenhum dado real."""
    args: dict = {}
    for nome, _valor in _nomes_de_argumento(nos):
        if nome.startswith("n_"):
            args[nome] = 2
        elif nome.startswith("num_"):
            # ESPECIFICACAO, e nao string: e a forma que o passo 7 grava. O valor escolhido passa do
            # milhar de proposito -- abaixo de 999,95 o agrupamento nem aparece, e um gabarito vazado
            # num numero pequeno passaria despercebido.
            args[nome] = mensagens.numero(1234.56, 2)
        elif nome.startswith("cod_"):
            args[nome] = "outro_codigo_qualquer"
        elif nome.startswith("data_"):
            args[nome] = "2026-12"
        else:
            args[nome] = "VALOR SINTETICO"
    return args


def _nomes_de_argumento(nos: list) -> list[tuple[str, str]]:
    achados: list[tuple[str, str]] = []
    for no in nos:
        if isinstance(no, mensagens._Argumento):
            achados.append((no.nome, "argumento"))
        elif isinstance(no, mensagens._Contagem):
            achados.append((no.nome, "contagem"))
        elif isinstance(no, (mensagens._Plural, mensagens._Selecao)):
            achados.append((no.nome, "seletor"))
            for ramo in no.ramos.values():
                achados += _nomes_de_argumento(ramo)
    return achados


# ================================================================================================
# AS TABELAS QUE TEM DUAS FONTES: o catalogo e o mapa de hoje. Igualdade nos DOIS sentidos.
# ================================================================================================

def test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria():
    """O RISCO declarado do passo 6: duas fontes para o rotulo de enum.

    `rotulos_auditoria.ENUMS` continua sendo a tabela CONGELADA de identidade do passo 4 -- as guardas
    de premissa e `GRAVADOS_0_22` dependem dela --, e o texto que o documento imprime passa a vir do
    catalogo. Se as duas divergirem, o passo 4 reprova pela premissa e o 6 por aqui.

    Motivo esperado, se falhar: alguem editou a redacao de um rotulo num dos dois lugares.
    """
    do_catalogo = {chave[len("enum."):]: texto for chave, texto in CATALOGO.mensagens.items()
                   if chave.startswith("enum.") and not chave.startswith("enum.nao_reconhecido.")}
    do_mapa = {f"{enum}.{codigo}": rotulo for enum, tabela in ENUMS.items()
               for codigo, rotulo in tabela.items()}
    assert do_catalogo == do_mapa, (
        "o catalogo e o mapa de enums divergiram.\n"
        f"  so no catalogo: {sorted(set(do_catalogo) - set(do_mapa))}\n"
        f"  so no mapa: {sorted(set(do_mapa) - set(do_catalogo))}\n"
        f"  texto diferente: {sorted(k for k in set(do_catalogo) & set(do_mapa) if do_catalogo[k] != do_mapa[k])}"
    )
    # 29 pares, e nao 23. O plano cita 23, que e o numero de ROTULOS DISTINTOS (`ROTULOS`): "Alta"
    # serve a tres enums, "Atencao" e "Nao aplicavel" a dois cada. O catalogo nao deduplica por
    # VALOR, de proposito -- `severidade.alta` e ma noticia e `relevancia.alta` e boa, e a traducao
    # divergindo e a prova de que a regra esta certa.
    assert len(do_mapa) == 29, f"{len(do_mapa)} pares (enum, codigo); o relatorio cita 29"


def test_os_rotulos_de_papel_do_catalogo_sao_exatamente_os_de_negocio_roles():
    """A outra tabela com duas fontes: os nomes dos papeis de coluna.

    `negocio.ROLES` continua indo para a TELA (`rotulos_papeis` no payload), e o limite da leitura
    ("faltam colunas de: ...") passa a sair do catalogo. Divergencia reprova aqui.
    """
    do_catalogo = {chave[len("negocio.papel."):]: texto for chave, texto in CATALOGO.mensagens.items()
                   if chave.startswith("negocio.papel.")}
    assert do_catalogo == negocio.ROLES, (
        f"  so no catalogo: {sorted(set(do_catalogo) - set(negocio.ROLES))}\n"
        f"  so em ROLES: {sorted(set(negocio.ROLES) - set(do_catalogo))}\n"
        f"  texto diferente: {sorted(k for k in set(do_catalogo) & set(negocio.ROLES) if do_catalogo[k] != negocio.ROLES[k])}"
    )


def test_as_palavras_de_entidade_do_catalogo_sao_as_de_entity_words():
    """`ENTITY_WORDS` continua nomeando o painel; o texto da conclusao sai do catalogo."""
    do_catalogo = {chave[len("negocio.entidade."):]: texto
                   for chave, texto in CATALOGO.mensagens.items()
                   if chave.startswith("negocio.entidade.")}
    assert do_catalogo == {valor: valor for valor in negocio.ENTITY_WORDS.values()}, (
        f"catalogo {do_catalogo}, ENTITY_WORDS {negocio.ENTITY_WORDS}"
    )


@pytest.mark.parametrize("rho", [0.0, 0.05, 0.1, 0.25, 0.3, 0.45, 0.5, 0.8, 1.0,
                                 -0.05, -0.1, -0.3, -0.5, -1.0])
def test_toda_palavra_de_strength_tem_codigo_e_o_codigo_tem_chave(rho):
    """A forca da correlacao: de TEXTO para CODIGO, e o codigo tem de existir no catalogo.

    Motivo esperado, se falhar: `correlacao.strength` passou a devolver uma palavra nova. Sem esta
    guarda, a palavra nova viraria `KeyError` dentro do gerador do resumo -- no documento do cliente.
    """
    palavra = strength(rho)
    assert palavra in negocio.CODIGO_DA_FORCA, (
        f"`strength({rho})` devolveu {palavra!r}, que nao esta em `negocio.CODIGO_DA_FORCA`"
    )
    assert f"negocio.forca.{negocio.CODIGO_DA_FORCA[palavra]}" in CHAVES
    assert mensagens.render(negocio._forca(palavra), mensagens.IDIOMA_PADRAO) == palavra, (
        "o texto do catalogo para esta forca nao e o que `strength` devolve"
    )


def test_o_cabecalho_dos_indicadores_sai_do_catalogo_e_tem_cinco_colunas():
    """O cabecalho e derivado das chaves, e o numero de colunas tem de bater com as larguras."""
    assert len(report.CHAVES_DO_CABECALHO) == len(report.INDICATOR_WIDTHS) == 5
    assert report.indicator_head() == ["Indicador", "Valor", "Meses recentes", "Meta", "O que mede"]


# ================================================================================================
# A GRAMATICA: os mesmos vetores nos dois runtimes
# ================================================================================================

def _vetores() -> dict:
    return json.loads(VETORES.read_text(encoding="utf-8"))


def test_os_vetores_cobrem_as_quatro_formas_e_os_canarios():
    """PISO DE CEGUEIRA dos vetores: bateria vazia passa vazia.

    Motivo esperado, se falhar: alguem reduziu os vetores. Sem piso, apagar os canarios faria a
    gramatica "valer nos dois runtimes" por nao medir nada.
    """
    vetores = _vetores()
    assert len(vetores["validos"]) >= 25, "poucos vetores validos"
    assert len(vetores["canarios"]) >= 18, "poucos canarios de gramatica"
    textos = " ".join(caso["texto"] for caso in vetores["validos"])
    assert "plural" in textos and "select" in textos and "#" in textos and "'{'" in textos, (
        "os vetores validos nao exercitam as quatro formas da gramatica"
    )
    canarios = " ".join(caso["texto"] for caso in vetores["canarios"])
    assert "number" in canarios and "date" in canarios, (
        "os canarios nao cobrem a rejeicao de `number` e de `date`, que e a regra que mantem a "
        "formatacao dentro do modulo de formato"
    )
    # E A BATERIA EXERCITA OS DOIS IDIOMAS no ramo de plural, nos quatro valores de cada um.
    # Sem este piso, a tabela de `REGRAS_DE_PLURAL` existiria sem nenhum vetor passando por ela.
    por_idioma: dict[str, set] = {}
    for caso in vetores["validos"]:
        if "plural" in caso["texto"]:
            idioma = caso.get("idioma", mensagens.IDIOMA_PADRAO)
            por_idioma.setdefault(idioma, set()).add(
                next(iter(caso["args"].values())) if caso["args"] else None)
    assert set(mensagens.REGRAS_DE_PLURAL) <= set(por_idioma), (
        f"idioma(s) de `REGRAS_DE_PLURAL` sem vetor de plural: "
        f"{sorted(set(mensagens.REGRAS_DE_PLURAL) - set(por_idioma))}"
    )
    for idioma in mensagens.REGRAS_DE_PLURAL:
        assert {0, 1, 2, 5} <= por_idioma[idioma], (
            f"{idioma}: os vetores de plural nao cobrem n em 0, 1, 2 e 5; e na FRONTEIRA que a regra "
            f"de um idioma difere da de outro, e so ela distingue as regras que cabem nos dois ramos"
        )


# ================================================================================================
# A REGRA DE PLURAL POR IDIOMA
# ================================================================================================

def test_o_ramo_de_plural_consulta_o_idioma_e_nao_a_regra_do_portugues():
    """O ACHADO QUE ESTE COMMIT CONSERTA, afirmado pelo comportamento e nao pela forma do codigo.

    Ate aqui o ramo de plural saia de `_plural_pt_br(valor)`, chamada por `_render`
    INCONDICIONALMENTE: o `idioma` estava no mesmo corpo, usado dois ramos acima para
    `formato.inteiro(..., idioma=idioma)`, e o ramo de plural nao o consultava. Nada ficava
    vermelho, porque a regra do projeto COINCIDE com a do ingles -- o defeito era SILENCIO, nao
    comportamento, e por isso ele precisa de um caso que afirme a consulta.

    A CENA E SINTETICA: um idioma de mentira cuja regra poe `0` e `1` no `one`, como o frances. Se
    o ramo nao consultasse o idioma, ele responderia `other` para `0` e a cena ficaria vermelha.

    Motivo esperado, se falhar: alguem voltou a escolher o ramo por uma regra fixa.
    """
    texto = "{n, plural, one{um} other{muitos}}"
    assert [mensagens.renderizar(texto, "pt-BR", n=n) for n in (0, 1, 2)] == ["muitos", "um", "muitos"]
    assert [mensagens.renderizar(texto, INGLES, n=n) for n in (0, 1, 2)] == ["muitos", "um", "muitos"]
    frances = mensagens.RegraDePlural(valores_de_one=frozenset({0, 1}))
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(mensagens.REGRAS_DE_PLURAL, "zz-ZZ", frances)
        assert [mensagens.renderizar(texto, "zz-ZZ", n=n) for n in (0, 1, 2)] == ["um", "um", "muitos"], (
            "o ramo de plural nao consultou a regra do idioma: com ele cego, o proximo idioma cuja "
            "fronteira seja diferente da portuguesa recebe ramificacao portuguesa em silencio"
        )


def test_o_conjunto_de_idiomas_com_regra_de_plural_e_pinado_por_igualdade():
    """A QUEDA DE `regra_de_plural()` E SILENCIOSA, entao o conjunto dela e pinado.

    Mesma forma de `rotulos.IDIOMAS_COM_GRAMATICA`, e pelo mesmo motivo: a queda existe para o
    pseudo-idioma `xx`, que mede TEXTO e nao gramatica, e para idioma de VERDADE ela e furo. Com o
    pino, idioma real sem regra fica vermelho aqui; `xx` continua caindo por DESENHO.

    Motivo esperado, se falhar: `REGRAS_DE_PLURAL` ganhou ou perdeu idioma, ou um idioma entrou em
    `IDIOMAS_DISPONIVEIS` sem regra declarada.
    """
    assert mensagens.IDIOMAS_COM_REGRA_DE_PLURAL == frozenset({mensagens.IDIOMA_PADRAO, INGLES}), (
        f"os idiomas com regra de plural mudaram: {sorted(mensagens.IDIOMAS_COM_REGRA_DE_PLURAL)}"
    )
    assert mensagens.IDIOMAS_COM_REGRA_DE_PLURAL == frozenset(mensagens.REGRAS_DE_PLURAL)
    sem_regra = sorted(set(mensagens.IDIOMAS_DISPONIVEIS) - mensagens.IDIOMAS_COM_REGRA_DE_PLURAL)
    assert not sem_regra, (
        f"idioma(s) disponivel(eis) sem regra de plural declarada: {sem_regra}. Eles cairiam na "
        "regra portuguesa em silencio, e o ramo sairia escolhido pela fronteira errada."
    )
    # E A QUEDA CONTINUA VALENDO para quem nao e idioma do produto: e dela que o pseudo-idioma vive.
    assert mensagens.regra_de_plural("xx") == mensagens.REGRAS_DE_PLURAL[mensagens.IDIOMA_PADRAO]
    assert mensagens.regra_de_plural() == mensagens.REGRAS_DE_PLURAL[mensagens.IDIOMA_PADRAO]


def test_o_parser_recusa_ramo_de_plural_fora_dos_dois_nos_dois_runtimes():
    """O QUE FICA ALTO: idioma que precisa de `few`/`many`/`zero` reprova na LEITURA do catalogo.

    Esta e a outra metade da resposta sobre o ramo de plural, e ela ja valia antes da tabela: a
    recusa do parser e o que impede `ru`, `pl` e `ar` de entrarem em silencio. A tabela trata do
    caso que o parser NAO pega -- mesmos dois ramos, fronteira diferente. Os dois escritos juntos
    para ninguem contar com a tabela onde quem protege e o parser, nem o contrario.

    Motivo esperado, se falhar: o parser passou a aceitar ramo do CLDR. O canario `plural com ramo
    few` dos vetores roda a mesma recusa nos dois runtimes.
    """
    for ramo in ("few", "many", "zero", "two"):
        with pytest.raises(mensagens.ErroDeGramatica, match="one"):
            mensagens.analisar("{n, plural, one{a} %s{b} other{c}}" % ramo)
    # E `select` continua aceitando qualquer codigo: a restricao e de PLURAL, e so dela.
    assert mensagens.renderizar("{x, select, few{a} other{c}}", x="few") == "a"


def test_os_vetores_da_gramatica_valem_em_python():
    """A gramatica em Python, vetor por vetor, inclusive os que TEM de falhar o parse."""
    vetores = _vetores()
    maus = []
    for caso in vetores["validos"]:
        try:
            saida = mensagens.renderizar(caso["texto"], caso.get("idioma", mensagens.IDIOMA_PADRAO),
                                         **caso["args"])
        except Exception as erro:  # noqa: BLE001
            maus.append(f"  {caso['nome']}: estourou {erro!r}")
            continue
        if saida != caso["esperado"]:
            maus.append(f"  {caso['nome']}: esperado {caso['esperado']!r}, saiu {saida!r}")
    for caso in vetores["canarios"]:
        try:
            mensagens.analisar(caso["texto"])
        except mensagens.ErroDeGramatica:
            continue
        except Exception as erro:  # noqa: BLE001
            maus.append(f"  {caso['nome']}: estourou {erro!r} em vez de ErroDeGramatica")
            continue
        maus.append(f"  {caso['nome']}: o parser ACEITOU {caso['texto']!r} ({caso['motivo']})")
    assert not maus, "vetor(es) de gramatica reprovados em Python:\n" + "\n".join(maus)


@sem_node
def test_os_vetores_da_gramatica_valem_nos_dois_runtimes(tmp_path):
    """E A MESMA GRAMATICA NO `node`. Gramatica que nasce de um lado so diverge do outro em silencio.

    Motivo esperado, se falhar: os dois parsers deixaram de concordar. Foi assim que `percentual`
    ficou com `milhar` em Python e sem em JavaScript durante dois passos -- e a comparacao de API por
    NOME achou os dois iguais o tempo todo.
    """
    script = tmp_path / "vetores.mjs"
    script.write_text(
        f'import * as m from "file:///{MODULO_JS}";\n'
        'import { readFileSync } from "node:fs";\n'
        'const v = JSON.parse(readFileSync(process.argv[2], "utf-8"));\n'
        "const maus = [];\n"
        "for (const caso of v.validos) {\n"
        "  let saida;\n"
        '  try { saida = m.renderizar(caso.texto, caso.idioma || "pt-BR", caso.args); }\n'
        '  catch (e) { maus.push(caso.nome + ": estourou " + String(e)); continue; }\n'
        '  if (saida !== caso.esperado) maus.push(caso.nome + ": esperado " + JSON.stringify(caso.esperado) + ", saiu " + JSON.stringify(saida));\n'
        "}\n"
        "for (const caso of v.canarios) {\n"
        '  try { m.analisar(caso.texto); maus.push(caso.nome + ": o parser ACEITOU " + JSON.stringify(caso.texto)); }\n'
        '  catch (e) { if (!(e instanceof m.ErroDeGramatica)) maus.push(caso.nome + ": estourou " + String(e)); }\n'
        "}\n"
        "console.log(JSON.stringify(maus));\n",
        encoding="utf-8")
    saida = subprocess.run(["node", str(script), str(VETORES)], capture_output=True, text=True,
                           check=True, encoding="utf-8").stdout
    maus = json.loads(saida)
    assert not maus, "vetor(es) de gramatica reprovados no node:\n" + "\n".join(f"  {m}" for m in maus)


def test_o_parser_rejeita_formatacao_embutida_nas_duas_direcoes():
    """(i) do aceite: NENHUMA formatacao dentro do catalogo. Nem `number`, nem `date`, nem `[:19]`.

    Motivo esperado, se falhar: alguem abriu a porta para o catalogo formatar numero. Isso reabriria,
    dentro do catalogo, a segunda fonte de convencao que o passo 5 existiu para matar -- e la dentro
    nenhuma varredura de `tests/test_formato_unico.py` olha.
    """
    for palavra in mensagens.ARGUMENTOS_DE_FORMATO:
        with pytest.raises(mensagens.ErroDeGramatica, match=palavra):
            mensagens.analisar("{x, %s}" % palavra)
    # E nenhuma mensagem do catalogo escreve numero ou data por conta propria.
    for chave, texto in sorted(CATALOGO.mensagens.items()):
        # A forma de f-string e `{nome:spec}`: o nome colado nos dois pontos. O `{cod_x, select,
        # ramo{: dois pontos no texto}}` NAO e formato, e a primeira versao desta regra o acusava.
        assert not re.search(r"\{[A-Za-z_][A-Za-z0-9_]*:[^{}]*\}", texto), (
            f"{chave}: parece ter formato de f-string")
        assert "[:19]" not in texto and "replace(" not in texto, f"{chave}: parece formatar data"


def test_a_especificacao_de_numero_honra_casas_milhar_e_minimo():
    """A ESPECIFICACAO DE NUMERO, por VALOR, nas duas direcoes de cada parametro.

    POR QUE ESTA PROVA EXISTE AQUI, e ela e nomeada de dois outros arquivos. O inventario de
    `tests/formato_sitios.py` registra a forma de cada chamada ao modulo de formato lendo o FONTE, e a
    coluna `milhar` dele so sabe ler literal: em `mensagens._render_numero` o argumento vem da
    especificacao gravada, entao a coluna diz `nao` sem o sitio ter decidido nada. Limite da
    CONFIGURACAO do instrumento, declarado em `tests/test_equivalencia_por_sitio.py`
    (`AGRUPAMENTO_DINAMICO`) e em `tests/test_golden_documentos.py` (`FORMAS_SEM_CASAS_LITERAIS`), e o
    que a coluna nao consegue descrever fica preso aqui, por valor.

    Motivo esperado, se falhar: `_render_numero` parou de repassar um dos tres parametros. Seria
    silencioso -- o numero continuaria saindo, com outra cara.
    """
    # `casas`: as duas direcoes.
    assert mensagens.render(mensagens.numero(1234.5, 1)) == "1.234,5"
    assert mensagens.render(mensagens.numero(1234.5, 3)) == "1.234,500"
    # `milhar`: as duas direcoes, no regime em que ele muda o texto.
    assert mensagens.render(mensagens.numero(1234.5, 1, milhar=False)) == "1234,5"
    assert mensagens.render(mensagens.numero(1234.5, 1, milhar=True)) == "1.234,5"
    # `minimo`: as duas direcoes (a casa decimal cai ou nao).
    assert mensagens.render(mensagens.numero(2.0, 2, minimo=0)) == "2"
    assert mensagens.render(mensagens.numero(2.0, 2, minimo=1)) == "2,0"
    assert mensagens.render(mensagens.numero(2.0, 2)) == "2,00"
    # E o percentual, a outra forma, com os mesmos tres parametros.
    assert mensagens.render(mensagens.percentual(1234.5, 1)) == "1.234,5%"
    assert mensagens.render(mensagens.percentual(1234.5, 1, milhar=False)) == "1234,5%"
    assert mensagens.render(mensagens.percentual(42.0, 2)) == "42,00%"
    # A ESPECIFICACAO NAO CARREGA CONVENCAO: o mesmo dicionario, outro idioma, outro texto.
    spec = mensagens.numero(1234.5, 1)
    assert mensagens.render(spec, "pt-BR") == "1.234,5"
    assert mensagens.render(spec, "en-US") == "1,234.5"
    assert set(spec) == {"numero", "casas"}, (
        f"a especificacao guardou mais do que valor e casas: {spec!r}. Campo a mais e convencao "
        "entrando por uma porta que ninguem declarou."
    )


def test_a_especificacao_de_numero_recusa_o_que_nao_e_numero():
    """A PROPRIEDADE DO INSTRUMENTO: especificacao que aceita tudo nao e especificacao.

    `bool` estoura porque `True` e `1` para toda aritmetica do Python, e um indicador que virasse
    `True` por acidente imprimiria `1` com cara de numero certo. Texto estoura porque `float("12")`
    funciona: aceitar string transformaria "numero entra como numero" numa frase, e seria a volta
    exata do defeito que esta PR conserta.
    """
    for ruim in (True, False, "12", "1,5", b"12", None, [1]):
        with pytest.raises((ValueError, TypeError)):
            mensagens.numero(ruim, 2)
        with pytest.raises((ValueError, TypeError)):
            mensagens.percentual(ruim, 1)
    # E `numpy` nao estoura: metade dos valores chega de `scipy`/`statistics`, e `numpy.int64` nao e
    # subclasse de `int` -- sem a conversao, a gravacao no cofre quebraria so na analise que tivesse
    # aquele ramo.
    import numpy as np

    assert mensagens.numero(np.float64(1234.5), 1)["numero"] == 1234.5
    assert isinstance(mensagens.numero(np.float64(1234.5), 1)["numero"], float)
    assert mensagens.numero(np.int64(1400), 0)["numero"] == 1400
    assert isinstance(mensagens.numero(np.int64(1400), 0)["numero"], int)
    # O que vai para o cofre tem de passar por `json`: este e o teste que a gravacao faria.
    json.dumps(mensagens.numero(np.float64(1234.5), 1))
    json.dumps(mensagens.numero(np.int64(1400), 0))


def test_a_especificacao_de_numero_nunca_chega_a_t_sem_ser_resolvida():
    """`t` recebe TEXTO; especificacao que chegue ate la estoura em vez de virar `str(dict)`.

    Sem este estouro, um `{'numero': 1234.5, 'casas': 1}` que escapasse da resolucao sairia impresso
    no documento do cliente como o proprio dicionario -- com chave, valor e chaves. Cena sintetica.
    """
    with pytest.raises(ValueError, match="especificação"):
        mensagens.t("resumo.base.colunas", mensagens.IDIOMA_PADRAO,
                    num_quantidade=mensagens.numero(12, 0))
    # E pelo caminho certo ela se resolve.
    assert mensagens.render(mensagens.especificacao(
        "resumo.base.colunas", num_quantidade=mensagens.numero(12, 0))) == "Colunas: 12"


def test_numero_cru_num_argumento_de_texto_estoura():
    """Todo numero entra JA FORMATADO, como string. Numero cru seria convencao fora de `formato`.

    Motivo esperado, se falhar: alguem passou um `int` onde a mensagem espera texto. Sem este
    estouro, o `str()` do Python escreveria `1234.56` -- a convencao de en-US -- dentro de uma frase
    em portugues, e nenhuma varredura veria.
    """
    with pytest.raises(ValueError, match="número"):
        mensagens.t("resumo.base.colunas", mensagens.IDIOMA_PADRAO, num_quantidade=12)
    assert mensagens.t("resumo.base.colunas", mensagens.IDIOMA_PADRAO, num_quantidade="12") == "Colunas: 12"


def test_o_produto_nunca_renderiza_mensagem_avulsa():
    """`renderizar` e so para prova: mensagem que chega ao cliente vem por CHAVE.

    Motivo esperado, se falhar: alguem montou texto de mensagem no sitio em vez de no catalogo. Com
    `renderizar` no produto, a prova de chaves nos dois sentidos deixaria de ver aquela frase.
    """
    usos = []
    for caminho in sorted(PACOTE.glob("*.py")):
        if caminho.name == "mensagens.py":
            continue
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if isinstance(no, ast.Call):
                nome = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
                if nome == "renderizar":
                    usos.append(f"{caminho.name}:{no.lineno}")
    assert not usos, f"`renderizar` chamado no produto: {usos}"


def test_o_rotulo_de_mes_tem_as_duas_formas_e_quem_precisa_de_texto_recebe_texto():
    """REGRESSAO MEDIDA: `_month` virou ESPECIFICACAO, e nem todo chamador queria especificacao.

    O QUE ACONTECEU, e e por isso que este caso existe. `negocio._month` devolvia uma string
    (`jan/2024`) e passou a devolver uma especificacao de mensagem, para o nome do mes vir do catalogo.
    Tres chamadas em `negocio.role_warnings` -- que NAO esta no recorte deste passo -- interpolavam o
    resultado dentro de `", ".join(...)` e de uma f-string. Com um dicionario no lugar da string, elas
    passaram a estourar `TypeError`.

    E O ESTOURO FICOU CALADO. `build_business` chama `role_warnings` dentro de um `try/except
    Exception` que devolve lista vazia, entao a analise continuou sendo gerada, sem erro nenhum, e
    SIMPLESMENTE SEM OS AVISOS DE PAPEL -- inclusive o aviso CRITICO de "o periodo escolhido tem meses
    sem nenhum dado". Quem pegou foram dois casos de `tests/test_jornada.py`, que afirmam o CONTEUDO
    dos avisos; nenhuma das provas de completude deste passo olhava para la, e nem deveria.

    Entao a licao fica presa aqui: toda funcao que o catalogo passou a alimentar tem DUAS formas -- a
    especificacao, para quem compoe mensagem, e o texto, para quem interpola --, e quem precisa de
    texto chama a forma de texto. O caso exercita as duas.
    """
    especificacao = negocio._month("2024-03")
    assert isinstance(especificacao, dict) and "chave" in especificacao, (
        "`_month` deixou de devolver especificacao; quem compoe mensagem precisa dela"
    )
    assert negocio._month_texto("2024-03") == "mar/2024", (
        "`_month_texto` deixou de devolver o texto em portugues"
    )
    assert mensagens.render(especificacao, mensagens.IDIOMA_PADRAO) == negocio._month_texto("2024-03")
    # E `role_warnings` NAO pode estourar com um periodo que tem meses excluidos, sem dados e fracos: e
    # exatamente a cena que ficou calada. Sem conexao: a funcao so toca o banco no ramo de coluna
    # duplicada, e aqui o perfil nao tem nenhuma.
    periodo = {"meses_excluidos": ["2024-01", "2024-02"], "linhas_excluidas": 12, "manual": True,
               "meses_sem_dados": ["2024-05", "2024-06"], "meses_fracos": ["2024-07"],
               "primeiro_dado": "2024-03-01", "ultimo_dado": "2024-12-31"}
    perfil = {"detalhe_colunas": []}
    avisos = negocio.role_warnings(None, perfil, {}, {"periodo": periodo, "perdidos": []})
    textos = " ".join(aviso["texto"] for aviso in avisos)
    assert "fora do período escolhido" in textos, "o aviso do periodo escolhido sumiu"
    assert "meses sem nenhum dado" in textos, "o aviso CRITICO de meses sem dado sumiu"
    assert "jan/2024" in textos and "mar/2024" in textos, (
        "o rotulo de mes nao chegou ao aviso como TEXTO; ele voltou a sair como especificacao"
    )


def test_o_catalogo_entra_no_pacote_instalado():
    """O catalogo e DADO dentro do pacote, e ele tem de ir junto no wheel.

    Motivo esperado, se falhar: alguem poria o catalogo fora de `src/safe_analytics`, ou o
    `.gitignore` passaria a ignorar `.json`. Nos dois casos o produto INSTALADO estouraria no import
    -- `mensagens` carrega o catalogo no import, entao a falha nao seria "sem traducao", seria "nao
    abre". E isso so apareceria no pacote, nunca no checkout.

    A conferencia e a mesma de `malhas/malhas.json.gz`, que ja viaja assim: o arquivo esta DENTRO da
    pasta do pacote, que e o que `[tool.hatch.build.targets.wheel].packages` leva.
    """
    import subprocess
    import tomllib

    with (RAIZ / "pyproject.toml").open("rb") as arquivo:
        wheel = tomllib.load(arquivo)["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert wheel["packages"] == ["src/safe_analytics"]
    relativo = mensagens.PASTA_DOS_CATALOGOS.relative_to(RAIZ).as_posix()
    assert relativo.startswith("src/safe_analytics/"), (
        f"o catalogo esta em {relativo}, fora da pasta que o wheel leva"
    )
    # E os arquivos estao VERSIONADOS: arquivo ignorado nao entra no wheel, e a falha so apareceria
    # no pacote -- `mensagens` carrega o catalogo no IMPORT, entao seria "nao abre", nao "sem traducao".
    #
    # A CONFERENCIA E POR IDIOMA E DERIVADA, e nao um nome escrito aqui. Ate a PR C esta linha dizia
    # `== [f"{relativo}/pt-BR.json"]`, e o `en-US.json` a derrubou no primeiro commit em que entrou na
    # arvore: a guarda estava certa sobre o que media e cega sobre a existencia de um segundo idioma.
    # Agora os dois conjuntos sao comparados nos DOIS SENTIDOS -- idioma que o produto CARREGA e nao
    # esta versionado nao chegaria ao pacote, e arquivo versionado que o produto NAO carrega seria
    # catalogo orfao viajando dentro do wheel.
    versionados = subprocess.run(["git", "ls-files", "-z", relativo], cwd=RAIZ, check=True,
                                 capture_output=True).stdout.decode("utf-8").split("\0")
    nomes = sorted(nome for nome in versionados if nome)
    esperados = sorted(f"{relativo}/{idioma}.json" for idioma in mensagens.CATALOGOS)
    assert nomes == esperados, (
        f"o catalogo versionado e {nomes} e o produto carrega {esperados}. Idioma carregado e nao "
        f"versionado nao entra no wheel; arquivo versionado que ninguem carrega viaja a toa."
    )
    assert nomes, "nenhum catalogo versionado: a conferencia nao mede nada"


def test_os_idiomas_disponiveis_sao_derivados_dos_arquivos():
    """`IDIOMAS_DISPONIVEIS` sai do disco, e nao de uma lista: lista envelheceria calada.

    Motivo esperado, se falhar: entrou um catalogo novo, ou o `pendentes` do `pt-BR` deixou de estar
    vazio para a superficie do resumo. Os dois sao decisao, nao acidente.
    """
    arquivos = sorted(p.stem for p in mensagens.PASTA_DOS_CATALOGOS.glob("*.json"))
    assert arquivos == ["en-US", "pt-BR"], f"catalogos em disco: {arquivos}"
    # O VALOR NAO ESTA ESCRITO AQUI, e essa e a diferenca entre derivar e declarar: o que o caso
    # afirma e que `IDIOMAS_DISPONIVEIS` E O CONJUNTO DOS ARQUIVOS SEM PENDENCIA, calculado na hora.
    # Escrever a tupla faria o caso concordar com uma lista, e lista envelhece calada.
    sem_pendencia = tuple(sorted(
        idioma for idioma, catalogo in mensagens.CATALOGOS.items()
        if not catalogo.pendentes.get(mensagens.SUPERFICIE_DO_RESUMO, ["nao declarado"])))
    assert mensagens.IDIOMAS_DISPONIVEIS == sem_pendencia, (
        f"disponiveis {mensagens.IDIOMAS_DISPONIVEIS}, derivado dos arquivos {sem_pendencia}")
    assert tuple(arquivos) == mensagens.IDIOMAS_DISPONIVEIS, (
        "ha catalogo em disco que NAO esta disponivel; hoje os dois conjuntos coincidem, e se um dia "
        "divergirem e porque algum `pendentes.resumo` deixou de estar vazio -- decisao, nao acidente")
    assert CATALOGO.pendentes[mensagens.SUPERFICIE_DO_RESUMO] == []
    # Um catalogo com pendencia na superficie do resumo NAO entra. A cena e sintetica.
    with_pendencia = mensagens.Catalogo("xx-XX", {}, {"resumo": ["negocio.tendencia.titulo"]})
    assert not (not with_pendencia.pendentes.get(mensagens.SUPERFICIE_DO_RESUMO, ["nao declarado"]))


def test_o_catalogo_em_ingles_foi_aprovado_na_forma_em_que_esta():
    """(n) DO ACEITE: o dono aprovou, e o que esta preso e A FORMA EXATA que ele aprovou.

    O ATO E DO DONO, O REGISTRO E DO CONSTRUTOR. Ele leu as 438 linhas da pagina de revisao -- 397
    chaves, uma linha por ramo de `plural` e de `select` -- e aprovou com ZERO frase alterada. O que
    este caso exige sao as duas metades, porque uma sozinha nao vale:

      - `estado == "aprovado"`: enquanto a revisao corre o estado e `em_revisao` e ESTE CASO FICA
        VERMELHO, e e por isso que a PR nasceu em rascunho e nao tinha como mesclar antes da leitura;
      - o DIGESTO igual ao recalculado: "aprovado" sozinho seria uma palavra. O digesto diz QUE TEXTO
        foi aprovado, e e ele que responde a condicao que o dono pos por escrito -- "conforme o uso
        podemos voltar e alterar algo se necessario". Qualquer edicao posterior numa frase muda o
        digesto, este caso fica vermelho e a revisao REABRE SOZINHA. Ninguem precisa lembrar de
        reabri-la, e nao da para corrigir uma virgula depois do OK sem que apareca.

    POR QUE SO O INGLES TEM CARIMBO, declarado: `pt-BR` nasceu com o produto e nao e traducao -- nao
    ha o que um revisor aprovar nele. O caso cobra carimbo de todo catalogo que NAO seja o padrao, e
    assim um idioma novo entra cobrado sozinho, sem ninguem precisar lembrar de acrescenta-lo aqui.

    O QUE O CARIMBO NAO PEGA, dito porque a auditoria o mediu (A5) e a resposta e ESCOPO e nao
    conserto: quem EDITA o `en-US.json` no disco E REGRAVA o digesto deixa este caso verde. A cena foi
    exercida -- plantar portugues nas frases e recalcular o `sha256` passa aqui, e de quebra o
    portugues plantado entra na exclusao de homografo e absolve a si mesmo na varredura do ingles.

    E ISSO NAO E UM FURO DESTE CASO, e a fronteira dele. O carimbo existe para pegar EDICAO DEPOIS DO
    OK -- a virgula corrigida sem avisar, a frase melhorada em cima da hora --, e nao adversario com
    acesso de escrita ao repositorio: quem escreve no disco e regrava o digesto ja tem a arvore na mao
    e nao precisa derrotar um teste para mudar o que o cliente le.

    O QUE PEGA ESSA CENA HOJE, dito ao lado para ninguem procurar no lugar errado: o PINO DE TAMANHO
    das exclusoes da varredura do ingles (`HOMOGRAFOS_DO_INGLES` e `ROTULOS_HUMANIZADOS` em
    `tests/test_vazamento_de_portugues.py`), por CONTAGEM. Plantar portugues no catalogo do disco
    engorda o conjunto de homografos, o pino reprova nomeando o tamanho, e o vermelho sai de la.

    Motivo esperado, se falhar: uma frase do `en-US.json` foi editada depois do carimbo (e ai a
    revisao reabriu, que e o comportamento certo), ou o estado voltou para `em_revisao`.
    """
    import datetime

    traduzidos = sorted(set(mensagens.CATALOGOS) - {mensagens.IDIOMA_PADRAO})
    assert traduzidos == [INGLES], f"catalogos traduzidos: {traduzidos}"
    for idioma in traduzidos:
        catalogo = mensagens.CATALOGOS[idioma]
        revisao = catalogo.revisao
        assert revisao, f"{idioma}: catalogo traduzido sem bloco de revisao"
        assert revisao.get("estado") == mensagens.APROVADO, (
            f"{idioma}: estado da revisao e {revisao.get('estado')!r}. Enquanto nao for "
            f"{mensagens.APROVADO!r}, o idioma nao entrega documento a cliente nenhum.")
        recalculado = mensagens.digesto_das_mensagens(catalogo.mensagens)
        assert revisao.get("sha256_das_mensagens") == recalculado, (
            f"{idioma}: o digesto gravado e {revisao.get('sha256_das_mensagens')!r} e o recalculado "
            f"e {recalculado!r}. Alguma frase mudou DEPOIS do carimbo: a revisao reabriu, e o "
            f"caminho e o dono aprovar a forma nova -- nao e regravar o digesto.")
        datetime.date.fromisoformat(revisao["data"])
    # E O PADRAO NAO TEM CARIMBO, de proposito: ele nao e traducao.
    assert not mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].revisao


def test_a_origem_declarada_de_cada_catalogo_e_commit_alcancavel():
    """O `origem` de um catalogo ENTREGUE tem de apontar para commit que exista NESTE repositorio.

    ACHADO DA RODADA 1 DA AUDITORIA, e ele e do tipo que so aparece olhando de fora: o `en-US.json`
    declarava `origem: e5be813`, um commit que so existiu numa branch LOCAL antes do rebase sobre o
    vite 8 -- artefato de rebase, nunca publicado. O arquivo e ENTREGUE dentro do wheel, e apontava
    para uma referencia irresolvivel: quem clonasse o repositorio publico e tentasse resolver aquele
    sha nao acharia nada. E nada validava o campo.

    O QUE O CAMPO SIGNIFICA, escrito porque ele significa coisas diferentes nos dois catalogos:

      - no `pt-BR`, e o commit de onde o texto foi tirado VERBATIM -- o catalogo nasceu copiando o
        portugues que o produto ja imprimia, e `origem` diz de que arvore veio a copia;
      - no `en-US`, nao ha texto anterior para copiar: ele foi REDIGIDO nesta serie. Entao `origem` e
        a arvore SOBRE A QUAL ele foi escrito, que e a base da branch na `main`.

    Nos dois casos a exigencia e a mesma e e a que este caso faz: o sha existe e e ANCESTRAL do head.
    Commit que nao e ancestral nao esta na historia que o leitor tem, e e isso que torna a referencia
    irresolvivel -- foi exatamente o caso do `e5be813`.

    Motivo esperado, se falhar: um rebase trocou os shas e o campo ficou apontando para o antigo. E
    isso NAO e cosmetico: e um arquivo entregue apontando para o que nao existe.
    """
    import subprocess

    for idioma in sorted(mensagens.CATALOGOS):
        arquivo = mensagens.PASTA_DOS_CATALOGOS / f"{idioma}.json"
        declarada = json.loads(arquivo.read_text(encoding="utf-8")).get("origem")
        assert declarada, f"{idioma}: catalogo sem `origem` declarada"
        assert not declarada.startswith("PENDENTE"), (
            f"{idioma}: `origem` ficou com o marcador de pendencia ({declarada!r}) -- ele existia "
            "so enquanto o catalogo esperava o carimbo do dono."
        )
        existe = subprocess.run(["git", "cat-file", "-e", f"{declarada}^{{commit}}"],
                                cwd=RAIZ, capture_output=True)
        assert existe.returncode == 0, (
            f"{idioma}: `origem` declara {declarada!r} e esse commit NAO EXISTE neste repositorio. "
            "O catalogo e entregue dentro do wheel; referencia irresolvivel dentro dele e pior que "
            "campo ausente, porque parece conferivel."
        )
        ancestral = subprocess.run(["git", "merge-base", "--is-ancestor", declarada, "HEAD"],
                                   cwd=RAIZ, capture_output=True)
        assert ancestral.returncode == 0, (
            f"{idioma}: `origem` declara {declarada!r}, que existe mas NAO e ancestral do head. "
            "Commit fora da historia do leitor e irresolvivel para ele, ainda que resolva aqui -- "
            "foi assim que um sha de branch local nao publicada entrou no arquivo entregue."
        )


def test_o_digesto_da_revisao_muda_quando_uma_frase_muda(monkeypatch):
    """A NAO-VACUIDADE do caso acima: ele compara dois digestos e precisa provar que eles MEDEM.

    A cena e sintetica -- uma frase editada em memoria -- e o que ela afirma e que o digesto muda e
    que o caso de cima REPROVA. Sem ela, um digesto calculado sobre coisa nenhuma faria "aprovado na
    forma em que esta" passar para sempre.

    Motivo esperado, se falhar: a serializacao canonica parou de olhar o texto das mensagens.
    """
    catalogo = mensagens.CATALOGOS[INGLES]
    antes = mensagens.digesto_das_mensagens(catalogo.mensagens)
    alvo = "resumo.secao.resumo_executivo"
    editado = {**catalogo.mensagens, alvo: catalogo.mensagens[alvo] + " "}
    assert mensagens.digesto_das_mensagens(editado) != antes, (
        "editar uma frase nao mudou o digesto; com isso, o carimbo nao prende forma nenhuma")
    # E A ORDEM DE INSERCAO NAO ENTRA no digesto, porque a serializacao e canonica: o mesmo texto em
    # outra ordem tem de dar o MESMO digesto, senao o carimbo reabriria a revisao por ruido.
    ao_contrario = {chave: catalogo.mensagens[chave] for chave in reversed(list(catalogo.mensagens))}
    assert mensagens.digesto_das_mensagens(ao_contrario) == antes
    # E a cena REPRODUZ a reprovacao do caso de cima, em vez de so afirmar o digesto.
    monkeypatch.setitem(mensagens.CATALOGOS, INGLES, catalogo._replace(mensagens=editado))
    with pytest.raises(AssertionError, match="DEPOIS do carimbo"):
        test_o_catalogo_em_ingles_foi_aprovado_na_forma_em_que_esta()


def test_idioma_desconhecido_na_criacao_estoura_em_vez_de_cair_no_padrao():
    """Mesma regra de `formato.convencao`: quem pediu outra lingua nao recebe portugues calado."""
    assert mensagens.idioma_aceito(None) == "pt-BR"
    assert mensagens.idioma_aceito("") == "pt-BR"
    assert mensagens.idioma_aceito("pt-BR") == "pt-BR"
    # `en-US` SAIU DA LISTA DE RECUSADOS nesta PR, e a troca de lado e o aceite (a) do plano: ele
    # entrou porque o catalogo dele ficou completo, e nao porque alguem o escreveu em algum lugar.
    assert mensagens.idioma_aceito(INGLES) == INGLES
    for ruim in ("de-DE", "xx", "pt-PT", 7, []):
        with pytest.raises(ValueError, match="indispon"):
            mensagens.idioma_aceito(ruim)
    # E A RECUSA CONTINUA MEDINDO: todo idioma disponivel e aceito, e nenhum recusado esta entre eles.
    for disponivel in mensagens.IDIOMAS_DISPONIVEIS:
        assert mensagens.idioma_aceito(disponivel) == disponivel
    assert "de-DE" not in mensagens.IDIOMAS_DISPONIVEIS


# ================================================================================================
# (j) AS ASSINATURAS DO MODULO DE FORMATO, nos dois runtimes, `carimbo_utc` incluido
# ================================================================================================

# A assinatura de cada funcao do modulo de formato, como ela tem de ser NOS DOIS LADOS: o nome, os
# parametros na ordem e o padrao de cada um. A comparacao do passo 5 era por NOME, e por nome os dois
# lados eram iguais enquanto `percentual` tinha `milhar` em Python e nao tinha em JavaScript -- dois
# passos inteiros com a promessa "a mesma API" valendo no formato em que ela era medida.
ASSINATURAS = {
    "numero": ("valor", "casas=2", "milhar=True", "minimo=None", "idioma=pt-BR"),
    "inteiro": ("valor", "idioma=pt-BR"),
    "percentual": ("valor", "casas=1", "milhar=True", "minimo=None", "idioma=pt-BR"),
    "data": ("momento", "idioma=pt-BR"),
    "data_hora": ("momento", "idioma=pt-BR"),
    "carimbo_utc": ("momento", "idioma=pt-BR"),
    "dialeto_csv": ("idioma=pt-BR",),
}

# Nome do modulo de formato que NAO precisa existir nos dois runtimes, declarado por NOME e com
# motivo. Nasce VAZIO de proposito: `carimbo_utc` nasceu nos dois lados justamente para nao precisar
# entrar aqui, e a lista existe para que uma excecao futura tenha de se nomear em voz alta.
EXCECOES_DE_ASSINATURA: dict[str, str] = {}


def _assinatura_em_python(nome: str) -> tuple[str, ...]:
    import inspect

    partes = []
    for parametro in inspect.signature(getattr(formato, nome)).parameters.values():
        if parametro.default is inspect.Parameter.empty:
            partes.append(parametro.name)
        elif isinstance(parametro.default, str):
            partes.append(f"{parametro.name}={parametro.default}")
        else:
            partes.append(f"{parametro.name}={parametro.default}")
    return tuple(partes)


def test_a_tabela_de_assinaturas_descreve_o_python():
    """A tabela e conferida contra o fonte em Python antes de ser comparada com o JavaScript.

    Tabela que ninguem confere do lado de ca seria a mesma prosa de antes, com mais linhas.
    """
    erradas = {nome: (_assinatura_em_python(nome), esperada)
               for nome, esperada in ASSINATURAS.items()
               if _assinatura_em_python(nome) != esperada}
    assert not erradas, (
        "assinatura(s) em Python diferentes da tabela (medido, declarado):\n"
        + "".join(f"  {n}: {m} != {d}\n" for n, (m, d) in sorted(erradas.items()))
    )


@sem_node
def test_as_assinaturas_sao_iguais_nos_dois_runtimes(tmp_path):
    """(j) DO ACEITE: parametro que existe de um lado so reprova NOMEANDO a funcao e o parametro.

    Motivo esperado, se falhar: alguem acrescentou um parametro a uma das duas implementacoes. Era
    exatamente o estado do `milhar` de `percentual` antes desta PR.

    A leitura do lado do JavaScript e do FONTE do modulo, pelo `node`: a funcao em si nao expoe nome
    de parametro com padrao de objeto desestruturado, e `Function.prototype.toString` devolve o texto
    do fonte -- que e o que interessa comparar.
    """
    script = tmp_path / "assinaturas.mjs"
    script.write_text(
        f'import * as f from "file:///{FORMATO_JS}";\n'
        "const saida = {};\n"
        "for (const [nome, valor] of Object.entries(f)) {\n"
        '  if (typeof valor === "function") saida[nome] = valor.toString().split(") =>")[0] + ")";\n'
        "}\n"
        "console.log(JSON.stringify(saida));\n",
        encoding="utf-8")
    fontes = json.loads(subprocess.run(["node", str(script)], capture_output=True, text=True,
                                       check=True, encoding="utf-8").stdout)
    faltando = sorted(nome for nome in ASSINATURAS if nome not in fontes
                      and nome not in EXCECOES_DE_ASSINATURA)
    assert not faltando, (
        f"funcao(oes) do modulo de formato que existem em Python e nao em JavaScript: {faltando}.\n"
        "Ou ela nasce nos dois runtimes, ou entra em EXCECOES_DE_ASSINATURA com motivo -- API que "
        "diverge em silencio foi o defeito do `milhar`, que ficou dois passos sem ninguem ver."
    )
    divergentes = []
    for nome, parametros in sorted(ASSINATURAS.items()):
        if nome in EXCECOES_DE_ASSINATURA:
            continue
        fonte = fontes[nome]
        for parametro in parametros:
            chave = parametro.split("=")[0]
            if chave == "idioma":
                esperado = "idioma = IDIOMA_PADRAO"
            elif "=" in parametro:
                valor = parametro.split("=", 1)[1]
                esperado = f"{chave} = {'true' if valor == 'True' else 'null' if valor == 'None' else valor}"
            else:
                esperado = chave
            if esperado not in fonte.replace("  ", " "):
                divergentes.append(f"  {nome}: falta {esperado!r} em {fonte!r}")
    assert not divergentes, (
        "parametro(s) que existem em Python e nao no JavaScript:\n" + "\n".join(divergentes)
    )
    for nome, motivo in sorted(EXCECOES_DE_ASSINATURA.items()):
        assert len(motivo) > 60, f"{nome}: excecao de assinatura sem motivo escrito"


@sem_node
def test_o_carimbo_utc_escreve_o_mesmo_texto_nos_dois_runtimes(tmp_path):
    """O setimo nome nasceu nos DOIS lados, e os dois escrevem o mesmo carimbo.

    Motivo esperado, se falhar: um dos dois mudou a convencao. O carimbo e o que o resumo imprime em
    "Ultima atualizacao da analise", e ele e a forma de 5754e46 byte a byte.
    """
    casos = ["2026-12-31T23:45:07", "2026-01-02T03:04:05.123456", "2025-07-15T12:00:00+00:00"]
    entrada = tmp_path / "casos.json"
    entrada.write_text(json.dumps(casos), encoding="utf-8")
    script = tmp_path / "carimbo.mjs"
    script.write_text(
        f'import * as f from "file:///{FORMATO_JS}";\n'
        'import { readFileSync } from "node:fs";\n'
        'const casos = JSON.parse(readFileSync(process.argv[2], "utf-8"));\n'
        "console.log(JSON.stringify(casos.map((c) => f.carimbo_utc(c))));\n",
        encoding="utf-8")
    js = json.loads(subprocess.run(["node", str(script), str(entrada)], capture_output=True,
                                   text=True, check=True, encoding="utf-8").stdout)
    py = [formato.carimbo_utc(caso) for caso in casos]
    assert js == py, f"node {js} != python {py}"
    assert py == ["2026-12-31 23:45:07", "2026-01-02 03:04:05", "2025-07-15 12:00:00"]


def test_o_carimbo_em_pt_br_e_a_forma_antiga_byte_a_byte():
    """(k) DO ACEITE: `carimbo_utc` em pt-BR e exatamente `valor[:19].replace("T", " ")`.

    Motivo esperado, se falhar: alguem "consertou" a convencao do carimbo. Passar o carimbo por
    `data_hora` imprimiria `31/12/2026 23:45 UTC` -- outra ordem e sem segundo -- e mudaria o
    portugues entregue.
    """
    for texto in ("2026-12-31T23:45:07", "2026-01-02T03:04:05", "2025-07-15T12:00:00",
                  "2026-12-31T23:45:07.123456", "2026-12-31T23:45:07+00:00"):
        assert formato.carimbo_utc(texto) == texto[:19].replace("T", " "), texto
    assert formato.CONVENCOES["pt-BR"].carimbo == "%Y-%m-%d %H:%M:%S"


def test_o_carimbo_nao_inventa_data_quando_o_campo_gravado_nao_e_iso():
    """Campo gravado fora do formato sai COMO CHEGOU, e nao cortado em 19 caracteres.

    A forma antiga cortava as cegas: um campo estranho virava um carimbo plausivel e errado no
    documento do cliente. Aqui ele sai inteiro, e quem le ve que nao e um carimbo.
    """
    for estranho in ("", "sem data nenhuma", "31/12/2026", "2026-13-45T99:99:99"):
        assert formato.carimbo_utc(estranho) == estranho


def test_o_percentual_em_javascript_passou_a_ter_milhar(tmp_path):
    """O N4 da auditoria, fechado: `milhar` existe nos dois lados e desligado NAO agrupa.

    Motivo esperado, se falhar: o parametro voltou a existir so em Python.
    """
    fonte = (RAIZ / "frontend" / "src" / "formato.js").read_text(encoding="utf-8")
    assert "export const percentual = (valor, casas = 1, { milhar = true" in fonte, (
        "`percentual` em JavaScript perdeu o parametro `milhar`"
    )


@sem_node
def test_o_percentual_sem_milhar_concorda_nos_dois_runtimes(tmp_path):
    """E ele CONCORDA com o Python nos dois modos, medido numa grade de valores.

    Sem isto, "o parametro existe" seria a prova -- e existir nao e concordar.
    """
    casos = [[1234.5, 1], [999.94, 1], [999.95, 1], [14878.1, 1], [0.0, 1], [1000000.0, 2]]
    entrada = tmp_path / "casos.json"
    entrada.write_text(json.dumps(casos), encoding="utf-8")
    script = tmp_path / "pct.mjs"
    script.write_text(
        f'import * as f from "file:///{FORMATO_JS}";\n'
        'import { readFileSync } from "node:fs";\n'
        'const casos = JSON.parse(readFileSync(process.argv[2], "utf-8"));\n'
        "console.log(JSON.stringify(casos.map(([v, c]) => [f.percentual(v, c), f.percentual(v, c, { milhar: false })])));\n",
        encoding="utf-8")
    js = json.loads(subprocess.run(["node", str(script), str(entrada)], capture_output=True,
                                   text=True, check=True, encoding="utf-8").stdout)
    py = [[formato.percentual(v, c), formato.percentual(v, c, milhar=False)] for v, c in casos]
    assert js == py, f"node {js} != python {py}"
    # E o modo desligado realmente MUDA o texto no regime em que o agrupamento aparece.
    assert formato.percentual(1234.5, 1) != formato.percentual(1234.5, 1, milhar=False)


# ================================================================================================
# A JUNCAO TAMBEM E CHAVE: nenhum sitio do recorte cola dado do cliente com pontuacao literal
#
# O proprio `mensagens.py` declara a regra em voz alta ("a juncao tambem e chave de catalogo...
# `", ".join(...)` reabriria exatamente o buraco que o passo 6 existe para fechar"), e a auditoria da
# PR #13 mediu que ela nao valia em `negocio._categories`: ele juntava as tres categorias lideres com
# `", "` escrito no sitio e entregava como `dado_lideres`. O custo nao e em portugues -- `lista.separador`
# E `", "` --, e no passo 7: a mesma superficie passa a ter duas regras, e um idioma com outro separador
# de lista traduziria `regiao_atraso` e nao traduziria `categorias`.
#
# A VARREDURA E DERIVADA e o universo vai DECLARADO EM NUMERO. Lista escrita a mao apresentada como
# enumeracao completa ja custou quatro rodadas nesta serie -- e aqui ela teria custado uma quinta: o
# despacho nomeava UM sitio, e a varredura achou DOIS do mesmo mecanismo (`report._credit_lines`, com
# ` · ` entre nome, cargo e contato, consertado junto, e `report._summary_items`, que e a superficie de
# analise POR NIVEL e esta declarada abaixo).
# ================================================================================================

# As chamadas que recebem argumento de mensagem. Juncao que chega numa delas vira TEXTO ENTREGUE.
CHAMADAS_DE_MENSAGEM = {"t", "_m", "especificacao", "renderizar", "juncao"}


class Juncao(NamedTuple):
    """Um sitio de `.join(...)` dentro do recorte, com o que a varredura mediu dele."""

    modulo: str
    nome: str
    linha: int
    separador: str
    normaliza: bool          # o argumento e um `.split()`: normalizacao de UM valor, nao juncao
    chega_a_mensagem: bool   # o resultado vira argumento de mensagem, direto ou por variavel local


def _juncoes_do_recorte(arvores: dict[str, ast.AST] | None = None) -> tuple[Juncao, ...]:
    """Todo `.join(...)` das funcoes do recorte, classificado por MEDIDA e nao por lista.

    `arvores` existe para o controle positivo: a mesma funcao classifica a cena sintetica, e nao uma
    regra parecida escrita ao lado dela. Bateria com regra propria prova o comportamento de uma guarda
    que nao existe em producao -- foi assim que a oitava violacao do passo 4 passou por 33 testes
    verdes.
    """
    achadas: list[Juncao] = []
    fontes = arvores if arvores is not None else {
        f"{modulo}:{nome}": no
        for modulo, nomes in rec.RECORTE.items()
        for nome, no in ((nome, rec.nos_de_topo(modulo).get(nome)) for nome in nomes)
        if no is not None
    }
    for endereco, raiz in fontes.items():
        modulo, _, nome = endereco.partition(":")
        # Quem recebe cada variavel local: `nomes_de_mensagem` tem os nomes que terminam como
        # argumento de mensagem na MESMA funcao. E por isso que `_categories` era pego: ele atribuia
        # a `names` e so depois passava `dado_lideres=names`.
        nomes_de_mensagem: set[str] = set()
        for no in ast.walk(raiz):
            if not isinstance(no, ast.Call):
                continue
            chamada = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            if chamada not in CHAMADAS_DE_MENSAGEM:
                continue
            for palavra in no.keywords:
                if isinstance(palavra.value, ast.Name):
                    nomes_de_mensagem.add(palavra.value.id)
        dentro_de_mensagem = {
            id(valor) for no in ast.walk(raiz) if isinstance(no, ast.Call)
            and (no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")) in CHAMADAS_DE_MENSAGEM
            for valor in [palavra.value for palavra in no.keywords] + list(no.args)
        }
        atribuidos_a: dict[int, str] = {}
        for no in ast.walk(raiz):
            if isinstance(no, ast.Assign) and len(no.targets) == 1 and isinstance(no.targets[0], ast.Name):
                atribuidos_a[id(no.value)] = no.targets[0].id
        for no in ast.walk(raiz):
            if not (isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute)
                    and no.func.attr == "join"):
                continue
            alvo = no.func.value
            separador = alvo.value if isinstance(alvo, ast.Constant) else f"<{type(alvo).__name__}>"
            argumento = no.args[0] if no.args else None
            normaliza = (isinstance(argumento, ast.Call) and isinstance(argumento.func, ast.Attribute)
                         and argumento.func.attr == "split")
            chega = id(no) in dentro_de_mensagem or atribuidos_a.get(id(no), "") in nomes_de_mensagem
            achadas.append(Juncao(modulo, nome, no.lineno, separador, normaliza, chega))
    return tuple(sorted(achadas, key=lambda j: (j.modulo, j.linha)))


# O UNIVERSO, MEDIDO E PINADO POR IGUALDADE. Piso deixaria a varredura ficar verde por ter parado de
# achar sitio: zero juncao no recorte "passa" tanto quanto nenhuma juncao errada.
# REMEDIDO NA PR A2, e o saldo e de DOIS movimentos e nao de um: `nivel.py` entrou no recorte com
# DOIS sitios de juncao (`_cross_sql` junta a lista de colunas da consulta com ", " e `level_reading`
# junta o filtro de tamanho com " AND ") e `report._summary_items` DEIXOU de ter o seu -- os apelidos
# das fontes cruzadas passaram a ser juntados por `mensagens.juncao` com chave de catalogo. Por isso
# `chegam_a_argumento_de_mensagem` CAI PARA ZERO: era so aquele, e era a condicao de saida que a
# declaracao dele escrevia.
JUNCOES_MEDIDAS = {
    # 4 -> 6 na PR D: `negocio.build_panels` entrou no recorte, e com ela os dois `.join` do SQL de
    # faixa de vendedores e de cobertura. Nenhum dos dois chega a argumento de mensagem -- eles
    # montam CONSULTA --, e por isso `chegam_a_argumento_de_mensagem` continua ZERO. O `", ".join`
    # que montava a legenda dos status perdidos SAIU: ele virou `mensagens.juncao` com
    # `lista.separador`, que era a condicao escrita na declaracao dele.
    "sitios_no_recorte": 6,
    "normalizacao_de_um_valor": 1,
    "chegam_a_argumento_de_mensagem": 0,
}
# MEDIDO, e o detalhe importa para ninguem ler o numero como cobertura: `identidade._com_aviso` conta
# como normalizacao e NAO como "chega a argumento de mensagem", porque o valor e atribuido dentro de um
# ternario (`limpo = "" if texto is None else " ".join(...)`) e a varredura so segue atribuicao direta.
# Ele chega a `dado_texto` de fato -- a cena sintetica equivalente, com atribuicao direta, e classificada
# com `chega_a_mensagem=True` pela MESMA funcao. Isso nao abre furo: o criterio de normalizacao (juncao
# sobre `.split()`) ja o poe fora da classe, e e por isso que a declaracao dele e pelo criterio e nao
# pelo nome. Seguir ternario tornaria a varredura um analisador de fluxo, que e o que ela nao quer ser.
#
# Antes desta rodada os sitios eram CINCO: `negocio._categories` (`", "` nas tres lideres) e
# `report._credit_lines` (` · ` entre nome, cargo e contato) sairam ao virar `mensagens.juncao`.

# O sitio que CHEGA a argumento de mensagem e continua com separador literal, declarado com motivo e
# condicao de saida. Chave: (modulo, funcao).
# VAZIO, E ISSO E A CONDICAO DE SAIDA CUMPRIDA. Ate `0def2ee` havia uma entrada aqui:
# `report._summary_items` juntava os apelidos das fontes cruzadas com `", "` escrito no sitio, e a
# declaracao dizia, com todas as letras, que ela sairia "no passo 7, junto com a decisao do dono sobre
# a analise por nivel; a condicao e `nivel.py` passar a construir especificacao". E esta PR: a juncao
# passou a ser `mensagens.juncao` com `lista.separador`, e por isso
# `JUNCOES_MEDIDAS["chegam_a_argumento_de_mensagem"]` caiu para zero.
#
# A TABELA FICA, vazia: ela e o endereco onde a PROXIMA juncao com pontuacao no sitio tera de se
# declarar, e a particao abaixo continua reprovando sitio novo que nao esteja aqui.
JUNCOES_DECLARADAS: dict[tuple[str, str], tuple[str, str]] = {}

# O sitio de NORMALIZACAO, declarado pelo mesmo criterio derivado (`.join` sobre `.split()`).
NORMALIZACOES_DECLARADAS = {
    ("identidade.py", "_com_aviso"): (
        "`\" \".join(str(texto).split())` nao junta lista nenhuma: ele colapsa o espaco em branco de UM "
        "valor so, que e o rotulo gravado que chega para receber o aviso. Nao ha pontuacao escolhida "
        "pelo produto, e nao ha item de lista -- entao nao e a classe deste achado."),
}


def test_nenhum_sitio_do_recorte_cola_dado_do_cliente_com_pontuacao_literal():
    """A REGRA QUE O PROPRIO MODULO DECLARA, conferida em todo sitio de juncao do recorte.

    Motivo esperado, se falhar: alguem voltou a escrever o separador no sitio em vez de usar
    `mensagens.juncao` com chave de catalogo. O portugues continuaria identico -- `lista.separador` e
    `", "` --, e o defeito so apareceria no idioma seguinte, numa frase que nao traduz enquanto a
    vizinha traduz.
    """
    juncoes = _juncoes_do_recorte()
    medido = {
        "sitios_no_recorte": len(juncoes),
        "normalizacao_de_um_valor": len([j for j in juncoes if j.normaliza]),
        "chegam_a_argumento_de_mensagem": len([j for j in juncoes if j.chega_a_mensagem]),
    }
    assert medido == JUNCOES_MEDIDAS, (
        f"o universo de juncao do recorte mudou: medido {medido}, declarado {JUNCOES_MEDIDAS}. "
        "Atualize no mesmo commit: numero que cai para zero e varredura cega, e varredura cega "
        "concorda com qualquer produto."
    )
    nao_declarados = sorted(
        f"  {j.modulo}:{j.linha} em {j.nome} junta com {j.separador!r} e entrega como argumento de mensagem"
        for j in juncoes
        if j.chega_a_mensagem and not j.normaliza and (j.modulo, j.nome) not in JUNCOES_DECLARADAS
    )
    assert not nao_declarados, (
        "sitio(s) do recorte colando valor com pontuacao escrita no sitio e entregando como texto:\n"
        + "\n".join(nao_declarados)
        + "\n\nUse `mensagens.juncao` com chave de catalogo, como `_delay`, `_correlation` e "
          "`_categories` fazem. Se a superficie nao for migrada neste passo, declare o sitio em "
          "JUNCOES_DECLARADAS com motivo e condicao de saida."
    )
    # E o que esta declarado tem de existir de verdade: declaracao de sitio que sumiu e carta branca
    # guardada para o proximo sitio que aparecer com o mesmo nome.
    enderecos = {(j.modulo, j.nome) for j in juncoes}
    orfas = sorted(chave for chave in {**JUNCOES_DECLARADAS, **NORMALIZACOES_DECLARADAS}
                   if chave not in enderecos)
    assert not orfas, f"declaracao(oes) de juncao para sitio que nao existe mais: {orfas}"
    for chave, declaracao in JUNCOES_DECLARADAS.items():
        motivo, saida = declaracao
        assert len(motivo) > 150, f"{chave}: motivo curto demais"
        assert len(saida) > 40, f"{chave}: sem condicao de saida escrita"
    for chave, motivo in NORMALIZACOES_DECLARADAS.items():
        assert len(motivo) > 150, f"{chave}: motivo curto demais"


def test_a_varredura_de_juncao_pega_a_cena_sintetica_e_poupa_a_legitima():
    """A PROPRIEDADE DO INSTRUMENTO: a classificacao e medida pela MESMA funcao da guarda.

    Sem esta bateria, a guarda acima poderia estar verde por a varredura nao achar nada -- e varredura
    que nao acha nada concorda com qualquer produto. As cenas sao sinteticas.
    """
    cenas = {
        # 1. O defeito, na forma EXATA que `_categories` tinha: junta e so depois entrega.
        "cola e entrega por variavel": (
            "def f(rows):\n"
            "    names = ', '.join(row[0] for row in rows[:3])\n"
            "    return _m('negocio.categorias.o_que', dado_lideres=names)\n", True, False),
        # 2. O mesmo defeito sem variavel no meio.
        "cola e entrega direto": (
            "def f(rows):\n"
            "    return _m('x', dado_lideres=', '.join(r[0] for r in rows))\n", True, False),
        # 3. SQL: o separador e sintaxe de consulta e nao vira texto entregue.
        "junta fragmento de SQL": (
            "def f(itens):\n"
            "    lista = ', '.join(_lit(i) for i in itens)\n"
            "    return con.execute(f'SELECT 1 WHERE c IN ({lista})')\n", False, False),
        # 4. Normalizacao de UM valor, que e a forma de `_com_aviso`.
        "normaliza o espaco de um valor": (
            "def f(texto):\n"
            "    limpo = ' '.join(str(texto).split())\n"
            "    return _m('enum.nao_reconhecido.com_texto', dado_texto=limpo)\n", True, True),
        # 5. O conserto: nada de `.join`, entao nem entra no universo.
        "junta por chave de catalogo": (
            "def f(rows):\n"
            "    lideres = mensagens.juncao([_m('negocio.categorias.lider', dado_categoria=r[0]) for r in rows])\n"
            "    return _m('negocio.categorias.o_que', msg_lideres=lideres)\n", None, None),
    }
    erros = []
    for nome, (fonte, chega, normaliza) in cenas.items():
        (juncao,) = _juncoes_do_recorte({f"cena.py:{nome}": ast.parse(fonte)}) or (None,)
        if chega is None:
            if juncao is not None:
                erros.append(f"{nome}: a cena sem `.join` entrou no universo")
            continue
        if juncao is None:
            erros.append(f"{nome}: a cena tem `.join` e a varredura nao a achou")
            continue
        if juncao.chega_a_mensagem != chega:
            erros.append(f"{nome}: chega_a_mensagem medido {juncao.chega_a_mensagem}, esperado {chega}")
        if juncao.normaliza != normaliza:
            erros.append(f"{nome}: normaliza medido {juncao.normaliza}, esperado {normaliza}")
    assert not erros, "a varredura de juncao classificou errado:\n" + "\n".join(f"  {e}" for e in erros)


def test_o_dado_par_da_correlacao_nao_e_a_mesma_classe_e_a_medida_diz_por_que():
    """`dado_par` cola dois nomes com ` × `, e a auditoria perguntou se e a mesma classe. NAO E.

    A MEDIDA, e nao o argumento: o literal ` × ` NAO EXISTE em `negocio.py`. Ele e escrito em
    `correlacao.py:65`, que monta o ROTULO DO PAR dentro do SQL do painel -- e `negocio._correlation`
    recebe esse rotulo como VALOR DE LINHA do resultado, do mesmo jeito que recebe o nome de uma
    categoria. O sitio de conclusao nao cola nada; ele le.

    Isso poe o caso na superficie de PAINEL, que o plano do passo 6 declara fora do recorte e que
    `tests/test_resumo_em_pseudo_idioma.py` ja prende como furo com contagem exata. Consertar aqui
    seria consertar no lugar errado: o rotulo tem de nascer de chave em `correlacao.py`, junto com o
    resto do texto de painel, no passo 8 ou 9.
    """
    fonte = (PACOTE / "negocio.py").read_text(encoding="utf-8")
    assert " × " not in fonte, (
        "`negocio.py` passou a escrever ` × ` no sitio. Se o rotulo do par passou a ser montado aqui, "
        "ele virou a mesma classe de `_categories` e tem de sair de chave de catalogo."
    )
    correlacao = (PACOTE / "correlacao.py").read_text(encoding="utf-8")
    assert " × " in correlacao, (
        "o rotulo do par deixou de ser montado em `correlacao.py`; a declaracao acima perdeu o alvo e "
        "precisa ser remedida."
    )
    assert "correlacao.py" not in rec.RECORTE, (
        "`correlacao.py` entrou no recorte: entao o rotulo do par passou a ser desta PR, e o motivo "
        "declarado acima nao vale mais."
    )


# ================================================================================================
# O FURO QUE A PORTA DE `agrupa_sempre` NAO ALCANCA: `num_*` vivo montado com `str()`
#
# A decisao do dono de 2026-12-15 poe o agrupamento de milhar na CONVENCAO DO IDIOMA, e o mecanismo e
# uma porta so -- `Convencao.agrupa_sempre`, honrada DENTRO de `formato.numero`. Quem nao passa por
# `formato` nao e alcancado por ela, e isso esta MEDIDO: onze argumentos `num_*` de `report.py` sao
# montados com `str(...)` e entregues direto a `t(...)`, na renderizacao.
#
# ELES NAO SAO O ESCOPO DESTA PR, e dizer isso e parte da medida. O que esta PR conserta e o numero
# GRAVADO -- aquele que carrega a convencao de quem gravou para dentro do cofre, onde nenhum idioma de
# saida o alcanca. Estes onze sao numero VIVO: eles saem na renderizacao, no idioma da analise, e o
# unico defeito deles e nao agrupar o milhar em ingles. E defeito de SAIDA EM INGLES, e a superficie
# que o mede e a da PR C (o anti-vazamento sobre os resumos em `en-US`), que nem existe ainda.
#
# ENTAO ELES FICAM DECLARADOS, com contagem exata, forma e condicao de saida -- e nao como prosa: a
# condicao de saida que `report.small_note` carregava desde o passo 6 dizia "passo 7, o lote que decide
# os `(s)` e o `grupo tem`/`grupos tem`", e esse lote JA FOI DECIDIDO (as duas formas ficam). Promessa
# que sobrevive a decisao que ela esperava e promessa que ninguem mais vai cobrar.
#
# DOS ONZE, TRES PODEM PASSAR DE MIL na pratica, e a diferenca importa para quem for consertar: a
# contagem de grupos pequenos (`small_note`), os apontamentos de qualidade e, marginalmente, o numero
# de colunas. Os outros oito nao chegam a mil num documento que alguem leia.
#
# ================================================================================================
# A CONDICAO DE SAIDA PRESCREVE O ESTADO POR SITIO, e nao um estado so para os onze
#
# ACHADO DA AUDITORIA DA PR DO ANO, rodada 1, e ele e sobre ESTE ARQUIVO e nao sobre o produto. Ate
# `248de9b` a condicao de saida daqui prescrevia `formato.numero(n, 0, milhar=False, idioma=idioma)`
# para os ONZE. Seguida a risca, ela RECRIA EXATAMENTE O DEFEITO QUE AQUELA PR CONSERTOU: `milhar=False`
# diz "este sitio nao agrupa" e DEIXA A CONVENCAO DO IDIOMA SOBREPOR, e `en-US` agrupa sempre -- entao
# os cinco que sao DESIGNACAO voltariam a sair agrupados em ingles, que e `Pagina 1,234` e
# `a versao 1,234 dos dados`.
#
# Receita de conserto nao e prosa: ela e o que a proxima pessoa executa. Prescricao errada numa
# condicao de saida e defeito com atraso, e o atraso aqui era de uma PR.
#
# A PARTICAO EM DOIS SENTIDOS E A MESMA DE `formato.NUNCA`: grandeza responde "quanto", e a convencao
# do idioma tem a ultima palavra sobre ela; designacao responde "qual", e idioma nenhum a agrupa.
#
# COMO OS ONZE FORAM SEPARADOS, porque classificacao por leitura rapida nao e medida. A derivacao
# devolve, para cada argumento, a CHAVE DE CATALOGO que ele alimenta, e e o TEXTO daquela chave que
# decide -- ele esta no `pt-BR.json`, versionado, e nao na cabeca de quem classificou:
#
#   `Pagina {num_numero}`                                   -> designacao (qual pagina)
#   `{num_numero}. {dado_titulo}`                           -> designacao (qual conclusao, ordinal)
#   `Hash da fonte: {cod_hash} - versao {num_versao} ...`   -> designacao (qual versao)
#   `Colunas: {num_quantidade}`                             -> grandeza (quantas colunas)
#   `Apontamentos de qualidade: {num_quantidade}`           -> grandeza
#   `... {num_regras} regra(s) ativa(s) ...`                -> grandeza
#   `... ({num_meses} meses completos).`                    -> grandeza
#   `{num_quantidade} grupo(s) tem menos de {num_minimo}
#    registros`                                             -> grandeza (os DOIS: contagem e piso)
#
# A CHAVE ENTRA NA UNIDADE, e a unidade deixa de ser so o arquivo. A tabela abaixo e por
# (arquivo, chave, argumento) e carrega QUANTAS chamadas cada tripla tem -- `resumo.conclusao.numerada`
# e `resumo.hash_da_fonte` aparecem DUAS vezes cada (o ramo PDF e o ramo DOCX escrevem a mesma chave),
# e e por isso que as nove triplas somam onze chamadas. Pinar so o total por arquivo nao discriminaria
# um sitio de designacao virando grandeza, que e exatamente a troca que este bloco agora vigia.
# ================================================================================================
ARGUMENTOS_VIVOS_COM_STR = {
    "report.py": 11,
}

DESIGNACAO = "designacao"   # responde "qual": idioma nenhum agrupa
GRANDEZA = "grandeza"       # responde "quanto": a convencao do idioma tem a ultima palavra

# A classificacao, declarada e conferida por IGUALDADE DE CONJUNTO contra a derivacao. Tripla nova
# reprova sem classificacao, e tripla que sumiu reprova tambem.
SENTIDO_DO_ARGUMENTO_VIVO = {
    ("report.py", "resumo.rodape.pagina", "num_numero"): (1, DESIGNACAO),
    ("report.py", "resumo.conclusao.numerada", "num_numero"): (2, DESIGNACAO),
    ("report.py", "resumo.hash_da_fonte", "num_versao"): (2, DESIGNACAO),
    ("report.py", "resumo.base.colunas", "num_quantidade"): (1, GRANDEZA),
    ("report.py", "resumo.base.apontamentos", "num_quantidade"): (1, GRANDEZA),
    ("report.py", "resumo.base.correcoes", "num_regras"): (1, GRANDEZA),
    ("report.py", "resumo.periodo.escopo", "num_meses"): (1, GRANDEZA),
    ("report.py", "resumo.grupos_pequenos.aviso", "num_quantidade"): (1, GRANDEZA),
    ("report.py", "resumo.grupos_pequenos.aviso", "num_minimo"): (1, GRANDEZA),
}

# E A CONDICAO DE SAIDA, agora com O ESTADO CERTO POR SENTIDO. Ela cita as constantes do produto em
# vez de repetir o literal: `formato.NUNCA` muda de texto um dia, e uma receita que escreva `"nunca"`
# a mao envelheceria sem nada reprovar.
SAIDA_DOS_ARGUMENTOS_VIVOS = (
    "PR C do passo 7, junto com o anti-vazamento do ingles: so la existe resumo em `en-US` para medir "
    "o efeito. O conserto de cada um e `formato.numero(n, 0, milhar=<estado>, idioma=idioma)`, e O "
    "ESTADO DEPENDE DO SENTIDO, declarado em SENTIDO_DO_ARGUMENTO_VIVO: os seis de GRANDEZA levam "
    "`milhar=False`, que em portugues escreve exatamente o mesmo texto de hoje e em ingles agrupa pela "
    "convencao; os cinco de DESIGNACAO (numero de pagina, os dois ordinais de conclusao e as duas "
    "versoes dos dados) levam `milhar=formato.NUNCA`, porque `milhar=False` seria SOBREPOSTO pela "
    "convencao do idioma e entregaria `Pagina 1,234` em ingles -- isto e, recriaria o defeito do ano "
    "num sitio novo"
)


def _argumentos_vivos_com_str() -> dict[str, list[tuple[int, str, str]]]:
    """Todo `num_*=str(...)` passado a uma chamada de mensagem, por arquivo. Derivado por `ast`.

    A unidade e o ARGUMENTO e nao a linha: `report.small_note` monta dois (`num_quantidade` e
    `num_minimo`) na mesma chamada, e contar linha diria um.

    A CHAVE DE CATALOGO VAI JUNTO desde a auditoria da PR do ano: e o TEXTO dela que separa designacao
    de grandeza, e sem a chave a classificacao viraria leitura de quem olhou o fonte. Chamada cujo
    primeiro argumento nao e literal devolve `"<sem chave literal>"`, que nao casa com classificacao
    nenhuma e portanto reprova em vez de passar calada.
    """
    achados: dict[str, list[tuple[int, str, str]]] = {}
    for caminho in sorted(PACOTE.glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call):
                continue
            chamada = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            if chamada not in CHAMADAS_DE_MENSAGEM:
                continue
            chave = (no.args[0].value
                     if no.args and isinstance(no.args[0], ast.Constant)
                     and isinstance(no.args[0].value, str) else "<sem chave literal>")
            for palavra in no.keywords:
                if not (palavra.arg or "").startswith("num_"):
                    continue
                valor = palavra.value
                if isinstance(valor, ast.Call) and isinstance(valor.func, ast.Name) \
                        and valor.func.id == "str":
                    achados.setdefault(caminho.name, []).append((no.lineno, palavra.arg, chave))
    return achados


def _triplas_dos_argumentos_vivos() -> dict[tuple[str, str, str], int]:
    """As triplas (arquivo, chave, argumento) com quantas chamadas cada uma tem."""
    contagem: dict[tuple[str, str, str], int] = {}
    for arquivo, itens in _argumentos_vivos_com_str().items():
        for _linha, argumento, chave in itens:
            tripla = (arquivo, chave, argumento)
            contagem[tripla] = contagem.get(tripla, 0) + 1
    return contagem


def test_a_condicao_de_saida_prescreve_o_estado_certo_por_sitio():
    """ACHADO DA AUDITORIA: a receita de conserto tem de dizer QUAL estado, e nao um estado so.

    Ate `248de9b` a condicao de saida prescrevia `milhar=False` para os onze. Seguida a risca pela PR
    seguinte, ela RECRIA o defeito do ano: `False` e sobreposto pela convencao do idioma, e os cinco
    que sao DESIGNACAO sairiam agrupados em ingles.

    A classificacao e conferida por IGUALDADE DE CONJUNTO contra a derivacao, e a derivacao traz a
    CHAVE DE CATALOGO -- o texto dela, versionado em `pt-BR.json`, e o que decide o sentido.

    Motivo esperado, se falhar: um `num_*=str(...)` novo entrou e ninguem disse de que sentido ele e,
    ou um dos nove mudou de chave. Nos dois casos a decisao e "qual estado a receita prescreve para
    ele", e ela e tomada aqui e nao na PR que for executar a receita.
    """
    medido = _triplas_dos_argumentos_vivos()
    declarado = {tripla: quantas for tripla, (quantas, _sentido) in SENTIDO_DO_ARGUMENTO_VIVO.items()}
    assert medido == declarado, (
        f"as triplas (arquivo, chave, argumento) mudaram:\n  medido    {medido}\n  declarado "
        f"{declarado}\nClassifique a tripla nova em SENTIDO_DO_ARGUMENTO_VIVO: designacao leva "
        "`formato.NUNCA`, grandeza leva `False`."
    )
    assert sum(medido.values()) == ARGUMENTOS_VIVOS_COM_STR["report.py"], (
        "a soma das triplas deixou de fechar com a contagem por arquivo"
    )
    # OS DOIS SENTIDOS EXISTEM, e nenhum e vazio: particao com um lado vazio nao discrimina nada.
    por_sentido: dict[str, int] = {}
    for tripla, (quantas, sentido) in SENTIDO_DO_ARGUMENTO_VIVO.items():
        por_sentido[sentido] = por_sentido.get(sentido, 0) + quantas
    assert por_sentido == {DESIGNACAO: 5, GRANDEZA: 6}, (
        f"a particao por sentido mudou: {por_sentido}. Os cinco de designacao sao o numero de pagina, "
        "os dois ordinais de conclusao e as duas versoes dos dados."
    )
    # E A RECEITA CITA OS DOIS ESTADOS, com o de designacao NOMEADO pela constante do produto. Sem
    # isto, a condicao de saida volta a prescrever um estado so sem nada ficar vermelho.
    assert "formato.NUNCA" in SAIDA_DOS_ARGUMENTOS_VIVOS, (
        "a condicao de saida parou de prescrever o terceiro estado para designacao; seguida a risca "
        "ela recria o defeito do ano"
    )
    assert DESIGNACAO.upper() in SAIDA_DOS_ARGUMENTOS_VIVOS.upper()
    assert GRANDEZA.upper() in SAIDA_DOS_ARGUMENTOS_VIVOS.upper()
    # E O PORQUE, AFIRMADO POR VALOR e nao narrado: seguir a receita ANTIGA num sitio de designacao
    # entrega numero agrupado em ingles, e a receita nova nao.
    assert formato.numero(1234, 0, milhar=False, idioma="en-US") == "1,234"
    assert formato.numero(1234, 0, milhar=formato.NUNCA, idioma="en-US") == "1234"
    # E em portugues as duas receitas coincidem, que e por que o erro da receita antiga seria invisivel
    # ate o ingles chegar.
    assert formato.numero(1234, 0, milhar=False) == formato.numero(1234, 0, milhar=formato.NUNCA) == "1234"


def test_o_furo_do_argumento_vivo_com_str_tem_contagem_exata_e_condicao_de_saida():
    """Furo com nome e sem numero e a forma que "declarado" assume quando ninguem mede.

    Motivo esperado, se falhar: um `num_*` novo passou a ser montado com `str(...)`, ou um dos onze
    foi consertado. Consertado e bom -- a contagem desce e a linha desce junto. Novo e divida nova, e
    ela tem de ser dita: em ingles aquele numero nao vai agrupar.

    E A DIRECAO QUE IMPORTA MAIS: nenhum argumento `num_*` GRAVADO pode entrar nesta lista. O gravado
    e o que esta PR conserta, e ele tem regra propria em (P4) -- string com digito reprova la. Aqui so
    cabe numero VIVO, montado na renderizacao, e por isso a varredura e sobre chamadas de mensagem no
    pacote inteiro e nao sobre o recorte.
    """
    medido = {arquivo: len(itens) for arquivo, itens in _argumentos_vivos_com_str().items()}
    # A CHAVE DE CATALOGO DE CADA UM TEM DE SER LITERAL: chamada montada com chave em variavel sairia
    # da classificacao por sentido sem nada ficar vermelho, e e a classificacao que a receita usa.
    sem_chave = [(arquivo, linha, arg) for arquivo, itens in _argumentos_vivos_com_str().items()
                 for linha, arg, chave in itens if chave == "<sem chave literal>"]
    assert not sem_chave, (
        f"argumento(s) vivo(s) em chamada sem chave literal: {sem_chave}. Sem a chave nao ha texto "
        "para classificar o sentido, e a condicao de saida nao sabe que estado prescrever."
    )
    assert medido == ARGUMENTOS_VIVOS_COM_STR, (
        f"os argumentos vivos montados com `str()` mudaram: medido {medido}, declarado "
        f"{ARGUMENTOS_VIVOS_COM_STR}.\n{SAIDA_DOS_ARGUMENTOS_VIVOS}"
    )
    assert len(SAIDA_DOS_ARGUMENTOS_VIVOS) > 60
    # E NENHUM DELES ESTA EM `negocio.py`: o modulo que GRAVA `args` no cofre nao pode ter nenhum, e e
    # (P4) quem cobra isso por caso. Aqui a afirmacao e sobre o universo, para a declaracao nao virar
    # abrigo do defeito que a PR conserta.
    assert "negocio.py" not in medido, (
        "um `num_*` de `negocio.py` voltou a ser montado com `str()`. `negocio.py` grava `args` no "
        "cofre: string com digito ali e portugues gravado, e isso e o defeito que esta PR conserta."
    )
    # E O MECANISMO NAO OS ALCANCA, afirmado por valor em vez de narrado: `str(1400)` nao agrupa em
    # idioma nenhum, e `formato.numero(1400, 0, milhar=False, idioma="en-US")` agrupa.
    assert str(1400) == "1400"
    assert formato.numero(1400, 0, milhar=False, idioma="en-US") == "1,400"
    assert formato.numero(1400, 0, milhar=False) == "1400", "o conserto nao muda o portugues"


# ================================================================================================
# A LACUNA DA GUARDA DE BOOLEANO: declarada com numero e com condicao de saida que ACENDE
#
# ACHADO DA RODADA 1 DA AUDITORIA DA PR #18: `numpy.bool_` atravessa a guarda de booleano de
# `mensagens._numero_puro` e vira `1.0`. Ele nao e subclasse do `bool` do Python, e a guarda testa
# `isinstance(valor, (bool, str, bytes))` -- entao ela conhece o booleano do Python e mais nada. E
# justamente a variante `numpy` do tipo que o proprio docstring da funcao diz estar protegendo.
#
# DE QUE ELA E PROPRIEDADE: da CONFIGURACAO da guarda, e nao do objeto. O objeto nao entrega booleano
# ali -- medido nos dois angulos abaixo --, e e por isso que ela e lacuna declarada e nao conserto
# desta PR: booleano virando especificacao numerica num documento entregue e dano direto, mas nao ha
# hoje porta por onde ele entre.
#
# E A DECLARACAO ACENDE, em vez de esperar que alguem a leia: a condicao de saida e DERIVADA do fonte.
# No dia em que um sitio construtor passar expressao booleana, este caso reprova nomeando o sitio e a
# decisao que ele obriga.
# CADA NUMERO AQUI DIZ DE QUE CONJUNTO ELE E, E CADA UM TEM INSTRUMENTO QUE O RE-MEDE. A rodada 2 da
# auditoria achou que dois tercos desta tabela eram numero escrito a mao apresentado como medido:
# `chamadas_na_geracao_do_golden` (157) e `tipos_que_chegaram` (3) nao eram afirmados em lugar nenhum.
# Os dois SAIRAM daqui, porque re-deriva-los exige gerar os 26 entregaveis do golden DENTRO do teste --
# caro demais para um pino -- e numero sem instrumento envelhece calado. Eles reaparecem como observacao
# DATADA no fim deste bloco, dizendo em que arvore foram medidos: numero que diz de que arvore saiu nao
# envelhece; numero em texto vivo envelhece.
#
# E O NUMERO QUE FICOU MUDOU DE VALOR porque ele nomeava o conjunto errado -- achado da mesma rodada,
# medido aqui. A varredura contava toda chamada a `_num`/`_pct` por nome nu e chamava o resultado de
# "sitios construtores". Medido: `perguntas._num`, `insights._num` e os dois modulos que importam o de
# `perguntas` devolvem TEXTO, e nunca tocam a guarda de booleano. Os dois conjuntos ficam declarados
# lado a lado, cada um com a sua unidade, porque os dois sao verdade sobre coisas diferentes.
ALCANCE_DA_GUARDA_DE_BOOLEANO = {
    # UNIDADE: chamada a `_num`/`_pct` por nome nu, mais `mensagens.numero`/`percentual` pelo receptor.
    # Inclui as auxiliares que devolvem TEXTO. E o universo que a varredura varre.
    # 269 -> 273 na PR A2: `nivel._comma` passou a construir especificacao e os quatro sitios de
    # `nivel.py` que o chamam (o rho da conclusao, os dois limites do intervalo de 95% e o
    # coeficiente da robustez) entraram no universo.
    # 273 -> 277 na PR D: quatro chamadas novas a `mensagens.numero`, todas CONSTRUTORAS -- o ano da
    # janela de comparacao (`indicadores._mes`), a escala da nota, o horizonte da projecao e o minimo
    # de registros do ranking de nivel. O conjunto ESTREITO sobe os mesmos quatro, e nenhum deles passa
    # expressao booleana: a condicao de saida da guarda continua apagada.
    # 277 -> 301 na E3a: vinte e quatro chamadas novas a `mensagens.numero`/`percentual`, todas em
    # `evidence.py` e `audit.py`, onde o texto gravado do dossie passou a carregar especificacao
    # numerica em vez de string ja formatada. Nenhuma delas passa expressao booleana: a condicao de
    # saida da guarda continua apagada.
    "chamadas_a_auxiliar_de_numero": 301,
    # UNIDADE: so as que CONSTROEM especificacao, resolvidas pelo corpo da auxiliar de cada modulo.
    # E o universo que a guarda de booleano de fato alcanca -- `negocio`, `report` e `sigilo`.
    # 63 -> 67: as mesmas quatro, agora tambem no conjunto ESTREITO -- `_comma` constroi
    # especificacao, entao a guarda de booleano de `_numero_puro` passa a alcanca-las. Nenhuma delas
    # passa expressao booleana (o caso abaixo reprova nomeando o sitio se alguma passar).
    # 71 -> 95 na E3a: as mesmas vinte e quatro chamadas novas, e todas CONSTRUTORAS -- elas montam a
    # especificacao numerica que vai dentro do `args` gravado no dossie, que e exatamente o universo
    # que a guarda de booleano alcanca. Nenhuma passa expressao booleana.
    "sitios_construtores": 95,
}

# OBSERVACAO DATADA, e nao medida viva: o que chegou as construtoras durante a geracao dos 26
# entregaveis do golden, medido na arvore de `a0e6eb8` -- 157 chamadas, tres tipos (`int` 133, `float`
# 19 e `numpy.float64` 5), nenhum booleano e nenhum `numpy.int64`. Nao ha pino sobre estes numeros, de
# proposito: re-deriva-los exige gerar o golden inteiro dentro do teste. Quem precisar deles de novo
# remede e troca o sha; quem ler sabe de que arvore eles sao.
OBSERVADO_EM = "a0e6eb8"

FORMAS_BOOLEANAS = (ast.Compare, ast.BoolOp)


def _auxiliares_que_constroem(arvore: ast.Module) -> set[str]:
    """Quais `_num`/`_pct` que ESTE modulo define constroem especificacao, e nao texto.

    A resolucao e pelo CORPO da definicao: a auxiliar constroi especificacao quando ela chama
    `mensagens.numero`/`percentual`. `negocio._num` chama; `perguntas._num` e `insights._num` chamam
    `formato.numero` e devolvem TEXTO. O nome e o mesmo nos tres.
    """
    achados: set[str] = set()
    for no in arvore.body:
        if not isinstance(no, ast.FunctionDef) or no.name not in ("_num", "_pct"):
            continue
        for filho in ast.walk(no):
            if (isinstance(filho, ast.Call) and isinstance(filho.func, ast.Attribute)
                    and isinstance(filho.func.value, ast.Name) and filho.func.value.id == "mensagens"
                    and filho.func.attr in ("numero", "percentual")):
                achados.add(no.name)
    return achados


def _origem_das_auxiliares(arvore: ast.Module) -> dict[str, str]:
    """De que modulo cada `_num`/`_pct` IMPORTADO vem. `amostra` e `ciencia` importam o de `perguntas`."""
    origem: dict[str, str] = {}
    for no in ast.walk(arvore):
        if isinstance(no, ast.ImportFrom) and no.module:
            for alias in no.names:
                if alias.name in ("_num", "_pct"):
                    origem[alias.asname or alias.name] = no.module.lstrip(".") + ".py"
    return origem


def _chamadas_a_auxiliar_de_numero() -> list[tuple[str, int, str, bool, bool]]:
    """Toda chamada a uma auxiliar de numero do pacote, com a forma do primeiro argumento.

    DOIS CONJUNTOS SAEM DAQUI, e a diferenca entre eles e o achado da rodada 2 da auditoria:

      - o LARGO: toda chamada a `_num`/`_pct` por nome nu, mais `mensagens.numero`/`percentual` pelo
        receptor. E o que esta varredura enxergava, e ela chamava isso de "sitios construtores";
      - o ESTREITO: so as que CONSTROEM especificacao, resolvidas pelo corpo da auxiliar que cada
        modulo define ou importa.

    Medido: o largo tem muito mais do que o estreito, porque `perguntas._num`, `insights._num` e os
    dois modulos que importam o de `perguntas` devolvem TEXTO -- eles nunca tocam a guarda de booleano
    de `mensagens._numero_puro`. Chamar o largo de "construtores" era nomear um conjunto pelo nome de
    outro: contagem certa sobre o conjunto errado, de novo, e desta vez dentro do proprio numero que a
    rodada anterior declarou como vivo.

    O quinto campo diz se a chamada constroi especificacao; o quarto, se o primeiro argumento e
    sintaticamente booleano (comparacao, operacao logica, ou o literal `True`/`False`).
    """
    arvores = {caminho.name: ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
               for caminho in sorted(PACOTE.glob("*.py"))}
    constroem = {nome: _auxiliares_que_constroem(arvore) for nome, arvore in arvores.items()}
    achados: list[tuple[str, int, str, bool, bool]] = []
    for nome, arvore in arvores.items():
        origem = _origem_das_auxiliares(arvore)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call) or not no.args:
                continue
            if isinstance(no.func, ast.Attribute):
                if not (isinstance(no.func.value, ast.Name) and no.func.value.id == "mensagens"
                        and no.func.attr in ("numero", "percentual")):
                    continue
                constroi = True
            elif isinstance(no.func, ast.Name) and no.func.id in ("_num", "_pct"):
                dono = origem.get(no.func.id, nome)
                constroi = no.func.id in constroem.get(dono, set())
            else:
                continue
            primeiro = no.args[0]
            booleano = isinstance(primeiro, FORMAS_BOOLEANAS) or (
                isinstance(primeiro, ast.Constant) and isinstance(primeiro.value, bool))
            achados.append((nome, no.lineno, type(primeiro).__name__, booleano, constroi))
    return achados


def _sitios_construtores() -> list[tuple[str, int, str, bool]]:
    """So as chamadas que CONSTROEM especificacao numerica. O universo da guarda de booleano."""
    return [(nome, linha, forma, booleano)
            for nome, linha, forma, booleano, constroi in _chamadas_a_auxiliar_de_numero() if constroi]


def test_a_guarda_de_booleano_so_conhece_o_bool_do_python():
    """A LACUNA, afirmada por valor, e a condicao de saida dela, derivada do fonte.

    Motivo esperado, se falhar na PRIMEIRA parte: alguem fechou a guarda (bom -- tire a lacuna daqui e
    ponha o caso na bateria de `_numero_puro`), ou `numpy` mudou a relacao de tipos.

    Motivo esperado, se falhar na SEGUNDA: um sitio construtor passou a receber expressao BOOLEANA, e
    ai a lacuna deixou de ser latente. A decisao que isso obriga esta escrita na mensagem: fechar a
    guarda por `dtype.kind == "b"` (que pega `numpy.bool_` sem importar `numpy` no produto) ANTES de
    aquele sitio ir para producao, porque booleano virando `1,0` num documento entregue tem a mesma
    cara de numero certo.
    """
    import numpy as np

    # 1. A LACUNA EXISTE, afirmada por valor nos dois sentidos.
    with pytest.raises(ValueError, match="nao e numero|não é número"):
        mensagens.numero(True, 0)
    assert mensagens.numero(np.bool_(True), 0) == {"numero": 1.0, "casas": 0}, (
        "a guarda passou a recusar `numpy.bool_`. Se foi conserto, esta lacuna SAI daqui e vira caso "
        "na bateria de `_numero_puro`."
    )
    assert not isinstance(np.bool_(True), bool), (
        "`numpy.bool_` virou subclasse de `bool`; a lacuna se fechou sozinha e a declaracao mente"
    )

    # 2. O ALCANCE, medido, e o pino que ACENDE.
    #
    # A ORDEM AQUI E MEDIDA, e nao gosto. Na primeira versao o pino EXATO do universo vinha antes, e a
    # bateria mostrou o preco: com uma cena de sitio booleano plantada, o teste reprovava dizendo que o
    # TAMANHO do universo tinha mudado -- certo, e pela mensagem errada, escondendo a decisao que o
    # sitio novo obriga. Agora a ordem e: piso de cegueira, DEPOIS a acusacao que nomeia a decisao, e
    # so entao o pino do tamanho.
    #
    # A versao anterior deste comentario citava os dois valores daquele reprovado ("270 != 269"), e a
    # varredura da rodada 2 os pegou: o pino mudou de conjunto desde entao, e os dois numeros deixaram
    # de descrever o que a frase dizia que descreviam. Comentario que narra numero de uma medida
    # passada envelhece junto com ela -- a licao aqui e a ORDEM, e ela nao precisa de numero nenhum.
    todas = _chamadas_a_auxiliar_de_numero()
    sitios = _sitios_construtores()
    assert len({arquivo for arquivo, _l, _f, _b in sitios}) >= 2, (
        "a derivacao de sitios construtores achou menos de dois arquivos; ela pode ter parado de achar"
    )
    booleanos = [(arquivo, linha, forma) for arquivo, linha, forma, eh in sitios if eh]
    assert not booleanos, (
        "sitio(s) construtor(es) de especificacao numerica recebendo expressao BOOLEANA:\n"
        + "".join(f"  {arquivo}:{linha} ({forma})\n" for arquivo, linha, forma in booleanos)
        + "A guarda de `_numero_puro` recusa o `bool` do Python e NAO recusa `numpy.bool_`, que vira "
          "`1.0` e imprime `1` no documento com cara de numero certo. ANTES de este sitio entrar, "
          "feche a guarda -- `getattr(getattr(valor, 'dtype', None), 'kind', '') == 'b'` pega a "
          "familia inteira sem importar `numpy` no produto."
    )
    # OS DOIS CONJUNTOS, cada um pinado com a SUA unidade. Pinar so o estreito deixaria a varredura
    # encolher em silencio; pinar so o largo era o defeito que esta rodada consertou.
    medido = {
        "chamadas_a_auxiliar_de_numero": len(todas),
        "sitios_construtores": len(sitios),
    }
    assert medido == ALCANCE_DA_GUARDA_DE_BOOLEANO, (
        f"o alcance da guarda mudou: medido {medido}, declarado {ALCANCE_DA_GUARDA_DE_BOOLEANO}.\n"
        "Se um `_num`/`_pct` passou a construir especificacao (ou deixou de construir), o conjunto "
        "ESTREITO muda e a guarda de booleano passa a alcancar outra coisa -- diga qual no corpo da PR."
    )
    # E A DIFERENCA ENTRE OS DOIS NAO E ZERO: se ela fosse, os dois numeros descreveriam o mesmo
    # conjunto e um deles seria peso morto -- e a distincao que esta rodada pagou para medir teria
    # sumido sem ninguem ver.
    assert medido["chamadas_a_auxiliar_de_numero"] > medido["sitios_construtores"], (
        "os dois conjuntos ficaram do mesmo tamanho: ou toda auxiliar de numero passou a construir "
        "especificacao, ou a resolucao pelo corpo da auxiliar parou de discriminar"
    )


# ================================================================================================
# O ANO NAO AGRUPA EM IDIOMA NENHUM -- A INVERSAO DA GUARDA DE CHEGADA
#
# ATE `d7c797c` ESTE BLOCO AFIRMAVA O DEFEITO. Ele se chamava
# `test_quando_o_catalogo_en_us_chegar_o_ano_nao_pode_agrupar`, afirmava por VALOR que
# `mensagens.render(numero(2024, 0, milhar=False), "en-US")` da `"2,024"`, e exigia que o catalogo
# `en-US` ainda NAO existisse -- uma guarda de chegada, verde so enquanto o ingles nao chegasse, para
# OBRIGAR a decisao em vez de virar nota que ninguem le. O proprio docstring dela escrevia a condicao
# de saida: "se alguem consertou, esta guarda SAI daqui: ela existe para obrigar a decisao, e a decisao
# foi tomada."
#
# A DECISAO FOI TOMADA (Mestre, 2026-12-17) E NAO ERA DE DESENHO: a regra ja estava escrita em TRES
# sitios do produto -- `indicadores._mes`, `negocio._month` e `report._janela_do_periodo` --, e dizia
# "`2.024` nao e ano em lingua nenhuma". O que faltava era o codigo cumpri-la. A guarda sai e no lugar
# dela entra a PROVA POSITIVA, com as mesmas tres pernas: a contradicao vira equivalencia, os sitios
# continuam derivados, e a terceira perna -- "ninguem ve isso hoje" -- vira a testemunha de documento
# de `tests/test_ano_nao_agrupa.py`, que ve.
#
# E O CONSERTO FOI NO ANO, E NAO NA CONVENCAO, como a mensagem daquela guarda mandava: `agrupa_sempre`
# continua `True` em `en-US`, e e dela que sai o `+14,774.7%` do aceite (h). Veja `formato.NUNCA`.
#
# A ORDEM FICA PROVADA PELO HISTORICO e a inversao aparece no diff -- sem `xfail`, pelo motivo de
# sempre: `scripts/trava_ci.py` reprova QUALQUER `<skipped>`, e o pytest grava `xfail` como
# `<skipped type="pytest.xfail">`.
IDIOMA_QUE_AGRUPA = "en-US"
# 3 -> 4 na PR D: `indicadores._mes` grava o ano da JANELA DA COMPARACAO pela mesma forma e pelo
# mesmo motivo. Ele nao foi SOMADO ao numero anterior: a derivacao por `ast` foi refeita.
#
# QUATRO CHAMADAS EM TRES FUNCOES, e a unidade esta dita porque as duas contagens sao verdadeiras:
# `report._janela_do_periodo` escreve o ano do inicio e o do fim em chamadas separadas. "Os tres sitios
# que escrevem ano" e "as quatro chamadas que escrevem ano" descrevem a mesma coisa por criterios
# diferentes, e esta constante e a de CHAMADAS.
SITIOS_DO_ANO = 4  # negocio._month, as duas pontas de report._janela_do_periodo e indicadores._mes


def _sitios_do_ano() -> list[tuple[str, int, str]]:
    """Todo argumento `num_ano` do pacote, com a expressao que o constroi. Derivado, nunca listado."""
    achados: list[tuple[str, int, str]] = []
    for caminho in sorted(PACOTE.glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call):
                continue
            for palavra in no.keywords:
                if palavra.arg == "num_ano":
                    achados.append((caminho.name, no.lineno, ast.unparse(palavra.value)))
    return achados


def test_o_ano_gravado_nao_agrupa_em_idioma_nenhum():
    """A PROVA POSITIVA, pela especificacao que os sitios do ano GRAVAM, nos dois idiomas.

    A afirmacao e por VALOR e nao narrada: a mesma especificacao gravada sai `2024` em portugues e
    `2024` em ingles, e a linha de baixo mostra que o ESTADO E QUEM FAZ A DIFERENCA -- a mesma
    especificacao com `milhar=False` ainda sai `2,024` em ingles, porque `agrupa_sempre` continua
    valendo para grandeza.

    Motivo esperado, se falhar: alguem fez `NUNCA` passar pela porta de `False` (e o ano voltou a
    agrupar em ingles), ou tirou `agrupa_sempre` (e ai o `+14,774.7%` do aceite (h) parou de sair, e o
    caso certo para reprovar e o de `tests/test_formato.py`, nao este).
    """
    do_ano = mensagens.numero(2024, 0, milhar=formato.NUNCA)
    assert do_ano == {"numero": 2024, "casas": 0, "milhar": formato.NUNCA}, (
        f"a especificacao gravada do ano mudou de forma: {do_ano}. Ela entra no JSON do cofre, e a "
        "forma e o que analise antiga carrega."
    )
    for idioma in sorted(formato.CONVENCOES):
        assert mensagens.render(do_ano, idioma) == "2024", idioma
    # E O ESTADO E QUEM FAZ A DIFERENCA: o sentido (1) continua sendo sobreposto em `en-US`.
    assert mensagens.render(mensagens.numero(2024, 0, milhar=False), IDIOMA_QUE_AGRUPA) == "2,024"
    assert formato.CONVENCOES[IDIOMA_QUE_AGRUPA].agrupa_sempre is True


def test_o_terceiro_estado_e_mesmo_gravado_e_nao_cai_no_padrao():
    """A ARMADILHA DA VERDADE DO VALOR, presa por caso proprio porque ela e silenciosa.

    `mensagens.numero` grava `milhar` SO quando ele nao e o padrao, para o JSON do cofre ficar o menor
    possivel. A forma de `d7c797c` perguntava pela VERDADE do valor (`{} if milhar else ...`), e
    `NUNCA` e um texto nao vazio, logo verdadeiro: com ela, a especificacao do ano sairia do cofre SEM
    `milhar` nenhum, cairia no padrao `True` na leitura, e o ano agruparia nos DOIS idiomas -- o mesmo
    defeito, pior, e com o conserto aplicado.

    Por isso `mensagens._milhar_gravado` pergunta `is True`, e este caso afirma as TRES saidas dela por
    valor. A direcao que importa e a do meio: a chave tem de ESTAR la.

    Motivo esperado, se falhar: alguem voltou a perguntar pela verdade do valor, ou mudou a regra de
    omissao sem olhar o terceiro estado.
    """
    assert mensagens.numero(1234.5, 1) == {"numero": 1234.5, "casas": 1}, (
        "o padrao parou de ser omitido; o JSON do cofre cresceu sem decisao"
    )
    assert mensagens.numero(1234.5, 1, milhar=False) == {"numero": 1234.5, "casas": 1, "milhar": False}
    assert mensagens.numero(2024, 0, milhar=formato.NUNCA) == \
        {"numero": 2024, "casas": 0, "milhar": formato.NUNCA}, (
        "o terceiro estado nao foi gravado. Se ele cair no padrao, o ano agrupa nos dois idiomas."
    )
    # E O MESMO PARA `percentual`, que tem a regra de omissao repetida -- e por isso a funcao tem nome.
    assert mensagens.percentual(2024, 0, milhar=formato.NUNCA) == \
        {"percentual": 2024, "casas": 0, "milhar": formato.NUNCA}
    # E A GRAVACAO RECUSA valor fora dos tres, na HORA DE GRAVAR e nao so na de ler: especificacao
    # invalida dentro do cofre so estouraria quando alguem abrisse a analise.
    for ruim in ("nuncaa", 1, None):
        with pytest.raises(ValueError, match="Agrupamento de milhar desconhecido"):
            mensagens.numero(2024, 0, milhar=ruim)


def test_todo_sitio_que_escreve_ano_passa_pelo_terceiro_estado():
    """OS SITIOS, derivados do fonte, e TODOS com `formato.NUNCA` -- nenhum com `False`.

    E a perna que impede o conserto de valer para um sitio so: a derivacao acha todo `num_ano` do
    pacote, e a asercao e sobre o conjunto INTEIRO. Um ano novo escrito com `milhar=False` reprova
    aqui, nomeando o arquivo e a linha.

    Motivo esperado, se falhar: um sitio do ano voltou a `milhar=False`, um ano novo entrou pela forma
    antiga, ou um sitio do ano sumiu (e ai o rotulo de mes perdeu o ano em alguma superficie).
    """
    sitios = _sitios_do_ano()
    assert len(sitios) == SITIOS_DO_ANO, (
        f"os sitios que gravam o ano mudaram: medido {len(sitios)}, declarado {SITIOS_DO_ANO}.\n"
        + "".join(f"  {arquivo_}:{linha}  {expressao}\n" for arquivo_, linha, expressao in sitios)
    )
    fora = [s for s in sitios if "milhar=formato.NUNCA" not in s[2]]
    assert not fora, (
        "sitio(s) que escrevem ano SEM passar pelo terceiro estado:\n"
        + "".join(f"  {arquivo_}:{linha}  {expressao}\n" for arquivo_, linha, expressao in fora)
        + "`milhar=False` diz 'este sitio nao agrupa' e deixa a convencao do idioma ter a ultima "
          "palavra; `en-US` agrupa sempre, e o ano sairia `Jan/2,025`. Use `formato.NUNCA`."
    )
    # E NENHUM DELES ESCREVE O LITERAL CRU em vez da constante: passar por fora da porta funciona (o
    # produto aceita o texto) e tira o sitio do inventario por sentido, que e como um sitio some sem
    # nada ficar vermelho.
    cru = [s for s in sitios if 'milhar="nunca"' in s[2] or "milhar='nunca'" in s[2]]
    assert not cru, f"sitio(s) do ano escrevendo o literal em vez de `formato.NUNCA`: {cru}"


# ================================================================================================
# AS CONSTANTES DE LEGENDA DE PAINEL <-> O CATALOGO, nos dois sentidos (PR D do passo 7)
# ================================================================================================
#
# POR QUE AS DUAS FORMAS EXISTEM, e por que isto nao e duplicacao por descuido. A constante e o TEXTO
# GRAVADO: ela e o que a tela, o painel HTML e o pacote do Power BI leem, e o que vale para analise que
# ninguem regenerou. A chave e de onde a RENDERIZACAO POR IDIOMA tira o texto. E o mesmo desenho de
# `rotulos_auditoria.ENUMS` <-> `enum.*` e de `rotulos.PHRASES` <-> `rotulos.coluna.*`: uma fonte
# guarda a PERTINENCIA, a outra o TEXTO, e a divergencia entre elas reprova aqui.
#
# A TABELA E (modulo, nome da constante, nome da chave). Ela e escrita; a GUARDA DE PREMISSA abaixo
# confere que os dois nomes existem de verdade no modulo, pelo mesmo motivo de `tests/rotulos_0_22.py`:
# nome que sumiu num rename reprova em vez de virar um par que ninguem compara.
LEGENDAS_DE_PAINEL = (
    ("indicadores", "MARGIN_CAPTION", "CHAVE_DA_MARGEM"),
    ("negocio", "SELLER_CAPTION", "CHAVE_DA_LEGENDA_DE_VENDEDOR"),
    ("negocio", "CORRELATION_CAPTION", "CHAVE_DA_LEGENDA_DE_CORRELACAO"),
    ("carteira", "ABC_CAPTION", "CHAVE_DA_LEGENDA_ABC"),
    ("carteira", "PARETO_CAPTION", "CHAVE_DA_LEGENDA_PARETO"),
    ("carteira", "RFM_CAPTION", "CHAVE_DA_LEGENDA_RFM"),
    ("projecao", "CAPTION", "CHAVE_DA_LEGENDA"),
    ("projecao", "SEASONAL_CAPTION", "CHAVE_DA_LEGENDA_SAZONAL"),
    ("termos", "CAPTION", "CHAVE_DA_LEGENDA"),
    ("termos", "VARIANTS_CAPTION", "CHAVE_DA_LEGENDA_DE_VARIANTES"),
)


def test_cada_legenda_de_painel_congelada_bate_com_a_chave_do_catalogo():
    """A IGUALDADE NOS DOIS SENTIDOS: a constante congelada e a chave dizem a mesma coisa em portugues.

    O QUE ESTE CASO PEGA: alguem editar uma das duas formas e nao a outra -- e ai o cofre guardaria um
    texto e a leitura produziria outro, e a analise mudaria de portugues ao ser reaberta. O QUE ELE
    NAO PEGA: a legenda nao chegar ao documento; quem pega isso e o golden e (P1).

    Motivo esperado, se falhar: a constante e a chave divergiram. Se a mudanca foi intencional, as duas
    mudam no MESMO commit, e a mudanca de portugues vai para o corpo da PR.
    """
    import importlib

    assert len(LEGENDAS_DE_PAINEL) == LEGENDAS_MEDIDAS, (
        f"a tabela tem {len(LEGENDAS_DE_PAINEL)} par(es) e esta declarada {LEGENDAS_MEDIDAS}; sem esta "
        "igualdade o laco abaixo poderia estar vazio"
    )
    divergentes = []
    for nome_do_modulo, constante, chave in LEGENDAS_DE_PAINEL:
        modulo = importlib.import_module(f"safe_analytics.{nome_do_modulo}")
        assert hasattr(modulo, constante), f"{nome_do_modulo}.{constante} nao existe"
        assert hasattr(modulo, chave), f"{nome_do_modulo}.{chave} nao existe"
        valor, chave_do_catalogo = getattr(modulo, constante), getattr(modulo, chave)
        assert chave_do_catalogo in CHAVES, (
            f"{nome_do_modulo}.{chave} aponta para {chave_do_catalogo!r}, que nao esta no catalogo"
        )
        do_catalogo = mensagens.t(chave_do_catalogo, mensagens.IDIOMA_PADRAO)
        if do_catalogo != valor:
            divergentes.append(f"  {nome_do_modulo}.{constante} vs {chave_do_catalogo}:\n"
                               f"    constante: {valor!r}\n"
                               f"    catalogo : {do_catalogo!r}")
    assert not divergentes, (
        "legenda(s) de painel em que a constante congelada e o catalogo divergem:\n"
        + "\n".join(divergentes)
    )


# Quantos pares (constante, chave) a PR D criou. Unidade: par. Re-medido pelo caso acima.
LEGENDAS_MEDIDAS = 10
