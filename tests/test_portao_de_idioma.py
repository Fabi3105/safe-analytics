"""O PORTAO DE IDIOMA NAO MUDA DE CARONA: `pendentes` por superficie, e o portao so le o resumo.

A REGRA E DECISAO DO DONO DE 17/12 (opcao (a) da decisao 2 do plano do pos-passo 7):
`IDIOMAS_DISPONIVEIS` continua derivado SO de `pendentes.resumo`. O ingles continua oferecido na API
com as outras superficies ainda em portugues, declaradas; e o README diz o que sai em ingles numa secao
DERIVADA (veja `scripts/secao_de_idiomas.py`), nunca escrita a mao.

O QUE A REGRA IMPEDE, dito em voz alta porque e o motivo inteiro de ela existir: que a primeira PR de
superficie tire `en-US` da API para todo mundo. Sem ela, declarar `pendentes.relatorio` nao vazio --
que e a coisa certa a fazer quando a superficie do relatorio comeca a migrar -- faria o resumo
executivo, que o dono ja leu frase a frase e aprovou por digesto, sumir da oferta por causa de uma
superficie que ninguem prometeu ainda. O portao e do resumo; a declaracao e de cada superficie.

E A REGRA E AFIRMADA POR CASO, e nao por leitura do codigo: dois catalogos SINTETICOS, em memoria, um
com pendencia so fora do resumo e outro com pendencia no resumo. O primeiro TEM de entrar na oferta; o
segundo, nao. Afirmar isso lendo a expressao do produto seria a guarda que mede a si mesma.
"""

from __future__ import annotations

import os
import subprocess
import sys

import inventario_de_texto as inv
import pytest
from safe_analytics import mensagens

# A MARCA `sem_tela` COBRE TAMBEM A DERIVACAO DE `pendentes`, e isso mudou na E2a: desde que o cromo
# do painel passou a morar no `painel.jsx`, `inv.chaves_da_superficie` le os DOIS lados do universo --
# o pacote Python por `ast` e os arquivos da interface pelo parser que os compila. Sem a leitura da
# tela, a familia nova do cromo nao teria superficie nenhuma reivindicando-a e a pendencia dela cairia
# na lista do RESUMO, que e a lista do portao. No CI o `node` e a interface existem (o job os instala),
# entao nada pula la -- e a trava do CI reprova qualquer pulado.
sem_tela = pytest.mark.skipif(bool(inv.tela_parseavel()), reason=inv.tela_parseavel() or "")

TRADUZIDO = "en-US"
UMA_CHAVE = "negocio.tendencia.titulo"


# ================================================================================================
# O PORTAO, POR CASO
# ================================================================================================

def test_a_pendencia_fora_do_resumo_nao_tira_o_idioma_da_oferta():
    """CASO 1: pendencia em superficie que NAO e o resumo -> o idioma CONTINUA na oferta.

    Motivo esperado, se falhar: o portao passou a olhar mais de uma superficie, e ai uma PR de
    superficie derruba a oferta do resumo de carona.
    """
    catalogo = mensagens.Catalogo(
        TRADUZIDO, {UMA_CHAVE: "Trend"}, {mensagens.SUPERFICIE_DO_RESUMO: [], "relatorio": [UMA_CHAVE]})
    oferta = _oferta_com({TRADUZIDO: catalogo})
    assert TRADUZIDO in oferta, (
        f"o idioma saiu da oferta por pendencia em outra superficie. A decisao do dono de 17/12 e a "
        f"oposta: o portao le so {mensagens.SUPERFICIE_DO_RESUMO!r}.")


def test_a_pendencia_no_resumo_tira_o_idioma_da_oferta():
    """CASO 2: pendencia NO resumo -> o idioma sai da oferta.

    O par do caso 1. Sem ele, "o portao le so o resumo" passaria tambem com um portao que nao le nada.
    """
    catalogo = mensagens.Catalogo(
        TRADUZIDO, {UMA_CHAVE: "Trend"}, {mensagens.SUPERFICIE_DO_RESUMO: [UMA_CHAVE], "relatorio": []})
    assert TRADUZIDO not in _oferta_com({TRADUZIDO: catalogo})


def test_a_superficie_nao_declarada_tira_o_idioma_da_oferta():
    """CASO 3: catalogo que NAO declara o resumo -> fora da oferta. Ausencia nao vale por vazio.

    POR QUE ESTE TERCEIRO CASO: ele e a diferenca entre "declarou que nao falta nada" e "nao disse
    nada". Um catalogo novo sem o campo entraria na oferta se a ausencia fosse lida como lista vazia, e
    entregaria documento meio traduzido.
    """
    catalogo = mensagens.Catalogo(TRADUZIDO, {UMA_CHAVE: "Trend"}, {"relatorio": []})
    assert TRADUZIDO not in _oferta_com({TRADUZIDO: catalogo})


