"""Trava do CI: reprova teste pulado, suite que encolhe e XML ilegivel.

Chamada pelo passo "Reprovar se algum teste pulou ou se a suite encolheu" de
.github/workflows/testes.yml:

    python scripts/trava_ci.py resultado-dos-testes.xml README.md

A logica vive aqui, e nao dentro do YAML, por um motivo medido: Python escrito em
arquivo de configuracao nao roda por pytest, e um defeito de leitura de numero nessa
parte custou tres auditorias completas. Aqui ela tem tests/test_trava_ci.py.

O piso e a contagem exata da suite, declarada num marcador em comentario HTML do
README.md, que o GitHub nao renderiza. A frase em prosa do README ("mais de 1000 testes
automatizados") nao e lida em nenhuma circunstancia: pedir que um numero sobreviva a
renderizacao de Markdown e competir com ela para sempre.

A regra de leitura e uma so: leitura inequivoca ou reprova. A trava nunca escolhe a
melhor interpretacao, nunca cai para zero e nunca cai para um pedaco do numero.
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable
from pathlib import Path

# Chave com hifen de proposito: a frase em prosa do README diz "testes automatizados"
# com espaco, entao nenhuma funcao deste modulo pode enxergar a frase nem por acidente.
CHAVE = "testes-automatizados"

# Digitos ASCII escritos a mao em vez de \d: em Python, \d sobre str tambem casa digito
# arabe-indico, devanagari e fullwidth, e int() aceita todos eles. Primeiro digito de 1
# a 9 descarta zero a esquerda e descarta o piso 0, que seria uma trava sem dente.
# Usado sempre com fullmatch: o formato vale para a linha inteira, nada em volta.
MARCADOR = re.compile(rf"<!-- {CHAVE}: ([1-9][0-9]*) -->")
EXEMPLO = f"<!-- {CHAVE}: 409 -->"

# Quebra de linha so em CR, LF e CRLF. str.splitlines() quebraria tambem em U+2028,
# U+2029, U+0085, U+000B e U+000C, e um separador desses dentro do numero partiria o
# marcador em duas linhas de aparencia sadia. Aqui ele fica dentro da linha, nao casa o
# formato exato e reprova.
QUEBRA_DE_LINHA = re.compile(r"\r\n|\r|\n")

LIMITE_DO_RESUMO = 120


class Reprovado(Exception):
    """Motivo para o job ficar vermelho."""


def _resumo(linha: str) -> str:
    """A linha como aparece no log do CI, com os caracteres invisiveis a mostra."""
    cortada = linha if len(linha) <= LIMITE_DO_RESUMO else linha[:LIMITE_DO_RESUMO] + "..."
    return ascii(cortada)


def _linhas(texto: str) -> list[str]:
    return QUEBRA_DE_LINHA.split(texto)


def mencoes_ao_marcador(texto: str) -> list[tuple[int, str]]:
    """Linhas, numeradas de 1, que mencionam a chave do marcador.

    Serve para distinguir marcador ausente de marcador quase-certo. Marcador
    quase-certo que o CI ignora em silencio e pior que marcador ausente.
    """
    return [(n, linha) for n, linha in enumerate(_linhas(texto), 1) if CHAVE in linha.casefold()]


def piso_do_texto(texto: str) -> int:
    """A contagem exata do marcador, ou Reprovado se a leitura for ambigua."""
    mencoes = mencoes_ao_marcador(texto)
    if not mencoes:
        raise Reprovado(
            "nao achei o marcador da contagem de testes. Esperado, sozinho numa linha "
            f"inteira: {EXEMPLO}"
        )

    casados = {n: MARCADOR.fullmatch(linha) for n, linha in mencoes}
    quase = [(n, linha) for n, linha in mencoes if casados[n] is None]
    if quase:
        achado = "; ".join(f"linha {n}: {_resumo(linha)}" for n, linha in quase)
        raise Reprovado(
            f"achei o marcador em formato invalido ({achado}). Esperado, sozinho numa "
            f"linha inteira e com digitos ASCII: {EXEMPLO}. Sem separador de milhar, "
            "sem sinal, sem decimal, sem zero a esquerda, sem espaco extra e sem nada "
            "em volta na mesma linha"
        )

    if len(mencoes) > 1:
        linhas = ", ".join(str(n) for n, _ in mencoes)
        raise Reprovado(
            f"achei {len(mencoes)} marcadores (linhas {linhas}) e preciso de exatamente "
            "um. Dois marcadores deixam o piso ambiguo mesmo quando dizem o mesmo numero"
        )

    (unico,) = casados.values()
    return int(unico.group(1))


def piso_do_arquivo(caminho: str | Path) -> int:
    """O piso lido do README no disco, como em producao."""
    try:
        texto = Path(caminho).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as erro:
        # Arquivo ausente, ilegivel ou salvo em outra codificacao: nunca falha aberta.
        raise Reprovado(f"nao consegui ler {caminho}: {erro}") from erro
    return piso_do_texto(texto)


def contagem_do_xml(caminho: str | Path) -> tuple[int, list[str]]:
    """Total de testes coletados e os pulados, do XML do pytest.

    XML ausente, vazio ou malformado reprova: a trava nunca falha aberta.
    """
    try:
        raiz = ET.parse(caminho).getroot()
    except (OSError, ET.ParseError) as erro:
        raise Reprovado(f"nao consegui ler o XML do pytest em {caminho}: {erro}") from erro
    try:
        total = sum(int(suite.get("tests", 0)) for suite in raiz.iter("testsuite"))
    except ValueError as erro:
        raise Reprovado(f"o atributo tests do XML em {caminho} nao e numero: {erro}") from erro
    pulados = [
        f'{caso.get("classname")}::{caso.get("name")}'
        for caso in raiz.iter("testcase")
        if caso.find("skipped") is not None
    ]
    return total, pulados


def conferir(
    caminho_do_xml: str | Path,
    caminho_do_readme: str | Path,
    registrar: Callable[[str], None] = print,
) -> list[str]:
    """Os problemas que reprovam o job. Lista vazia e job verde."""
    try:
        total, pulados = contagem_do_xml(caminho_do_xml)
    except Reprovado as erro:
        # Sem total nao ha o que comparar com o piso, entao o job reprova aqui mesmo.
        return [f"{erro}."]

    registrar(f"{total} testes coletados, {len(pulados)} pulados")
    for nome in pulados:
        registrar(f"  pulado: {nome}")

    problemas = []
    if pulados:
        # Suite mais magra em silencio esconde regressao melhor do que teste vermelho.
        problemas.append(f"{len(pulados)} teste(s) pulado(s) neste runner.")

    try:
        piso = piso_do_arquivo(caminho_do_readme)
    except Reprovado as erro:
        problemas.append(f"{erro}.")
    else:
        if total < piso:
            problemas.append(
                f"{total} testes coletados, {piso - total} menos que os {piso} do marcador em "
                f"{caminho_do_readme}. Arquivo de teste que deixa de ser coletado some em silencio."
            )
        elif total > piso:
            # Suite crescendo nao deve quebrar o CI, mas o log diz a diferenca.
            registrar(
                f"::warning::{total} testes coletados, {total - piso} mais que os {piso} do "
                f"marcador em {caminho_do_readme}. Nao reprova, mas o marcador esta atrasado."
            )
        else:
            registrar(f"Confere com os {piso} testes do marcador em {caminho_do_readme}.")
    return problemas


def main(argv: list[str] | None = None) -> int:
    argumentos = sys.argv[1:] if argv is None else argv
    if len(argumentos) != 2:
        print(f"uso: {Path(__file__).name} <resultado-dos-testes.xml> <README.md>", file=sys.stderr)
        return 2
    problemas = conferir(argumentos[0], argumentos[1])
    if problemas:
        print("Reprovado: " + " ".join(problemas), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
