"""O que o PDF e o Word do dossie tem de dizer, preso em `blocks()`.

`blocks()` e a unica fonte do conteudo dos dois entregaveis: o PDF desenha a partir dela
(`audit_report.py:294`) e o Word tambem (`:397`). Prender a propriedade nela cobre as duas saidas,
roda em milissegundos e nao precisa de leitor de PDF -- o projeto nao tem `pypdf` e nao ganha
dependencia por causa de teste. Que a lista chega ao arquivo de verdade esta provado pelo teste do
Word mais abaixo, que abre o `.docx` com `zipfile` e le os nos de texto.

Por que estes dois paragrafos, e nao a secao toda: sao os dois lugares onde o conteudo do documento
DEPENDE de uma decisao, e nao so imprime o que recebeu.

  - o paragrafo de diagnostico da secao 9 entra ou nao conforme uma comparacao em
    `audit_report.py:229`. Se a comparacao errar, o paragrafo desaparece inteiro: o auditor perde a
    causa provavel, o tamanho da diferenca e a correcao, e nenhum outro teste nota, porque PDF e
    Word continuam saindo com `%PDF` e `PK` na frente.
  - o paragrafo-sintese do checklist le um dicionario por chave em `audit_report.py:88`. Chave
    errada nao estoura: `.get()` devolve zero, e o documento sai dizendo que nao ha nada a ver.

A propriedade afirmada nao depende da redacao de nenhum rotulo: o titulo do painel, a correcao e o
numero de linhas diferentes saem do PROPRIO dossie, e as quatro contagens do checklist sao contadas
aqui a partir da lista `checklist`, nunca lidas do dicionario que o paragrafo le. Entao renomear
rotulo nao mexe neste arquivo, e e isso que o torna util: ele e o controle positivo da mutacao de
rotulo do passo 4. Sem ele, "trocar o texto do rotulo e nada muda" passaria verde tambem num dossie
sem painel divergente, porque paragrafo ausente antes e depois tambem e "identico".
"""

from __future__ import annotations

import re
import zipfile
from xml.etree import ElementTree

from safe_analytics.audit_report import blocks, num
from test_dossie import criar, servico  # noqa: F401  (fixture)

TEXTO_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"


def _adulterar(service, doc_id: str) -> None:
    """Deixa um painel divergente mexendo no resultado guardado, como o auditor faria para testar."""
    salvo = service.vault.read_json(f"analises/{doc_id}")
    salvo["resultado"]["paineis"]["p_total"]["linhas"] = [[1]]
    service.vault.write_json(f"analises/{doc_id}", salvo)


def _secao_de_reproducao(dossie: dict) -> list[tuple]:
    """A fatia da secao 9 que vai do titulo ate as consultas, onde o diagnostico tem de aparecer."""
    conteudo = blocks(dossie)
    chaves = [bloco[:2] for bloco in conteudo]
    inicio = chaves.index(("h1", "9. Reprodutibilidade e consultas manuais"))
    fim = chaves.index(("h2", "Consultas para reprodução"), inicio)
    assert inicio < fim, "a secao 9 mudou de forma; conferir blocks() antes de mexer neste teste"
    return conteudo[inicio:fim]


def _paragrafos(trecho: list[tuple]) -> list[str]:
    return [bloco[1] for bloco in trecho if bloco[0] == "p"]


def test_diagnostico_de_painel_divergente_entra_no_conteudo(servico):
    """Um paragrafo por painel diagnosticado, com titulo, correcao e tamanho da diferenca."""
    service, fonte = servico
    doc = criar(service, fonte)
    _adulterar(service, doc["id"])
    dossie = service.generate_dossier(doc["id"])

    diagnosticados = [p for p in dossie["reprodutibilidade"]["paineis"] if p.get("diagnostico")]
    assert diagnosticados, "a fixture perdeu o painel diagnosticado e o teste mediria vazio"

    paragrafos = _paragrafos(_secao_de_reproducao(dossie))
    for painel in diagnosticados:
        meus = [texto for texto in paragrafos if painel["titulo"] in texto]
        assert len(meus) == 1, (
            f"o painel {painel['titulo']!r} tem diagnostico no dossie e {len(meus)} paragrafo(s) na "
            "secao 9 do PDF e do Word. Um diagnostico que nao sai no documento tira do auditor a "
            f"causa provavel e a correcao. Paragrafos achados: {paragrafos}"
        )
        diagnostico = painel["diagnostico"]
        assert diagnostico["correcao"] in meus[0], f"o paragrafo nao traz a correcao: {meus[0]!r}"
        assert diagnostico["explicacao"] in meus[0], f"o paragrafo nao traz a explicacao: {meus[0]!r}"
        assert num(diagnostico["linhas_diferentes"]) in meus[0], f"o paragrafo nao traz o tamanho da diferenca: {meus[0]!r}"

    # Nenhum paragrafo sobrando: cada um dos de diagnostico fala de um painel diagnosticado.
    de_diagnostico = [t for t in paragrafos if any(p["titulo"] in t for p in diagnosticados)]
    assert len(de_diagnostico) == len(diagnosticados)


