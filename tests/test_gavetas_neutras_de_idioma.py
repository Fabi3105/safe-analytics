"""AS DUAS GAVETAS NEUTRAS DE IDIOMA, e a condicao em que cada uma deixa de ser neutra.

POR QUE ISTO E CASO, e nao uma linha de comentario em `rotulos.py`. O modulo declara hoje duas tabelas
como "gaveta NEUTRA DE IDIOMA", e as duas afirmacoes sao VERDADEIRAS -- e CONDICIONAIS. A diferenca
importa porque uma afirmacao condicional escrita como se fosse geral e a forma de defeito que este
repositorio ja pagou mais de uma vez: ela envelhece em silencio, porque nada a reavalia no dia em que
a condicao muda.

AS DUAS CONDICOES, escritas aqui porque e aqui que ha quem as reprove:

  (a) `MASCULINE`/`FEMININE` sao catorze palavras PORTUGUESAS, consultadas por `_english` SO quando a
      gramatica do idioma diz `tem_genero`. Elas sao neutras POR AUSENCIA: hoje o unico idioma com
      genero e o portugues, e por isso nenhum outro idioma as alcanca. No dia em que um segundo idioma
      com genero entrar, `tem_genero` religa as tabelas e elas escolheriam a preposicao olhando palavra
      PORTUGUESA -- e o resultado seria plausivel e errado. `test_o_conjunto_de_idiomas_com_genero_e_
      exatamente_o_portugues` e a linha que acusa isso NO DIA, por igualdade.

  (b) `ENGLISH` mapeia token ingles para palavra portuguesa, e a tabela INVERTE DE PAPEL entre os dois
      idiomas do produto: em `pt-BR` sai o VALOR, em `en-US` sai a CHAVE -- que ja esta no idioma de
      destino. Ela e neutra porque a chave serve. Num idioma em que nem a chave nem o valor sirvam, a
      neutralidade acaba e a tabela vira divida de traducao.

O QUE ESTE ARQUIVO *NAO* FAZ, e a ausencia e deliberada: ele nao promete trabalho. Nenhuma das duas
condicoes esta no roteiro de nenhuma entrega, e nenhuma delas depende de um idioma que alguem tenha
pedido. As duas estao aqui pelo motivo oposto: e exatamente quando NAO HA nada no horizonte que
derrube uma generalizacao que esse tipo de afirmacao apodrece calada. O que elas garantem e que o dia
em que a condicao mudar seja um dia de teste vermelho, e nao de defeito entregue.

SO OS DOIS IDIOMAS DO PRODUTO SAO NOMEADOS AQUI, de proposito: a afirmacao vale por si, e citar um
terceiro a transformaria num plano. Ela nao e um plano.
"""

from __future__ import annotations

from pathlib import Path

from safe_analytics import mensagens, rotulos

# A TESTEMUNHA DESTA CONDICAO, nomeada em constante para `rotulos.py` poder apontar para ela sem que o
# ponteiro possa envelhecer: o caso abaixo confere que o fonte do modulo cita este nome.
NOME_DA_TESTEMUNHA = "test_o_conjunto_de_idiomas_com_genero_e_exatamente_o_portugues"

IDIOMA_COM_GENERO = mensagens.IDIOMA_PADRAO


def test_o_conjunto_de_idiomas_com_genero_e_exatamente_o_portugues():
    """(a) POR IGUALDADE: so o idioma padrao tem genero, e e so por isso que a gaveta e neutra.

    POR QUE POR IGUALDADE E NAO "contem". `>= {padrao}` passaria com um segundo idioma de genero
    ligado, que e precisamente a cena que derruba a gaveta. `== {padrao}` reprova no commit que liga
    `tem_genero` em qualquer outro idioma -- antes de o primeiro rotulo sair errado.

    O QUE FAZER QUANDO ELE REPROVAR, escrito aqui para a pessoa nao afrouxar o caso: o conserto NAO e
    acrescentar o idioma novo a este conjunto. E tirar o genero das tabelas de palavra e po-lo no
    catalogo DE CADA IDIOMA que tenha genero (`rotulos.genero.<token>`, com `m`/`f`), fazendo `_english`
    consultar o catalogo em vez das tabelas; `MASCULINE`/`FEMININE` viram tabela congelada, conferida
    contra o genero do idioma padrao. Enquanto isso nao for feito, as catorze palavras portuguesas
    escolheriam a preposicao de um idioma que nao e o delas.

    Motivo esperado, se falhar: alguem ligou `tem_genero` num segundo idioma.
    """
    com_genero = {idioma for idioma, gramatica in rotulos.GRAMATICAS.items() if gramatica.tem_genero}
    assert com_genero == {IDIOMA_COM_GENERO}, (
        f"idiomas com genero: {sorted(com_genero)}. A gaveta neutra de `MASCULINE`/`FEMININE` vale "
        f"POR AUSENCIA -- enquanto so {IDIOMA_COM_GENERO} tem genero, nenhum outro idioma consulta "
        f"aquelas catorze palavras portuguesas. Veja a condicao de saida na docstring deste caso.")