def _oferta_com(catalogos: dict) -> tuple[str, ...]:
    """A oferta de idiomas que o PRODUTO calcularia para esses catalogos.

    UMA LINHA SO, E ELA CHAMA O PRODUTO. Ate o commit anterior a derivacao do portao estava ESCRITA
    DENTRO da constante de modulo, e nao havia como um caso passar um catalogo sintetico por ela -- a
    constante foi calculada no import. A unica alternativa seria copiar a expressao para ca, e copia
    concorda consigo mesma: o caso ficaria verde e o dia em que o produto mudasse a regra os dois
    ficariam verdes e discordantes. Com a derivacao nomeada no produto, os tres casos acima falam com
    O PRODUTO.
    """
    return mensagens.idiomas_sem_pendencia(catalogos)


def test_a_derivacao_do_portao_tem_nome_que_um_caso_pode_chamar():
    """O CONSERTO, com a caracterizacao invertida: a regra do portao e funcao, e a constante a usa.

    ANTES DESTE COMMIT `IDIOMAS_DISPONIVEIS` era uma expressao avaliada no import e nada mais: nao
    havia funcao que um caso pudesse chamar com catalogo sintetico, e os tres casos acima teriam de
    falar com uma copia da regra. O caso anterior afirmava esse estado; este exige o oposto.

    AS DUAS METADES, e uma sozinha nao vale: a funcao existe E a constante sai dela. So a primeira
    deixaria o produto com duas regras de portao -- a nomeada, que os casos exercitam, e a antiga, que
    a API usa --, e essa divergencia e pior que a ausencia da funcao, porque ela passa verde.

    Motivo esperado, se falhar: a funcao saiu, ou a constante voltou a ter expressao propria.
    """
    assert callable(getattr(mensagens, "idiomas_sem_pendencia", None)), (
        "a derivacao do portao nao tem nome. Sem ela, nenhum caso pode exercitar a regra com catalogo "
        "sintetico, e o portao fica provado apenas por leitura do codigo.")
    assert mensagens.IDIOMAS_DISPONIVEIS == mensagens.idiomas_sem_pendencia(mensagens.CATALOGOS), (
        "a constante da API e a funcao nomeada discordam: ha duas regras de portao no produto")


def test_dar_nome_a_derivacao_nao_muda_a_oferta_de_hoje():
    """A oferta de HOJE, pinada -- para o conserto do portao ser provadamente neutro.

    Este caso vale nos dois lados da inversao: antes do conserto ele prende o valor atual; depois, ele
    prende que dar nome a derivacao nao mudou nada. "Nada visivel muda" e a promessa desta PR, e esta e
    a linha que a sustenta no portao.
    """
    assert mensagens.IDIOMAS_DISPONIVEIS == ("en-US", "pt-BR")
    assert _oferta_com(mensagens.CATALOGOS) == mensagens.IDIOMAS_DISPONIVEIS


# ================================================================================================
# `pendentes` POR SUPERFICIE, DERIVADO
# ================================================================================================

@sem_tela
def test_os_catalogos_declaram_as_superficies_com_pino_e_a_lista_de_cada_uma_e_a_derivada():
    """O CONSERTO, com a caracterizacao invertida: as superficies declaradas sao as que tem pino.

    ANTES DESTE COMMIT os catalogos do disco so conheciam a superficie do resumo, e as outras nao
    tinham onde declarar pendencia. O caso anterior afirmava esse estado.

    DUAS COISAS, e as duas por igualdade: o CONJUNTO de superficies declaradas e exatamente o resumo
    mais as que tem arquivo de pinos, e a LISTA de cada superficie nova e exatamente a derivada.
    Nenhuma das duas e escrita a mao aqui -- a primeira sai do glob dos pinos, a segunda da diferenca
    de chaves. Superficie nova com pino entra sozinha nesta conta e reprova ate alguem a declarar.

    A LISTA DO RESUMO NAO ENTRA NESTA COMPARACAO, e a ausencia e a regra do dono de 17/12: ela e a
    lista do PORTAO, e quem a confere e
    `test_vazamento_de_portugues.py::test_a_lista_de_pendentes_de_cada_catalogo_e_igual_a_derivada_do_portugues`.

    Motivo esperado, se falhar: nasceu arquivo de pinos e ninguem declarou a superficie no catalogo, ou
    uma superficie passou a ter chave faltando no catalogo traduzido -- e ai a lista dela deixa de ser
    vazia, que e o movimento certo, e basta grava-la.
    """
    esperadas = sorted({mensagens.SUPERFICIE_DO_RESUMO} | set(inv.pinos_por_superficie()))
    for idioma, catalogo in sorted(mensagens.CATALOGOS.items()):
        assert sorted(catalogo.pendentes) == esperadas, (
            f"{idioma}: superficies declaradas {sorted(catalogo.pendentes)}, esperadas {esperadas}")
        derivado = inv.pendentes_derivados(catalogo)
        declarado = {superficie: catalogo.pendentes[superficie] for superficie in derivado}
        assert declarado == derivado, (
            f"{idioma}: `pendentes` por superficie declarado {declarado} e derivado {derivado}")


