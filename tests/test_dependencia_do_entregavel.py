"""Versao que o ENTREGAVEL imprime nao flutua: a lista sai do produto, nao da minha memoria.

O QUE ACONTECEU. O dossie entregue ao cliente imprime uma linha "Ambiente: Safe Analytics x, Python
y, DuckDB z, SciPy w, NumPy v.". Tres dessas cinco sao versoes de pacote, e nenhuma das tres estava
presa: `duckdb` e `scipy` tinham faixa aberta dentro do major e `numpy` nao estava declarado em lugar
nenhum -- chegava so como transitiva. O CI instala com `pip install -e ".[dev]"`, sem lock e sem
constraints, entao cada execucao resolvia de novo. Em 28/12 o `numpy` resolveu 2.6.0 contra os 2.5.5
gravados no golden e a `main` ficou vermelha sem ninguem ter tocado na arvore.

POR QUE PRENDER, e nao so aceitar que a linha varie. A linha de ambiente DEVE variar quando o
ambiente varia -- e para isso que ela existe, e e por isso que ela tambem entra na particao por forma
do golden (veja `test_golden_documentos`). Mas numero que sai dentro do documento do cliente tem de
REPRODUZIR: dois dossies da mesma base e da mesma versao do programa nao podem discordar porque um
foi gerado numa terca e o outro numa quinta. Prender a versao e o que torna a linha uma informacao de
auditoria em vez de um registro do acaso do dia.

A LISTA NAO E ESCRITA AQUI. Ela e derivada do proprio produto: o teste le o dicionario `ambiente` de
`evidence` -- o mesmo que `audit_report` imprime -- e cobra pino de cada versao de pacote que achar
la. Entrada nova no dicionario reprova no commit em que entrar, sem ninguem precisar lembrar de vir
aqui. Lista a mao foi exatamente o que deixou o `numpy` de fora: ele era o unico dos tres que nem
declarado estava.
"""

from __future__ import annotations

import ast
import tomllib
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
FONTE_DA_EVIDENCIA = RAIZ / "src" / "safe_analytics" / "evidence.py"

# As entradas do dicionario `ambiente` que NAO sao versao de pacote, declaradas com motivo. Elas nao
# ganham pino porque nao ha o que prender no `pyproject.toml`.
NAO_E_PACOTE = {
    "safe_analytics":
        "A versao do proprio programa, que vem de `__init__.__version__` e e presa pelo repositorio, "
        "nao pelo resolvedor de dependencia.",
    "python":
        "A versao do INTERPRETADOR, que vem do runner e nenhum pino de pacote alcanca. E precisamente "
        "por causa dela que prender os tres pacotes NAO basta e a linha de ambiente tambem precisa "
        "entrar na particao por forma do golden: um patch de Python no runner devolveria o vermelho "
        "com os tres pacotes presos.",
}

# Modulo importado -> nome da distribuicao no `pyproject.toml`, quando os dois diferem. Vazio hoje, e
# existe para que um modulo cujo nome de pacote seja outro (o caso de `python-docx`/`docx`, por
# exemplo) tenha onde ser dito em vez de fazer o teste reprovar sem explicacao.
DISTRIBUICAO_DO_MODULO: dict[str, str] = {}


def _ambiente_do_produto() -> dict[str, str]:
    """As entradas de `ambiente` como (chave -> expressao), lidas do fonte sem executar nada."""
    arvore = ast.parse(FONTE_DA_EVIDENCIA.read_text(encoding="utf-8"))
    for no in ast.walk(arvore):
        if isinstance(no, ast.Dict):
            for chave, valor in zip(no.keys, no.values):
                if isinstance(chave, ast.Constant) and chave.value == "ambiente" and isinstance(valor, ast.Dict):
                    return {
                        k.value: ast.unparse(v)
                        for k, v in zip(valor.keys, valor.values)
                        if isinstance(k, ast.Constant)
                    }
    raise AssertionError("o dicionario `ambiente` sumiu de `evidence`: era ele que a linha do dossie imprimia")


def _apelidos_importados() -> dict[str, str]:
    """Apelido -> modulo real, para resolver `np.__version__` ate `numpy`."""
    arvore = ast.parse(FONTE_DA_EVIDENCIA.read_text(encoding="utf-8"))
    apelidos = {}
    for no in ast.walk(arvore):
        if isinstance(no, ast.Import):
            for nome in no.names:
                apelidos[nome.asname or nome.name] = nome.name.split(".")[0]
    return apelidos


def _pacotes_impressos() -> dict[str, str]:
    """Chave do ambiente -> nome da distribuicao, para toda entrada que seja versao de pacote."""
    apelidos = _apelidos_importados()
    pacotes = {}
    for chave, expressao in _ambiente_do_produto().items():
        if expressao.endswith(".__version__"):
            apelido = expressao[: -len(".__version__")]
            modulo = apelidos.get(apelido, apelido)
            pacotes[chave] = DISTRIBUICAO_DO_MODULO.get(modulo, modulo)
    return pacotes