def test_as_tabelas_de_genero_sao_todas_palavras_do_idioma_padrao():
    """A premissa da condicao (a), medida: as catorze palavras SAO do idioma padrao.

    POR QUE ISTO VEM JUNTO: sem esta medida, a frase "elas escolheriam a preposicao olhando palavra
    portuguesa" seria raciocinio. Com ela, e medida -- as catorze estao TODAS entre os valores de
    `ENGLISH`, que e a tabela que traduz para o idioma padrao, e nenhuma esta fora dele.

    Motivo esperado, se falhar: entrou palavra nas tabelas de genero que nao vem do tradutor, e ai a
    condicao (a) passa a falar de um conjunto diferente do que ela descreve.
    """
    genero = rotulos.MASCULINE | rotulos.FEMININE
    assert len(genero) == len(rotulos.MASCULINE) + len(rotulos.FEMININE), (
        "palavra repetida entre masculino e feminino")
    de_fora = sorted(genero - set(rotulos.ENGLISH.values()))
    assert not de_fora, (
        f"palavra(s) de genero que nao sao valor do tradutor: {de_fora}. A condicao (a) afirma que as "
        f"palavras de genero sao do idioma padrao porque elas vem de la; palavra de outra origem "
        f"quebra essa premissa.")


def test_a_gaveta_do_tradutor_deixa_de_ser_neutra_quando_a_chave_nao_serve():
    """(b) A neutralidade de `ENGLISH` E CONDICIONAL, e a condicao e executavel.

    O QUE A GAVETA AFIRMA: a tabela nao precisa de traducao porque, no segundo idioma do produto, quem
    sai e a CHAVE -- e a chave ja esta naquele idioma. Este caso mede as duas metades dessa frase: a
    chave e ASCII (quem sai nao carrega acento do idioma padrao) e o valor NAO e (ele e do idioma
    padrao, e por isso nao serviria como saida).

    A CONDICAO DE SAIDA, em uma linha: num idioma em que nem a chave nem o valor sirvam, esta gaveta
    deixa de ser neutra e as 46 entradas viram divida de traducao -- `rotulos.palavra.<token>` no
    catalogo daquele idioma. Nada aqui promete esse trabalho; o que este caso garante e que ninguem
    precise descobrir sozinho que a gaveta era condicional.

    Motivo esperado, se falhar: a tabela passou a ter chave com acento (e ai a chave deixou de servir
    como saida do segundo idioma), ou valor sem acento nenhum em nenhuma entrada (e ai a afirmacao de
    que o valor e do idioma padrao perdeu a medida).
    """
    chaves_nao_ascii = sorted(chave for chave in rotulos.ENGLISH if not chave.isascii())
    assert not chaves_nao_ascii, (
        f"chave(s) do tradutor fora do ASCII: {chaves_nao_ascii}. A gaveta e neutra porque A CHAVE e "
        f"o que sai no segundo idioma do produto; chave com acento do idioma padrao nao serve.")
    valores_do_idioma_padrao = [valor for valor in rotulos.ENGLISH.values() if not valor.isascii()]
    assert valores_do_idioma_padrao, (
        "nenhum valor do tradutor tem acento. A gaveta e declarada neutra porque o VALOR e do idioma "
        "padrao e a CHAVE serve no outro; sem nenhum valor acentuado essa afirmacao perdeu a medida.")


def test_rotulos_aponta_para_a_condicao_de_saida_das_duas_gavetas():
    """O CONSERTO, com a caracterizacao invertida: `rotulos.py` diz ONDE a condicao esta medida.

    ANTES DESTE COMMIT o modulo dizia "gaveta NEUTRA DE IDIOMA POR AUSENCIA" e parava por ai: quem o
    lia ficava sabendo que a gaveta existia e nao ficava sabendo em que condicao ela cai, nem onde isso
    estava medido. O caso anterior afirmava esse estado; este exige o oposto.

    POR QUE O PONTEIRO E CONFERIDO E NAO SO ESCRITO: ponteiro em prosa envelhece -- renomear a
    testemunha deixaria o comentario apontando para um caso que nao existe mais, e ninguem notaria. Com
    o nome vindo de `NOME_DA_TESTEMUNHA` e conferido contra o fonte, rename quebra o caso.

    Motivo esperado, se falhar: a testemunha foi renomeada e o comentario de `rotulos.py` ficou para
    tras, ou alguem tirou o ponteiro ao reescrever o comentario da gaveta.
    """
    fonte = Path(rotulos.__file__).read_text(encoding="utf-8")
    assert NOME_DA_TESTEMUNHA in fonte, (
        f"`rotulos.py` declara as duas gavetas como neutras e nao aponta para {NOME_DA_TESTEMUNHA!r}. "
        f"Gaveta condicional sem ponteiro para quem a mede e afirmacao que apodrece calada.")
    # E A OUTRA GAVETA TAMBEM APONTA: as duas condicoes sao independentes, e uma so apontada deixaria
    # a outra como afirmacao geral.
    assert fonte.count("tests/test_gavetas_neutras_de_idioma.py") == 2, (
        "as duas gavetas neutras tem de apontar para a testemunha, uma cada: medido, o fonte cita o "
        f"arquivo {fonte.count('tests/test_gavetas_neutras_de_idioma.py')} vez(es)")