def test_dossie_sem_divergencia_nao_inventa_diagnostico(servico):
    """Controle negativo: sem painel divergente, a secao 9 nao tem paragrafo de painel."""
    service, fonte = servico
    doc = criar(service, fonte)
    dossie = service.generate_dossier(doc["id"])
    assert not [p for p in dossie["reprodutibilidade"]["paineis"] if p.get("diagnostico")]
    titulos = [p["titulo"] for p in dossie["reprodutibilidade"]["paineis"]]
    paragrafos = _paragrafos(_secao_de_reproducao(dossie))
    assert not [t for t in paragrafos if any(titulo in t for titulo in titulos)], paragrafos


def test_paragrafo_do_checklist_confere_com_a_propria_lista(servico):
    """As quatro contagens do paragrafo-sintese, contadas aqui a partir da lista do checklist.

    A ordem vem das chaves do dicionario gravado, so para saber qual numero e qual; os VALORES sao
    contados da lista. Se `audit_report.py:88` passar a indexar por chave errada, o paragrafo sai
    com zeros e isto fica vermelho em vez de sair um documento silenciosamente vazio.
    """
    service, fonte = servico
    doc = criar(service, fonte)
    _adulterar(service, doc["id"])
    dossie = service.generate_dossier(doc["id"])

    # Contado por CODIGO a partir da lista. A ordem vem das chaves do dicionario gravado, so para
    # saber qual numero e qual; contar por rotulo aqui faria este teste quebrar quando a redacao
    # mudasse, medindo redacao em vez de contagem.
    codigos = list(dossie["parecer"]["checklist_codigo"])
    assert len(codigos) == 4, f"o dicionario do checklist mudou de forma: {codigos}"
    esperado = [sum(1 for item in dossie["checklist"] if item["codigo"] == codigo) for codigo in codigos]
    assert sum(esperado) == len(dossie["checklist"]), "ha item de checklist com codigo fora dos quatro"

    sintese = [texto for texto in (b[1] for b in blocks(dossie) if b[0] == "p") if texto.startswith("Checklist:")]
    assert len(sintese) == 1, f"esperava um paragrafo-sintese do checklist, achei {len(sintese)}"
    # A frase traz as quatro contagens E o total, nessa ordem. O total nao e enfeite: sem ele, a
    # frase dizia "19 conformes" num checklist de 20 e nao havia com o que comparar.
    numeros = [int(n) for n in re.findall(r"\d+", sintese[0])]
    assert numeros == [*esperado, len(dossie["checklist"])], (
        f"o paragrafo do checklist diz {numeros} e a lista do dossie tem {esperado} com total "
        f"{len(dossie['checklist'])} (ordem {codigos}). Paragrafo: {sintese[0]!r}"
    )
    assert sum(esperado) == len(dossie["checklist"]), (
        "a soma das quatro contagens impressas nao fecha com o total impresso; se houver item com "
        "valor nao reconhecido, a frase tem de dize-lo, e e isso que test_identidade_total.py cobra"
    )


def test_a_correcao_chega_ao_arquivo_word(servico, tmp_path):
    """Prova de que `blocks()` vira texto no arquivo entregue, e nao so lista em memoria."""
    service, fonte = servico
    doc = criar(service, fonte)
    _adulterar(service, doc["id"])
    dossie = service.generate_dossier(doc["id"])
    correcao = next(p["diagnostico"]["correcao"] for p in dossie["reprodutibilidade"]["paineis"] if p.get("diagnostico"))

    destino = tmp_path / "auditor"
    destino.mkdir()
    service.export_dossier(doc["id"], "docx", str(destino), "dossie")
    with zipfile.ZipFile(destino / "dossie.docx") as pacote:
        arvore = ElementTree.fromstring(pacote.read("word/document.xml"))
    texto = " ".join(no.text or "" for no in arvore.iter(TEXTO_W))
    assert correcao in texto, "a correcao do painel divergente nao saiu no Word entregue ao cliente"
