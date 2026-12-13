"""Onde as pastas locais de quem desenvolve sao resolvidas. Nenhum caminho de maquina mora aqui.

Caminho absoluto da maquina de quem desenvolve NAO entra em arquivo versionado: este repositorio vai
a publico, e `scripts/preparar_malhas.py` e `scripts/validar_estudos.py` publicavam sete linhas com a
estrutura de pastas de uma maquina -- duas delas desde a 0.18.0, em `main`.

A pasta vem de ARGUMENTO ou de VARIAVEL DE AMBIENTE, e a ausencia dela e ERRO NOMEADO. Isso e metade
da regra, e a metade que costuma faltar: default que simplesmente some e vira `IndexError` troca um
defeito por outro, e quem rodar o script na primeira vez vai reescrever o default de volta para parar
de ver o traceback. A mensagem diz O QUE passar e DE ONDE o conteudo vem.

UM NOME, declarado aqui, lido do mesmo jeito pelos dois scripts. Dois nomes para a mesma coisa seria
a divida desta serie em outra roupa. Quem tem as pastas em raizes diferentes passa o caminho por
argumento, que e a saida que os dois scripts ja oferecem.
"""

from __future__ import annotations

import os
from pathlib import Path

# A raiz das pastas de dados locais de quem desenvolve. Uma pasta por base ou por estudo dentro dela.
# O nome e citado em `VALIDACAO.md`, que e a documentacao de onde as bases publicas sao conferidas.
VARIAVEL_DA_RAIZ = "SAFE_ANALYTICS_DADOS"


class PastaNaoInformada(Exception):
    """A pasta local nao veio por argumento nem por variavel de ambiente, e isso e dito por extenso."""


def raiz_dos_dados(argumento: str | None = None) -> Path:
    """A raiz das pastas locais: o argumento, se vier; senao a variavel de ambiente.

    Estoura `PastaNaoInformada` com mensagem nomeada quando nenhum dos dois existe. Nunca devolve um
    caminho inventado: caminho padrao e exatamente o que esta funcao existe para tirar do repositorio.
    """
    if argumento:
        return Path(argumento)
    do_ambiente = os.environ.get(VARIAVEL_DA_RAIZ, "").strip()
    if do_ambiente:
        return Path(do_ambiente)
    raise PastaNaoInformada(
        f"informe a pasta por argumento ou defina {VARIAVEL_DA_RAIZ}. "
        f"Ela e a raiz das pastas de dados locais, com uma pasta por base ou por estudo dentro dela; "
        f"este repositorio nao guarda caminho de maquina nenhum."
    )


def dentro_da_raiz(nome: str, argumento: str | None = None, raiz: str | None = None) -> Path:
    """Uma pasta especifica dentro da raiz: o argumento vence, senao `<raiz>/<nome>`."""
    if argumento:
        return Path(argumento)
    return raiz_dos_dados(raiz) / nome
