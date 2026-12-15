"""Protecao de grupos pequenos nas entregas, como fazem IBGE e DataSUS.

Um grupo com 1 a 3 registros pode identificar alguem ("salario medio dos diretores da filial X"). Na
execucao de cada painel agrupado, o tamanho de cada grupo (count(*)) e calculado junto, sem mudar o
resultado nem o hash. Na entrega (PDF, Word, resumo e painel HTML), as linhas de grupos menores que o
minimo escolhido pelo analista tem os numeros ocultados. A tela do analista continua completa.
"""

from __future__ import annotations

import copy

import sqlglot
from sqlglot import exp

from . import formato, mensagens

# A nota que a protecao escreve no limite da leitura. Ela e a UNICA frase deste modulo que chega ao
# cliente, e desde o passo 7 ela mora no catalogo -- ate `81b789b` era f-string em portugues aqui
# dentro, e por isso o resumo de uma analise em outra lingua a imprimiria em portugues no meio do
# texto traduzido. `sigilo.protect_view` entrou no recorte de (P2) junto com ela.
CHAVE_DA_NOTA = "sigilo.nota"

SIZE_COLUMN = "__registros_do_grupo__"
OPTIONS = (0, 3, 5, 10, 20)
HIDDEN = None


def with_group_size(sql: str) -> str | None:
    """A mesma consulta com count(*) por grupo no fim. So para SELECT simples com GROUP BY."""
    try:
        tree = sqlglot.parse_one(sql, dialect="duckdb")
    except Exception:
        return None
    if not isinstance(tree, exp.Select) or not tree.args.get("group") or tree.args.get("distinct"):
        return None
    if any(isinstance(node, exp.Window) for node in tree.find_all(exp.Window)) or tree.find(exp.Union):
        return None
    tree = tree.copy()
    tree.select(exp.alias_(exp.Count(this=exp.Star()), SIZE_COLUMN, quoted=True), copy=False)
    return tree.sql(dialect="duckdb")


def split_sizes(columns: list[str], rows: list) -> tuple[list[str], list, list[int] | None]:
    if not columns or columns[-1] != SIZE_COLUMN:
        return columns, rows, None
    return columns[:-1], [list(row[:-1]) for row in rows], [row[-1] for row in rows]


def suppress(result: dict, minimum: int) -> tuple[dict, int]:
    """Copia do resultado com os numeros dos grupos pequenos ocultados. Rotulos (1a coluna) ficam."""
    sizes = result.get("tamanhos")
    if not minimum or not sizes or result.get("erro"):
        return result, 0
    out = copy.deepcopy(result)
    hidden = 0
    for row, size in zip(out["linhas"], sizes):
        if size is not None and 0 < size < minimum:
            hidden += 1
            for index in range(1, len(row)):
                if isinstance(row[index], (int, float)) and not isinstance(row[index], bool):
                    row[index] = HIDDEN
    out["suprimidas"] = hidden
    return out, hidden


def protect_view(view: dict, minimum: int, idioma: str = formato.IDIOMA_PADRAO) -> dict:
    """Aplica a protecao a todos os paineis de uma copia de exibicao e anota o que foi ocultado.

    `idioma` CHEGA POR PARAMETRO, como em todo o caminho migrado: a nota e texto do cliente, e quem
    sabe o idioma e o servico, que o le uma vez de `doc["idioma"]`. A nota nao e campo gravado -- ela e
    escrita sobre a copia de EXIBICAO --, entao nao ha forma antiga no cofre para preservar: o
    portugues dela e o de `81b789b`, byte a byte, e e o golden que afirma isso.

    OS DOIS NUMEROS NAO AGRUPAM, e isso reproduz a forma antiga (`{minimum}` e `{total}`, sem
    `formato`): agrupar mudaria `1000` para `1.000` numa nota entregue. Em ingles eles agrupam, pela
    convencao do idioma -- a decisao do dono de 2026-12-15 passa por `Convencao.agrupa_sempre`, dentro
    de `formato`, sem este sitio escolher nada.
    """
    if not minimum:
        return view
    results = (view.get("resultado") or {}).get("paineis") or {}
    total = 0
    protected = {}
    for panel_id, result in results.items():
        protected[panel_id], hidden = suppress(result, minimum)
        total += hidden
    view = {**view, "resultado": {**view["resultado"], "paineis": protected}}
    note = mensagens.render(mensagens.especificacao(
        CHAVE_DA_NOTA,
        num_minimo=mensagens.numero(minimum, 0, milhar=False),
        num_total=mensagens.numero(total, 0, milhar=False),
        n_total=total), idioma)
    view["sigilo"] = {"minimo": minimum, "ocultadas": total, "nota": note}
    if view.get("negocio"):
        # Vai para os limites da leitura, que aparecem no relatorio, no resumo e no painel exportado.
        view["negocio"] = {**view["negocio"], "limites": [*(view["negocio"].get("limites") or []), note]}
    return view