@sem_tela
def test_a_derivacao_de_pendentes_por_superficie_pega_a_chave_que_falta():
    """CONTROLE POSITIVO da derivacao: tire uma chave do traduzido e ela aparece NA SUPERFICIE CERTA.

    POR QUE ESTE CASO E O QUE SALVA A DERIVACAO DE NAO MEDIR NADA. Hoje o catalogo traduzido tem TODAS
    as chaves do padrao, entao `chaves(da superficie) - chaves(traduzido)` da vazio para toda
    superficie -- e "declarado == derivado" seria `[] == []`, que passa com uma derivacao quebrada,
    com uma derivacao que devolve sempre vazio, e ate com uma que nao le nada. Com a chave removida em
    memoria, a derivacao tem de ACHAR a falta, e tem de acha-la na superficie que cita a chave.

    Motivo esperado, se falhar: a derivacao parou de ler os sitios de mensagem, ou a atribuicao de
    arquivo a superficie mudou e a chave passou a pertencer a outra.
    """
    por_superficie = {superficie: inv.chaves_da_superficie(superficie)
                      for superficie in inv.pinos_por_superficie()}
    com_chave = sorted(s for s, chaves in por_superficie.items() if chaves)
    assert com_chave, "nenhuma superficie cita chave de catalogo: a derivacao nao esta lendo nada"
    alvo = com_chave[0]
    chave = sorted(por_superficie[alvo])[0]
    completo = mensagens.CATALOGOS[TRADUZIDO]
    furado = mensagens.Catalogo(
        TRADUZIDO, {k: v for k, v in completo.mensagens.items() if k != chave}, completo.pendentes)
    derivado = inv.pendentes_derivados(furado)
    assert chave in derivado[alvo], (
        f"a chave {chave!r} sumiu do catalogo traduzido e a derivacao nao a pos em {alvo!r}: "
        f"{derivado[alvo]}")
    # E ela NAO aparece em superficie que nao a cita: a derivacao e por sitio, nao por catalogo inteiro.
    sem_a_chave = [s for s, chaves in por_superficie.items() if chave not in chaves]
    for superficie in sem_a_chave:
        assert chave not in derivado[superficie], (
            f"{superficie!r} nao cita {chave!r} e mesmo assim a recebeu como pendencia")


@sem_tela
def test_a_derivacao_de_pendentes_nao_toca_a_superficie_do_resumo():
    """A REGRA DO DONO EM FORMA DE CODIGO: a derivacao por superficie nao produz lista do resumo.

    Se produzisse, a primeira PR de superficie poderia reescrever a lista que o PORTAO le -- por
    tabela, sem ninguem decidir nada. A lista do resumo continua sendo a que o arquivo do catalogo
    declara.

    Motivo esperado, se falhar: alguem pos um arquivo de pinos com `SUPERFICIE = "resumo"`, ou a
    derivacao passou a incluir o resumo.
    """
    derivado = inv.pendentes_derivados(mensagens.CATALOGOS[TRADUZIDO])
    assert mensagens.SUPERFICIE_DO_RESUMO not in derivado, (
        "a derivacao por superficie produziu a lista do resumo. Essa lista e a do portao, e ela nao "
        "pode ser escrita por tabela de superficie -- veja a decisao 2 do dono, opcao (a).")


# ================================================================================================
# A SECAO DO README
# ================================================================================================

