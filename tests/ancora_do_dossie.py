"""O PACOTE DO SHA DE NASCIMENTO, importavel ao lado do de hoje. O "lado antigo" da grade do dossie.

POR QUE ESTE MODULO EXISTE, e a escolha e contra a alternativa que o molde da PR F usa. A grade de
`tests/test_frases_do_nivel.py` congela cada frase antiga como LITERAL escrito no proprio arquivo de
teste, medido no sha de nascimento. Isso e forte contra a armadilha que a A1 pagou (sintetizar o lado
antigo chamando o render de HOJE, que compara dois caminhos de leitura do mesmo head e passa a vazio),
e e fraco contra outra: quem escreve 224 literais a mao erra um byte em algum, e o byte errado vira a
"frase antiga" contra a qual tudo e conferido. A grade passaria verde sobre o erro.

ENTAO O LADO ANTIGO AQUI E O CODIGO DA ANCORA, EXECUTADO. Nao e o render de hoje -- e o fonte de
`d5180c8`, lido dos BLOBS daquele commit, montado como um pacote proprio e importado ao lado do
pacote de hoje. Ele nao compartilha um unico modulo com a arvore de trabalho: o catalogo que ele le e
o `pt-BR.json` DAQUELE commit, sem nenhuma das chaves que esta PR acrescenta. Comparar o texto que ele
produz com o que a arvore de hoje produz, sobre a MESMA cena sintetica, e a pergunta do aceite --
"o portugues saiu identico?" -- feita diretamente, sem intermediario que possa concordar consigo mesmo.

E ELE NAO SUBSTITUI O GOLDEN, nem o contrario. O golden prende o ARTEFATO INTEIRO (composicao,
ordem, rodape, quebra de linha do PDF) das tres bases que tem dossie; esta grade prende a FRASE DE
CADA SITIO, inclusive a dos sitios que nenhuma base do golden alcanca. O alcance de um e de outro e
medido em `test_frases_do_dossie.py`, e nenhum dos dois autoriza apagar o outro.

COMO O FONTE E LIDO. Por `git ls-tree` mais `git show`, arquivo a arquivo -- nunca por
`git worktree add`: o repositorio e compartilhado com outras worktrees e com outros agentes, e
acrescentar e remover worktree durante a suite mexe num estado que nao e desta suite. Nenhuma
mensagem de erro daqui imprime caminho de checkout: este repositorio e publico, e a regra e descrever
a FORMA e nunca o valor.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

# O sha em que esta PR nasceu. TODO literal congelado desta grade sai do fonte deste commit.
ANCORA = "d5180c8"

# O nome do pacote montado. Ele NAO pode ser `safe_analytics`: os dois pacotes vivem no mesmo
# processo, e um nome igual faria o segundo import devolver o primeiro -- a grade compararia a arvore
# de hoje com ela mesma e passaria a vazio, que e exatamente a armadilha que este modulo evita.
PACOTE = "safe_analytics_da_ancora"

PASTA_NO_REPOSITORIO = "src/safe_analytics"


def _git(*argumentos: str) -> bytes:
    """`git` com o checkout em `cwd=`, nunca em `-C <caminho>`: caminho nao entra em `argv`."""
    lido = subprocess.run(["git", *argumentos], cwd=RAIZ, capture_output=True)
    assert lido.returncode == 0, (
        f"`git {argumentos[0]}` falhou ao ler {ANCORA}. A causa mais provavel e CLONE RASO: no CI, "
        "`fetch-depth: 0` ausente no passo de checkout; localmente, um clone com `--depth`. O "
        "caminho do checkout NAO entra nesta mensagem, de proposito."
    )
    return lido.stdout


@lru_cache(maxsize=1)
def arquivos_da_ancora() -> tuple[str, ...]:
    """Os arquivos `.py` do pacote NAQUELE commit, derivados da arvore do git."""
    saida = _git("ls-tree", "-r", "--name-only", ANCORA, f"{PASTA_NO_REPOSITORIO}/").decode("utf-8")
    achados = tuple(sorted(linha for linha in saida.splitlines() if linha.endswith(".py")))
    assert len(achados) > 40, f"{ANCORA} tem {len(achados)} modulo(s) no pacote: leitura suspeita"
    return achados


@lru_cache(maxsize=1)
def catalogos_da_ancora() -> tuple[str, ...]:
    """Os catalogos NAQUELE commit. O pacote da ancora le o catalogo DELE, e nao o desta PR."""
    saida = _git("ls-tree", "-r", "--name-only", ANCORA, f"{PASTA_NO_REPOSITORIO}/catalogo/").decode("utf-8")
    achados = tuple(sorted(linha for linha in saida.splitlines() if linha.endswith(".json")))
    assert achados, f"{ANCORA} nao tem catalogo nenhum: leitura suspeita"
    return achados


def blob(caminho: str) -> bytes:
    """O conteudo de um arquivo NAQUELE commit."""
    return _git("show", f"{ANCORA}:{caminho}")


@lru_cache(maxsize=1)
def pacote():
    """O pacote da ancora, importado. UMA vez por processo, e nunca removido do disco antes do fim.

    A pasta temporaria fica viva ate o processo acabar de proposito: os modulos ficam importados e
    `inspect.getsource` (que a propria suite usa) continua achando o arquivo. Apaga-la no fim deste
    bloco deixaria modulos importados apontando para arquivo que sumiu.
    """
    destino = Path(tempfile.mkdtemp(prefix="safe-analytics-ancora-"))
    raiz_do_pacote = destino / PACOTE
    for caminho in (*arquivos_da_ancora(), *catalogos_da_ancora()):
        relativo = Path(caminho).relative_to(PASTA_NO_REPOSITORIO)
        alvo = raiz_do_pacote / relativo
        alvo.parent.mkdir(parents=True, exist_ok=True)
        alvo.write_bytes(blob(caminho))
    assert (raiz_do_pacote / "__init__.py").is_file(), "o pacote da ancora saiu sem `__init__.py`"
    if str(destino) not in sys.path:
        sys.path.insert(0, str(destino))
    modulo = importlib.import_module(PACOTE)
    # A PROVA DE QUE SAO DOIS PACOTES, e nao um lido duas vezes: se esta asercao cair, a grade
    # inteira passa a comparar a arvore de hoje com ela mesma -- verde, e sobre nada.
    import safe_analytics as de_hoje
    assert Path(modulo.__file__).parent != Path(de_hoje.__file__).parent, (
        "o pacote da ancora e o de hoje sao o MESMO: a grade compararia este head com ele mesmo"
    )
    return modulo


def modulo(nome: str):
    """Um modulo do pacote da ancora, pelo nome curto (`evidence`, `audit_checks`, `audit`)."""
    pacote()
    return importlib.import_module(f"{PACOTE}.{nome}")


@lru_cache(maxsize=1)
def catalogo_da_ancora() -> dict:
    """As mensagens do `pt-BR.json` DAQUELE commit, para afirmar que ele nao tem chave desta PR."""
    import json
    return json.loads(blob(f"{PASTA_NO_REPOSITORIO}/catalogo/pt-BR.json"))["mensagens"]
