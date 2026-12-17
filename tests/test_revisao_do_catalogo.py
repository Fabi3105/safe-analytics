"""A PAGINA DE REVISAO mostra a frase que o produto imprime -- e o ano nao agrupa nela.

POR QUE ESTE ARQUIVO EXISTE, e a resposta e um defeito medido e nao uma precaucao. A PR do ano
consertou os quatro sitios do produto que escrevem ano, os seis resumos em ingles foram recontados em
ZERO ocorrencia de ano agrupado, e a COLUNA DE EXEMPLO desta mesma pagina continuava imprimindo
`nov/2.025` em portugues e `Nov/2,025` em ingles. Quem viu foi uma pessoa lendo a pagina, nao o
instrumento. A pagina e o unico artefato que a revisao humana do dono le; instrumento que mostra
frase diferente da que o produto imprime gasta essa revisao, que acontece uma vez.

A CAUSA, MEDIDA. A coluna de exemplo escrevia o numero chamando `formato.numero(valor, casas,
idioma=idioma)` SEM `milhar`, isto e, no estado PADRAO -- e o padrao AGRUPA nos dois idiomas
(`2.025` em `pt-BR`, `2,025` em `en-US`). Os quatro sitios do produto passam `formato.NUNCA`, que
escreve `2025` nos dois. A pagina escolhia o estado por conta propria, e escolhia outro.

O CONSERTO FOI NO GERADOR, e nao no produto: medido por varredura de todo arquivo versionado, a chave
`periodo.rotulo_do_mes` e a UNICA do catalogo com `num_ano`, as quatro chamadas que a montam passam
`formato.NUNCA`, e o marcador posto dentro dela aparece em 20 dos 30 entregaveis do golden -- 96
ocorrencias no relatorio, 96 no resumo, zero no dossie -- todas sem agrupamento. O produto estava
certo; a pagina e que estava errada.

O QUE ESTE ARQUIVO PRENDE:

  - que o estado de milhar do exemplo vem DERIVADO do produto, e nao escolhido pela pagina;
  - que a varredura de ano agrupado ACHA o ano agrupado quando ele existe (cena plantada) e NAO acha
    grandeza que agrupa por decisao do dono (o falso positivo que a primeira versao dela tinha);
  - que a geracao RECUSA gravar pagina com ano agrupado, pelo codigo de saida.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ / "scripts") not in sys.path:
    sys.path.insert(0, str(RAIZ / "scripts"))

import revisao_do_catalogo as revisao  # noqa: E402
from safe_analytics import formato, mensagens  # noqa: E402

PT = mensagens.CATALOGOS[mensagens.IDIOMA_PADRAO].mensagens

# A CHAVE DO ANO, e o fato de ela ser a UNICA com `num_ano` -- medido, nao suposto.
CHAVE_DO_ANO = "periodo.rotulo_do_mes"
ARGUMENTO_DO_ANO = "num_ano"


def test_a_chave_do_ano_e_a_unica_do_catalogo_com_num_ano():
    """A premissa de tudo o que vem abaixo, afirmada em vez de assumida.

    Motivo esperado, se falhar: uma chave nova passou a receber `num_ano`. Ai ela precisa entrar na
    mesma conta, e os numeros deste arquivo e do relatorio da PR saem errados ate alguem remedir.
    """
    com_ano = sorted(chave for chave, texto in PT.items() if f"{{{ARGUMENTO_DO_ANO}}}" in texto)
    assert com_ano == [CHAVE_DO_ANO], f"chaves com `{ARGUMENTO_DO_ANO}`: {com_ano}"


def test_o_estado_de_milhar_do_exemplo_vem_do_produto_e_nao_da_pagina():
    """O ESTADO DO ANO E `formato.NUNCA`, e quem diz isso e o produto, por derivacao `ast`.

    Nao basta a pagina imprimir certo hoje: ela tem de imprimir certo porque PERGUNTOU ao sitio. Uma
    linha escrita a mao consertaria o caso de hoje e envelheceria calada no dia em que um sitio
    trocasse de estado.

    Motivo esperado, se falhar: a derivacao parou de achar a chamada do produto (e ai o exemplo cai
    no padrao de grandeza e o ano volta a agrupar em ingles), ou o produto trocou o estado do ano.
    """
    assert revisao.ESTADOS_DE_MILHAR, "a derivacao nao achou par nenhum: ela nao mede nada"
    estado = revisao.milhar_do_exemplo(CHAVE_DO_ANO, ARGUMENTO_DO_ANO)
    assert estado == formato.NUNCA, (
        f"o exemplo do ano saiu com `milhar={estado!r}` e o produto passa `formato.NUNCA`. Com "
        f"qualquer outro estado a pagina mostra ao dono uma frase que o produto nao imprime."
    )
    # E o par esta no mapa por DERIVACAO, nao pelo padrao: tirar a chamada do produto muda a resposta.
    assert (CHAVE_DO_ANO, ARGUMENTO_DO_ANO) in revisao.ESTADOS_DE_MILHAR
    # O padrao e GRANDEZA, e ele e DIFERENTE do estado do ano -- sem isso o caso acima seria trivial.
    assert revisao.MILHAR_PADRAO_DO_EXEMPLO != formato.NUNCA


def test_o_exemplo_do_ano_sai_sem_agrupamento_nos_dois_idiomas():
    """O efeito, por VALOR e nos dois idiomas -- a prova que fecha a causa medida.

    `milhar=False` NAO bastaria: em `en-US` ele e sobreposto pela convencao e escreve `2,025`. E por
    isso que o caso compara os tres estados, e nao so o escolhido.

    Motivo esperado, se falhar: `formato.NUNCA` deixou de ser o estado que idioma nenhum sobrepoe.
    """
    for idioma in ("pt-BR", revisao.INGLES):
        escrito = revisao._valor_de_exemplo(ARGUMENTO_DO_ANO, idioma, CHAVE_DO_ANO)
        assert escrito == "2025", f"{idioma}: o exemplo do ano saiu {escrito!r}"
        # As duas formas que NAO servem, para o caso acima nao passar por coincidencia.
        assert formato.numero(2025, 0, idioma=idioma) != "2025"
    assert formato.numero(2025, 0, milhar=False, idioma=revisao.INGLES) == "2,025", (
        "`milhar=False` parou de ser sobreposto em ingles; se isso mudou, a razao de `NUNCA` existir "
        "mudou junto e este arquivo inteiro precisa ser remedido"
    )


def test_a_varredura_acha_o_ano_agrupado_e_poupa_a_grandeza_que_agrupa():
    """CENA PLANTADA nas duas direcoes -- e a segunda metade e conserto de um falso positivo medido.

    A primeira versao desta varredura procurava qualquer numero de quatro digitos agrupado e acusava
    `1.234`, `1.114`, `1.100` e `1.370`, que sao GRANDEZA e agrupam por decisao do dono. Guarda que
    reprova o certo acaba desligada, entao ela procura a forma em que o ano de fato aparece, com os
    tokens de mes saindo do catalogo de cada idioma.

    Motivo esperado, se falhar: a varredura ficou cega (primeira metade) ou larga demais (segunda).
    """
    catalogos = {"pt-BR": PT, revisao.INGLES: PT}
    # (a) ACHA: a forma exata que a pagina imprimia antes do conserto.
    achados = revisao.anos_agrupados("… nov/2.025 …", catalogos)
    assert achados["pt-BR"] == ["nov/2.025"], achados
    # (b) NAO ACHA grandeza agrupada, que e legitima.
    for grandeza in ("1.234", "1.114 registros", "R$ 1.370,0 mil", "5.570"):
        poupados = revisao.anos_agrupados(grandeza, catalogos)
        assert not any(poupados.values()), f"{grandeza!r} foi acusado e e grandeza: {poupados}"
    # (c) NAO ACHA o ano escrito CERTO, que e o que a pagina tem de ter.
    assert not any(revisao.anos_agrupados("… nov/2025 …", catalogos).values())
    # (d) E os tokens de mes sao DERIVADOS do catalogo, nao escritos aqui: catalogo sem mes nao mede.
    assert len(revisao._meses(PT)) == 12, "os doze meses sairam do catalogo"


def test_a_geracao_recusa_gravar_pagina_com_ano_agrupado(tmp_path, monkeypatch):
    """A RECUSA, exercida de ponta a ponta: a cena deformada tem de sair pelo codigo de saida 4.

    A cena desliga a derivacao -- a pagina volta a escolher o estado por conta propria, que e
    exatamente o defeito de antes -- e exige que `main` RECUSE gravar. Sem este caso, a varredura
    poderia existir e nunca ser consultada, que e o jeito de uma guarda nao guardar nada.

    O catalogo ingles usado e o PORTUGUES: este caso mede a recusa, nao a traducao, e assim ele nao
    depende de `catalogo/en-US.json`, que so entra na arvore depois do carimbo do dono.
    """
    import json

    falso_en = tmp_path / "en-US.json"
    falso_en.write_text(json.dumps({"idioma": revisao.INGLES, "pendentes": {"resumo": []},
                                    "mensagens": PT}, ensure_ascii=False), encoding="utf-8")
    saida = tmp_path / "pagina.html"

    monkeypatch.setattr(revisao, "milhar_do_exemplo", lambda chave, nome: True)
    codigo = revisao.main(["--en", str(falso_en), "--saida", str(saida), "--sem-documentos"])
    assert codigo == 4, f"a geracao devolveu {codigo} com ano agrupado na pagina"
    assert not saida.exists(), "a pagina com ano agrupado foi GRAVADA, e ela nao pode chegar ao dono"

    # E O CONTROLE POSITIVO DA PROPRIA RECUSA: sem a cena deformada, a mesma chamada grava e sai 0.
    monkeypatch.undo()
    assert revisao.main(["--en", str(falso_en), "--saida", str(saida), "--sem-documentos"]) == 0
    assert saida.exists() and saida.stat().st_size > 10_000


def test_a_pagina_nao_pede_nada_de_fora_nem_escreve_caminho_de_maquina(tmp_path):
    """O repositorio e PUBLICO e a pagina e local: nenhuma requisicao, nenhum caminho de maquina.

    A varredura e a mesma `_externos` de `tests/test_sigilo.py`, aplicada ao HTML gerado, e o padrao
    de caminho e o mesmo do portao de commit. A pagina vai para fora do repositorio, mas vai para a
    mao do dono, e um `http` dentro dela quebraria a promessa de "sem rede" na unica hora em que
    alguem de fato a abre num navegador.

    Motivo esperado, se falhar: entrou `<link>`, `<img src=//…>`, `fetch` ou um caminho absoluto.
    """
    import json
    import re

    import test_sigilo

    falso_en = tmp_path / "en-US.json"
    falso_en.write_text(json.dumps({"idioma": revisao.INGLES, "pendentes": {"resumo": []},
                                    "mensagens": PT}, ensure_ascii=False), encoding="utf-8")
    saida = tmp_path / "pagina.html"
    assert revisao.main(["--en", str(falso_en), "--saida", str(saida), "--sem-documentos"]) == 0
    pagina = saida.read_text(encoding="utf-8")
    assert not test_sigilo._externos(pagina), test_sigilo._externos(pagina)
    assert "http" not in pagina, "a palavra `http` aparece na pagina que se diz sem rede"
    for nome, padrao in (("unidade de disco", r"[A-Za-z]:[\\/]"),
                         ("perfil de usuario", r"(?i)users[\\/]"),
                         ("caminho de rede", r"\\\\[A-Za-z0-9_.-]+\\")):
        assert not re.search(padrao, pagina), f"{nome} dentro da pagina"


def test_toda_chave_do_catalogo_rende_exemplo_sem_estourar():
    """PISO DE CEGUEIRA da tabela: chave que estoura sairia da pagina e ninguem a revisaria.

    Uma chave cujo exemplo estoure some da tabela com uma mensagem no lugar, e o dono nao tem como
    saber que aquela frase existia. O caso varre TODAS as chaves em TODAS as combinacoes de ramo que
    a pagina monta, e reprova NOMEANDO as que estouraram -- um `parametrize` por chave diria o mesmo
    e acrescentaria quase quatrocentos casos ao marcador por uma guarda so.

    A contagem de linhas e DERIVADA e pinada por igualdade contra o que a pagina monta: sem ela,
    `combinacoes_de_ramo` devolvendo lista vazia faria este caso passar sem renderizar nada.

    Motivo esperado, se falhar: um argumento novo sem exemplo declarado, ou um ramo que a enumeracao
    nao alcanca.
    """
    ruins: list[str] = []
    linhas = 0
    for chave, texto_da_chave in sorted(PT.items()):
        nos = mensagens.analisar(texto_da_chave)
        for ramos in revisao.combinacoes_de_ramo(nos):
            linhas += 1
            try:
                saida = mensagens._render(
                    nos, revisao._argumentos(nos, "pt-BR", ramos, chave), "pt-BR", chave)
            except Exception as erro:  # noqa: BLE001
                ruins.append(f"  {chave} {ramos}: estourou {erro!r}")
                continue
            if not saida and texto_da_chave:
                ruins.append(f"  {chave} {ramos}: rendeu texto vazio")
    assert not ruins, ("chave(s) cujo exemplo a pagina nao consegue montar:\n"
                       + "\n".join(ruins))
    assert linhas == len(revisao.linhas_da_tabela(PT, PT)), (
        f"o caso percorreu {linhas} linha(s) e a pagina monta "
        f"{len(revisao.linhas_da_tabela(PT, PT))}: ele nao esta medindo a mesma tabela"
    )
    assert linhas > len(PT), (
        f"{linhas} linha(s) para {len(PT)} chave(s): as combinacoes de ramo sumiram, e e dentro do "
        "ramo que a frase muda de sentido"
    )


# ================================================================================================
# AS PAGINAS RENDERIZADAS, lado a lado
#
# Nenhum caso aqui RASTERIZA: gerar os seis resumos nos dois idiomas e rasterizar as 38 paginas leva
# minutos, e a suite inteira nao pode pagar isso por uma guarda. O que os casos medem e a MONTAGEM --
# o pareamento, o aviso de divergencia e a queda sem rasterizador --, com bytes sinteticos no lugar
# das imagens. A rasterizacao de verdade e exercida ao gerar a pagina, que e quando ela importa.
# ================================================================================================

PNG_SINTETICO = (b"\x89PNG\r\n\x1a\n" + b"nao e um PNG de verdade, e nao precisa ser: "
                 b"o que esta medido aqui e a montagem, nao a imagem")


def test_sem_rasterizador_a_pagina_sai_sem_imagens_e_diz_que_faltam(monkeypatch):
    """A QUEDA E DECLARADA E NAO E ERRO: a tabela por frase e o nucleo e nao depende disto.

    Falhar a geracao quando falta `pypdfium2` deixaria o dono sem a revisao inteira por causa da
    parte de segunda ordem dela. Entao a pagina sai sem as imagens E DIZ, na propria pagina, que
    elas faltam -- aviso silencioso aqui seria pior que imagem nenhuma.

    Motivo esperado, se falhar: alguem fez a ausencia do rasterizador estourar, ou tirou o aviso.
    """
    monkeypatch.setattr(revisao, "_rasterizador", lambda: None)
    paginas, avisos = revisao.paginas_renderizadas(
        mensagens.Catalogo(revisao.INGLES, PT, {"resumo": []}))
    assert paginas == {}
    assert len(avisos) == 1 and "pypdfium2" in avisos[0], avisos
    # E o aviso CHEGA A PAGINA, em vez de morrer na saida do terminal.
    html = revisao.montar_pagina([], {}, len(PT), paginas, avisos)
    assert "pypdfium2" in html and 'class="aviso"' in html


def test_as_paginas_entram_pareadas_por_indice_e_legendadas():
    """O PAREAMENTO E POR INDICE, e a legenda diz qual pagina de quantas.

    Parear a pagina 2 do ingles com a 3 do portugues mostraria ao dono uma comparacao que nao existe.
    O caso afirma a ordem (ingles primeiro, portugues depois, par a par) e a legenda.

    Motivo esperado, se falhar: a montagem passou a intercalar de outro jeito, ou perdeu a legenda.
    """
    paginas = {"vendas": [(PNG_SINTETICO, PNG_SINTETICO), (PNG_SINTETICO, PNG_SINTETICO)]}
    html = revisao.montar_pagina([], {"vendas": (["um"], ["dois"])}, len(PT), paginas, [])
    legendas = re.findall(r'<figcaption>([^<]+)</figcaption>', html)
    assert legendas == ["Inglês — página 1 de 2", "Português — página 1 de 2",
                        "Inglês — página 2 de 2", "Português — página 2 de 2"], legendas
    assert html.count('src="data:image/png;base64,') == 4
    # E NADA DE FORA: imagem embutida e `data:`, nao `http`.
    assert "http" not in html


def test_paginacao_diferente_entre_idiomas_vira_aviso_e_nao_pareamento_errado():
    """CENA PLANTADA: contagem diferente nos dois idiomas tem de APARECER, nao ser escondida.

    A base rende tres paginas num idioma e duas no outro. O lugar vazio fica visivel e o par existe,
    em vez de a terceira pagina inglesa ser comparada com coisa nenhuma em silencio.

    Motivo esperado, se falhar: a montagem passou a truncar pela menor das duas listas, que e como
    uma divergencia de paginacao deixa de ser vista.
    """
    paginas = {"nivel": [(PNG_SINTETICO, PNG_SINTETICO), (PNG_SINTETICO, PNG_SINTETICO),
                         (PNG_SINTETICO, None)]}
    html = revisao.montar_pagina([], {"nivel": (["um"], ["dois"])}, len(PT), paginas,
                                 ["A base `nivel` rendeu 3 pagina(s) em ingles e 2 em portugues."])
    assert html.count('class="vazio"') == 1, "a pagina sem par sumiu em vez de aparecer vazia"
    assert html.count('src="data:image/png;base64,') == 5
    assert 'class="aviso"' in html and "3 pagina(s) em ingles" in html
