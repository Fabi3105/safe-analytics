"""Gera a secao do README que diz O QUE SAI EM INGLES, derivada -- nunca escrita a mao.

POR QUE ELA NAO PODE SER ESCRITA A MAO. Ate esta PR, o README afirmava em prosa o que sai e o que nao
sai em ingles, e essa afirmacao e exatamente do tipo que apodrece calada: ela e lida por quem decide
comprar o programa, nada a verifica, e cada entrega do roteiro de idiomas muda o que ela deveria
dizer. A regra do projeto ja diz que o repositorio e publico desde o primeiro commit -- entao essa
frase e uma promessa publica, e promessa publica sem instrumento e a forma mais cara de prosa
envelhecida que este repositorio pode ter.

A FONTE DA DERIVACAO SAO DUAS, e as duas sao necessarias:

  1. `pendentes` do catalogo traduzido, POR SUPERFICIE. E a fonte que o plano do pos-passo 7 prescreve,
     e ela responde "as chaves que esta superficie ja tem em portugues foram traduzidas?".
  2. A gaveta FORA do inventario de texto, POR SUPERFICIE. Ela responde a outra metade: "a superficie
     ja tem chave?". Uma superficie que ainda nao comecou a migrar tem `pendentes` VAZIO -- ela nao tem
     chave nenhuma para faltar --, e so com a fonte (1) o README diria que ela sai em ingles. Medido:
     hoje isso vale para as seis superficies declaradas, e as seis teriam `pendentes` vazio.

E ESSA SEGUNDA FONTE E DIVERGENCIA DECLARADA DO PLANO, com a medida ao lado: o plano diz "uma secao
derivada de `pendentes`", e derivar so de `pendentes` daria uma secao que afirma que tudo sai em
ingles. Esta a razao de o script ler as duas.

O QUE A SECAO *NAO* TRAZ, e a ausencia e escolha: o TAMANHO da divida de cada superficie. Esse numero
existe e esta pinado por igualdade nos arquivos de pinos, mas ele muda a cada PR de superficie -- e
por-lo no README faria toda PR de superficie editar o README, que e o arquivo mais compartilhado do
repositorio. A secao muda so quando uma superficie VIRA pronta, que e uma vez por superficie.

USO:
    python scripts/secao_de_idiomas.py            # imprime a secao derivada
    python scripts/secao_de_idiomas.py --escrever  # grava a secao entre os marcadores do README
    python scripts/secao_de_idiomas.py --conferir  # sai 1 se o README divergir da derivada

POR QUE ELE IMPORTA DE `tests/`: o inventario de texto mora la porque ele e instrumento de prova, e
instrumento de prova nao entra no pacote entregue (`pyproject` empacota so `src/safe_analytics`). Este
script e ferramenta de quem desenvolve, do mesmo lado de `scripts/trava_ci.py`, e por isso ele pode ler
de la. O caminho e DERIVADO da posicao deste arquivo: nenhum caminho de maquina entra aqui.
"""

from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tests"))
sys.path.insert(0, str(RAIZ / "src"))

import inventario_de_texto as inv  # noqa: E402
from safe_analytics import mensagens  # noqa: E402

README = RAIZ / "README.md"

# Os marcadores sao comentario de HTML pelo mesmo motivo do marcador da suite: o GitHub nao os
# renderiza, entao eles nao competem com o texto que a pessoa le.
ABRE = "<!-- inicio da secao derivada de idiomas: gerada por scripts/secao_de_idiomas.py -->"
FECHA = "<!-- fim da secao derivada de idiomas -->"

PRONTO = "resumo"


def _superficies_prontas(traduzido) -> list[str]:
    """As superficies que JA saem no idioma traduzido, em nome publico.

    Hoje e uma so, e ela nao tem arquivo de pinos de proposito: o resumo executivo nao tem divida -- foi
    o que os passos 6 e 7 entregaram --, e arquivo de pinos existe para quem deve.
    """
    if traduzido.pendentes.get(PRONTO, ["nao declarado"]):
        return []
    return ["o **resumo executivo** — o documento de uma página para o gestor —, em PDF e em Word"]


def _superficies_pendentes(traduzido) -> list[tuple[int, str]]:
    """As superficies que ainda NAO saem, por ordem publica: (ordem, nome publico).

    Uma superficie esta pendente se tem chave faltando no catalogo traduzido OU se ainda tem texto de
    leitor em portugues no fonte. As duas pontas: ver o comentario de cabecalho.
    """
    # O UNIVERSO INTEIRO, e nao so o Python: duas superficies (os graficos e parte da tela) so tem
    # arquivo de interface, e contar so o lado Python as faria sumir da lista em silencio -- medido,
    # foi o que aconteceu na primeira versao deste script. Quando a tela nao pode ser parseada, a
    # funcao ABORTA: uma secao de README gerada sem metade do universo e pior que nenhuma.
    impedimento = inv.tela_parseavel()
    if impedimento:
        raise SystemExit(
            f"Nao da para derivar a secao: {impedimento}. Metade das superficies vive nos arquivos da "
            f"interface, e gerar a secao sem eles escreveria no README que elas ja saem em ingles.")
    pendentes = inv.pendentes_derivados(traduzido)
    prosa = inv.prosa_por_arquivo(inv.literais_do_universo())
    achadas: list[tuple[int, str]] = []
    for superficie, modulo in inv.pinos_por_superficie().items():
        no_fonte = sum(prosa.get(arquivo, 0) for arquivo in modulo.ARQUIVOS)
        if pendentes.get(superficie) or no_fonte:
            achadas.append((modulo.ORDEM_PUBLICA, modulo.NOME_PUBLICO))
    return sorted(achadas)


def secao(idioma: str = "en-US") -> str:
    """A secao inteira, com os marcadores, pronta para comparar por igualdade."""
    traduzido = mensagens.CATALOGOS[idioma]
    prontas = _superficies_prontas(traduzido)
    pendentes = _superficies_pendentes(traduzido)
    linhas = [ABRE, ""]
    if prontas:
        linhas.append("**O que sai em inglês hoje:** " + "; ".join(prontas) + ".")
    else:
        linhas.append("**O que sai em inglês hoje:** nada ainda.")
    linhas += ["", "**O que ainda não sai em inglês:**", ""]
    for _, nome in pendentes:
        # So a PRIMEIRA letra sobe. `capitalize()` baixaria o resto e escreveria "power bi".
        linhas.append(f"- {nome[0].upper()}{nome[1:]}.")
    linhas += ["", FECHA]
    return "\n".join(linhas)


def _do_readme() -> str:
    texto = README.read_text(encoding="utf-8")
    if ABRE not in texto or FECHA not in texto:
        return ""
    inicio = texto.index(ABRE)
    fim = texto.index(FECHA) + len(FECHA)
    return texto[inicio:fim]


def main(argumentos: list[str]) -> int:
    derivada = secao()
    if "--escrever" in argumentos:
        texto = README.read_text(encoding="utf-8")
        atual = _do_readme()
        if not atual:
            print("Os marcadores da secao nao estao no README. Ponha-os antes de gravar:")
            print(f"  {ABRE}\n  {FECHA}")
            return 1
        README.write_text(texto.replace(atual, derivada), encoding="utf-8")
        print("Secao de idiomas regravada no README.")
        return 0
    if "--conferir" in argumentos:
        atual = _do_readme()
        if atual == derivada:
            print("A secao de idiomas do README confere com a derivada.")
            return 0
        print("A secao de idiomas do README DIVERGE da derivada. Rode com --escrever.")
        return 1
    print(derivada)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