@sem_tela
def test_a_secao_de_idiomas_do_readme_e_igual_a_derivada():
    """O CONSERTO, com a caracterizacao invertida: a secao do README e DERIVADA, por IGUALDADE.

    ANTES DESTE COMMIT o README afirmava em prosa o que sai e o que nao sai em ingles. A afirmacao
    estava correta e nao tinha nada que a mantivesse correta -- e o repositorio e publico desde o
    primeiro commit, entao ela e promessa publica sem instrumento, que e a forma mais cara de prosa
    envelhecida que este repositorio pode ter.

    POR IGUALDADE E NAO POR SUBSTRING: substring passaria com a secao certa mais uma linha velha
    embaixo, que e exatamente como esse tipo de prosa apodrece -- ninguem apaga, so acrescenta.

    Motivo esperado, se falhar: uma superficie ficou pronta (ou deixou de estar) e a secao nao foi
    regerada. O conserto e uma linha: `python scripts/secao_de_idiomas.py --escrever`.
    """
    import secao_de_idiomas

    assert secao_de_idiomas._do_readme() == secao_de_idiomas.secao(), (
        "a secao de idiomas do README nao e a derivada. Rode "
        "`python scripts/secao_de_idiomas.py --escrever`.")


@sem_tela
def test_o_gerador_da_secao_derivada_fecha_sobre_as_superficies_com_pino():
    """O gerador cobre TODA superficie com pino, e nomeia cada uma. Vale nos dois lados da inversao.

    POR QUE ELE JA VALE ANTES DO CONSERTO: o que este caso mede nao e o README, e o GERADOR -- que toda
    superficie com pino aparece na lista, com nome publico e ordem propria. Sem isto, a secao derivada
    poderia nascer silenciosamente incompleta, e uma secao de README que esquece uma superficie afirma
    que ela sai em ingles.

    Motivo esperado, se falhar: entrou superficie sem nome publico ou sem ordem, ou duas superficies
    disputam a mesma ordem.
    """
    import secao_de_idiomas

    pendentes = secao_de_idiomas._superficies_pendentes(mensagens.CATALOGOS[TRADUZIDO])
    assert len(pendentes) == len(inv.pinos_por_superficie()), (
        f"{len(pendentes)} superficie(s) na secao derivada e {len(inv.pinos_por_superficie())} com "
        f"pino: hoje NENHUMA esta pronta, entao as duas contagens tem de bater")
    ordens = [ordem for ordem, _ in pendentes]
    assert len(ordens) == len(set(ordens)), f"ordem publica repetida: {ordens}"
    derivada = secao_de_idiomas.secao()
    for _, nome in pendentes:
        # Sem a primeira letra: a secao sobe a inicial de cada item da lista, e comparar com ela
        # mediria a capitalizacao em vez da presenca.
        assert nome[1:] in derivada, f"a superficie {nome!r} nao aparece na secao derivada"
    assert secao_de_idiomas.ABRE in derivada and secao_de_idiomas.FECHA in derivada


@sem_tela
def test_o_gerador_da_secao_recusa_rodar_sem_o_parser_da_tela(monkeypatch):
    """CENA QUE TEM DE REPROVAR: sem parser de tela, o gerador ABORTA em vez de gerar meia secao.

    POR QUE ISTO E CASO. Duas superficies -- os graficos e metade da tela -- so tem arquivo de
    interface. Um gerador que contasse so o lado Python as veria com zero prosa e escreveria no README
    que elas JA SAEM EM INGLES. Medido: foi o que a primeira versao deste gerador fez. A guarda nova
    aborta, e esta cena e o que impede alguem de tira-la por parecer defensiva.

    Motivo esperado, se falhar: a guarda saiu, ou virou aviso.
    """
    import secao_de_idiomas

    monkeypatch.setattr(inv, "tela_parseavel", lambda: "cena sintetica: sem parser de tela")
    with pytest.raises(SystemExit) as erro:
        secao_de_idiomas.secao()
    assert "cena sintetica" in str(erro.value)


def test_o_gerador_da_secao_roda_pela_linha_de_comando():
    """O script roda como script, e nao so como modulo importado.

    Motivo esperado, se falhar: o script quebrou na linha de comando -- e e por ela que a pessoa o usa
    para regravar a secao.
    """
    # `PYTHONIOENCODING` e obrigatorio na cena: no Windows a saida padrao do filho sai na pagina de
    # codigo do console, e a secao tem acento. Sem isto, o caso reprovaria por decodificacao -- defeito
    # do instrumento, nao do script.
    ambiente = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    saida = subprocess.run([sys.executable, str(inv.RAIZ / "scripts" / "secao_de_idiomas.py")],
                           capture_output=True, text=True, encoding="utf-8", env=ambiente)
    assert saida.returncode == 0, saida.stderr
    assert "inglês" in saida.stdout