def _dependencias_declaradas() -> dict[str, str]:
    """Nome da distribuicao -> especificador, como esta no `pyproject.toml`."""
    with (RAIZ / "pyproject.toml").open("rb") as arquivo:
        cru = tomllib.load(arquivo)["project"]["dependencies"]
    declaradas = {}
    for item in cru:
        nome = item
        for separador in ("==", ">=", "<=", "~=", ">", "<", "!="):
            if separador in nome:
                nome = nome.split(separador)[0]
                break
        declaradas[nome.strip()] = item
    return declaradas


def test_toda_entrada_do_ambiente_e_pacote_presente_ou_esta_declarada_como_nao_pacote():
    """A PARTICAO TOTAL sobre a linha de ambiente: cada entrada e pino, ou e motivo escrito."""
    pacotes = _pacotes_impressos()
    sem_gaveta = sorted(set(_ambiente_do_produto()) - set(pacotes) - set(NAO_E_PACOTE))
    assert not sem_gaveta, (
        f"entrada(s) do dicionario `ambiente` sem gaveta: {sem_gaveta}. Ou e versao de pacote -- e ai "
        "precisa de pino exato no pyproject --, ou entra em NAO_E_PACOTE com o motivo escrito."
    )


def test_toda_versao_de_pacote_que_o_dossie_imprime_esta_presa_em_versao_exata():
    """O ACEITE desta metade: o que sai impresso no documento do cliente nao se resolve no dia.

    Nao basta estar declarado: `duckdb>=1.5,<2` ESTAVA declarado e flutuou dentro do major do mesmo
    jeito. O que o caso cobra e pino exato.
    """
    declaradas = _dependencias_declaradas()
    problemas = []
    for chave, distribuicao in sorted(_pacotes_impressos().items()):
        especificador = declaradas.get(distribuicao)
        if especificador is None:
            problemas.append(f"{chave} ({distribuicao}) nao esta declarado no pyproject -- chega so como transitiva")
        elif "==" not in especificador:
            problemas.append(f"{chave} ({distribuicao}) esta como {especificador!r}, que flutua")
    assert not problemas, (
        "versao impressa no dossie sem pino exato: " + "; ".join(problemas)
        + ". O dossie imprime esse numero para o cliente; resolvido no dia, ele nao reproduz."
    )


def test_a_versao_presa_e_a_que_esta_instalada_no_ambiente_que_roda_a_suite():
    """O pino e a realidade concordam -- senao o golden grava uma coisa e o pyproject promete outra.

    Este caso e o que liga o pino ao corpo de golden ja gravado. Se alguem subir um pino sem regravar
    a linha de ambiente dos seis dossies, o golden reprova; se subir o ambiente sem mexer no pino,
    este caso reprova primeiro e diz qual dos dois saiu de lugar.
    """
    import importlib

    declaradas = _dependencias_declaradas()
    divergentes = []
    for chave, distribuicao in sorted(_pacotes_impressos().items()):
        presa = declaradas[distribuicao].split("==")[1]
        modulo = importlib.import_module(distribuicao)
        if modulo.__version__ != presa:
            divergentes.append(f"{distribuicao}: pyproject preso em {presa}, instalado {modulo.__version__}")
    assert not divergentes, (
        "pino e instalacao discordam: " + "; ".join(divergentes)
        + ". O numero que o dossie imprime sai da INSTALACAO, entao e ela que o golden grava."
    )


def test_a_derivacao_enxerga_entrada_nova_no_ambiente(tmp_path, monkeypatch):
    """CONTROLE POSITIVO: a varredura reage a uma entrada que ninguem veio declarar aqui.

    Sem isto, a derivacao poderia estar devolvendo exatamente as tres de hoje por acidente -- e uma
    quarta versao impressa no documento entraria calada, que e como o `numpy` entrou.
    """
    falso = tmp_path / "evidence.py"
    falso.write_text(
        "import duckdb\n"
        "import pyarrow as pa\n"
        "def monta():\n"
        '    return {"ambiente": {"duckdb": duckdb.__version__, "arrow": pa.__version__}}\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(__import__(__name__), "FONTE_DA_EVIDENCIA", falso)
    pacotes = _pacotes_impressos()
    assert pacotes == {"duckdb": "duckdb", "arrow": "pyarrow"}, (
        f"a derivacao nao resolveu a entrada nova nem o apelido do import: {pacotes}"
    )


def test_todo_motivo_de_nao_pacote_esta_escrito():
    curtos = sorted(chave for chave, motivo in NAO_E_PACOTE.items() if len(motivo) < 80)
    assert not curtos, f"motivo curto demais em {curtos}"
