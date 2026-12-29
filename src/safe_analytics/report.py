"""Relatorios PDF e Word, com identidade visual e anexo de verificacao."""

from __future__ import annotations

import base64
import colorsys
import io
import os
import re
import tempfile
import textwrap
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

os.environ.setdefault("MPLCONFIGDIR", tempfile.mkdtemp(prefix="safe-analytics-mpl-"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image as RLImage
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import formato
from . import mensagens
from . import nivel as modulo_nivel
from . import sigilo
from .mensagens import t
from .acompanhamento import change, target_status, target_text, value_of
from .analysis import chart_series, clean_visual, donut_slices, is_number, resolve_chart
from .brand import CYAN, NAME, NAVY, mark_png

DONUT_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]

# O tema PADRAO. `titulo` e `rodape` vem do catalogo: sao o texto que o produto escreve quando o dono
# nao escreveu o seu. Tema EDITADO pelo dono e autoral e fica fora do catalogo, sempre -- o que ele
# escreveu nao se traduz.
#
# O tema e GRAVADO no cofre (`vault["tema"]`), entao o padrao e resolvido em portugues aqui e so o
# que o documento imprime passa pelo idioma da analise: trocar o conteudo gravado do tema por chave
# faria o tema de um cliente mudar de texto quando o idioma mudasse, e tema e identidade dele.
DEFAULT_THEME = {
    "empresa": "", "titulo": t("resumo.tema.titulo"), "autor": "", "rodape": t("resumo.tema.rodape"),
    "cor_primaria": "#1c5cab", "cor_secundaria": "#52514e", "logo": None, "modelo_docx": None,
}
# O PREFIXO DAS CHAVES DO TEMA. O padrao de `DEFAULT_THEME` sai delas, e e a IGUALDADE com elas que
# decide, na leitura, se o valor gravado e o padrao (e entao resolve pelo idioma) ou e autoral.
CHAVE_DO_TEMA = "resumo.tema."


def _texto_do_tema(theme: dict, campo: str, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """O titulo ou o rodape do tema, resolvido pelo idioma SO quando o valor gravado e o padrao.

    A DECISAO DO DONO, de 2026-12-15: tema editado e AUTORAL e sai byte a byte como esta gravado --
    resolver o titulo de um cliente pelo idioma da analise mudaria a identidade dele. O padrao, nao:
    ele nasce do catalogo (`DEFAULT_THEME`), e depois da primeira edicao de QUALQUER campo do tema o
    portugues padrao fica persistido em `vault["tema"]`. Entao a comparacao e com o padrao PORTUGUES,
    e nao com o padrao do idioma de saida: o que esta gravado foi gravado em portugues.

    ESTA LEITURA NAO GRAVA NADA. `vault["tema"]` nao e tocado, e `save_theme` nao muda -- quem afirma
    isso lendo o cofre antes e depois da geracao e
    `tests/test_texto_de_painel_por_idioma.py`, nos dois ramos.
    """
    gravado = theme.get(campo) or ""
    if gravado == t(f"{CHAVE_DO_TEMA}{campo}", formato.IDIOMA_PADRAO):
        return t(f"{CHAVE_DO_TEMA}{campo}", idioma)
    return gravado


# O MESMO `_texto_do_tema`, com nome publico, para quem precisa dele FORA deste modulo.
#
# Quem precisa: `service.export_dossier`, que ate `d5180c8` passava `theme["rodape"]` CRU ao dossie,
# enquanto o relatorio ja resolvia o padrao pelo idioma desde a PR D. Com o valor cru, o rodape do
# dossie de uma analise em outra lingua sairia em portugues enquanto o do relatorio da MESMA analise
# sairia traduzido -- dois rodapes discordando sobre o mesmo tema.
#
# UM ALIAS E NAO UMA SEGUNDA IMPLEMENTACAO, e e esse o ponto: a regra ("padrao resolve por idioma,
# editado sai byte a byte") e decisao do dono de 2026-12-15 e tem prova propria em
# `tests/test_texto_de_painel_por_idioma.py`. Reescreve-la em `audit_report.py` seria a segunda copia
# da mesma regra, e copia diverge -- a licao que esta serie ja pagou tres vezes.
texto_do_tema = _texto_do_tema

MAX_TABLE_ROWS = 15
MAX_CONCLUSIONS = 5
MAX_INVESTIGATIONS = 20
PERCENT_COLUMN = re.compile(r"(^|_)(percentual|pct)$")
SPECIAL_CHARTS = {"dispersao", "calor", "caixa", "pareto", "cascata", "degrau", "referencia", "mosaico", "mapa", "funil"}


def _luminance(hex_color: str) -> float:
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def readable_on_white(hex_color: str) -> str:
    """Escurece a cor ate atingir contraste 4,5:1 sobre branco."""
    red, green, blue = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    hue, light, sat = colorsys.rgb_to_hls(red, green, blue)
    current = hex_color
    while 1.05 / (_luminance(current) + 0.05) < 4.5 and light > 0:
        light = max(0, light - 0.02)
        current = "#" + "".join(f"{round(c * 255):02x}" for c in colorsys.hls_to_rgb(hue, light, sat))
    return current


def palette_from_image(raw: bytes) -> dict:
    """Extrai as cores da referencia visual enviada pelo usuario."""
    Image.MAX_IMAGE_PIXELS = 40_000_000
    image = Image.open(io.BytesIO(raw)).convert("RGBA")
    image.thumbnail((200, 200))
    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    flat = Image.alpha_composite(background, image).convert("RGB")
    quantized = flat.quantize(colors=12)
    palette = quantized.getpalette()
    ranked = []
    for count, index in quantized.getcolors() or []:
        red, green, blue = palette[index * 3:index * 3 + 3]
        hue, light, sat = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
        if 0.08 < light < 0.92:
            ranked.append((count * (0.25 + sat), hue, f"#{red:02x}{green:02x}{blue:02x}"))
    ranked.sort(reverse=True)
    if not ranked:
        return {"cor_primaria": DEFAULT_THEME["cor_primaria"], "cor_secundaria": DEFAULT_THEME["cor_secundaria"]}
    primary = ranked[0]
    secondary = next((r for r in ranked[1:] if min(abs(r[1] - primary[1]), 1 - abs(r[1] - primary[1])) > 0.08), None)
    return {
        "cor_primaria": readable_on_white(primary[2]),
        "cor_secundaria": readable_on_white(secondary[2]) if secondary else DEFAULT_THEME["cor_secundaria"],
    }


def _fmt(value, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """Um valor de celula em texto. `idioma` chega por parametro, como em todo o caminho.

    `Sim`/`Não` continuam literais e estao DECLARADOS em `tests/test_catalogo_do_resumo.py`: medido,
    nenhum booleano chega a celula no resumo das quatro bases do golden, e celula de tabela e
    superficie do relatorio completo, que sai no passo 8.
    """
    if value is None:
        return "-"
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    if isinstance(value, int):
        return formato.inteiro(value, idioma=idioma)
    if isinstance(value, float):
        return formato.numero(value, 2, idioma=idioma)
    return str(value)


def _with_unit(value, visual: dict | None, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """Valor com a unidade: R$ 13.449.529,68, 97.905 pedidos, 6,8%.

    O PREFIXO e o SUFIXO sao texto de PAINEL GRAVADO (`visual`), declarado fora do recorte do passo 6.
    O que este sitio controla e o NUMERO, e ele sai pelo idioma.
    """
    visual = visual or {}
    text = _fmt(value, idioma)
    if value is None:
        return text
    suffix = visual.get("sufixo") or ""
    prefix = f"{visual['prefixo']} " if visual.get("prefixo") else ""
    return f"{prefix}{text}{'%' if suffix == '%' else f' {suffix}' if suffix else ''}"


MIN_GROUP = 30


def _value_cell(result: dict, visual: dict | None, idioma: str = formato.IDIOMA_PADRAO) -> str:
    text = _with_unit(value_of(result), visual, idioma)
    margin = value_of(result, "margem")
    if margin is not None:
        suffix = "%" if (visual or {}).get("sufixo") == "%" else ""
        text += f" ± {_fmt(float(margin), idioma)}{suffix}"
    return text


def _change_cell(result: dict, visual: dict | None, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """Meses recentes contra o periodo de referencia, com o sentido do que e melhor."""
    visual = visual or {}
    percent = visual.get("sufixo") == "%"
    moved = change(value_of(result, "anterior"), value_of(result, "recente"), percent)
    if moved is None or not visual.get("comparacao"):
        return "-"
    better = visual.get("melhor", "maior")
    if abs(moved) < 0.05:
        sentido = "estavel"
    else:
        sentido = "melhorou" if (moved > 0) == (better == "maior") else "piorou"
    # `milhar=False` porque a forma de 27d43df era `f"{moved:+.1f}"`, SEM agrupamento, e `moved` e
    # variacao relativa em % sem teto: um indicador que vai de 2 para 300 da +14900,0%. Com
    # agrupamento, a coluna "Meses recentes" do relatorio entregue passava a imprimir `+14.900,0%`.
    # Medido pela auditoria no .docx E no PDF, pelo caminho padrao de uma base de vendas.
    #
    # O sinal vem do texto ja formatado: `moved` pode ser -0.0, e `+` escrito a mao produziria
    # "+-0,0" -- a forma antiga nunca produzia isso.
    movimento = formato.numero(moved, 1, milhar=False, idioma=idioma)
    # O sinal vem antes de a unidade entrar: `+` escrito aqui e simbolo, nao texto.
    com_sinal = movimento if movimento.startswith("-") else f"+{movimento}"
    variacao = t("resumo.variacao.pontos_percentuais" if percent else "resumo.variacao.percentual",
                 idioma, num_quantidade=com_sinal)
    # `dado_comparacao` e a JANELA GRAVADA do painel (`visual["comparacao"]`, montada por
    # `indicadores.windows`): texto de painel, que esta declarado fora do recorte deste passo.
    return t("resumo.variacao.celula", idioma, msg_variacao=variacao, cod_sentido=sentido,
             dado_comparacao=visual["comparacao"])


def _target_cell(result: dict, visual: dict | None, target: dict | None) -> str:
    status = target_status(value_of(result), target)
    return f"{status['texto']} ({target_text(target, visual)})" if status else "-"


def _indicator_rows(panels: list[dict], results: dict, keep, targets: dict | None = None,
                    idioma: str = formato.IDIOMA_PADRAO) -> list[list[str]]:
    return [[p["titulo"], _value_cell(results[p["id"]], p.get("visual"), idioma), _change_cell(results[p["id"]], p.get("visual"), idioma),
             _target_cell(results[p["id"]], p.get("visual"), (targets or {}).get(p["id"])), (p.get("visual") or {}).get("legenda", "")]
            for p in panels if p["tipo"] == "indicador" and results.get(p["id"], {}).get("linhas") and keep(p)]


def small_groups(result: dict, panel: dict | None = None) -> int:
    """Grupos com menos de 30 registros, quando o painel mostra a contagem ao lado da medida."""
    columns = result.get("colunas") or []
    if "registros" not in columns or (clean_visual((panel or {}).get("visual")).get("y") == "registros"):
        return 0
    index = columns.index("registros")
    return sum(1 for row in result.get("linhas") or [] if is_number(row[index]) and row[index] < MIN_GROUP)


def small_note(count: int, idioma: str = formato.IDIOMA_PADRAO) -> str:
    """O aviso de grupos pequenos. O plural vem do catalogo, e nao de um ternario aqui.

    `num_quantidade` e `num_minimo` saem com `str()` e NAO por `formato.inteiro`: a forma de 5754e46
    era `f"{count} ..."`, sem agrupamento de milhar, e passar por `formato` mudaria `1000` para
    `1.000` num aviso entregue.

    A CONDICAO DE SAIDA MUDOU NO PASSO 7, porque a antiga ja venceu: ela dizia "o lote que decide os
    `(s)` e o `grupo tem`/`grupos têm`", e esse lote FOI decidido em 2026-12-15 -- as duas formas
    ficam. O que sobra e outra coisa: `str()` nao agrupa em idioma nenhum, entao a convencao de
    `en-US` (`Convencao.agrupa_sempre`) NAO alcanca este argumento, porque ele nao passa por
    `formato`. Isso e furo de SAIDA EM INGLES, declarado com contagem em
    `tests/test_catalogo_do_resumo.py::ARGUMENTOS_VIVOS_COM_STR` (onze argumentos, todos em
    `report.py`), e sai na PR C, onde existe resumo em ingles para medir o efeito. O conserto de cada
    um sera `formato.numero(n, 0, milhar=False, idioma=idioma)`, que em portugues escreve exatamente
    este texto.
    """
    if not count:
        return ""
    return t("resumo.grupos_pequenos.aviso", idioma, num_quantidade=str(count), n_total=count,
             num_minimo=str(MIN_GROUP))


# As chaves do cabecalho da tabela de indicadores, na ordem das colunas. O texto vem do catalogo;
# `INDICATOR_WIDTHS` continua ao lado porque largura de coluna nao e texto.
CHAVES_DO_CABECALHO = ("resumo.indicadores.cabecalho.indicador", "resumo.indicadores.cabecalho.valor",
                       "resumo.indicadores.cabecalho.meses_recentes", "resumo.indicadores.cabecalho.meta",
                       "resumo.indicadores.cabecalho.o_que_mede")


def indicator_head(idioma: str = formato.IDIOMA_PADRAO) -> list[str]:
    """O cabecalho da tabela de indicadores no idioma pedido."""
    return [t(chave, idioma) for chave in CHAVES_DO_CABECALHO]
INDICATOR_WIDTHS = [3.6, 2.9, 3.7, 2.8, 4.0]


def _compact(value: float) -> str:
    size = abs(value)
    for limit, suffix in ((1e9, " bi"), (1e6, " mi"), (1e3, " mil")):
        if size >= limit:
            return formato.numero(value / limit, 1, milhar=False, minimo=0) + suffix
    return formato.numero(value, 2, milhar=False, minimo=0)


def fatia_da_rosca(parte: float) -> str:
    """O percentual escrito dentro da fatia da rosca: `42,3%`.

    Chamada pelo `autopct` do matplotlib, que entrega a parte JA em pontos percentuais. Antes era
    `autopct="%1.1f%%"` seguido de uma troca de ponto por virgula no texto pronto; a forma de agora
    da o mesmo texto e passa pelo modulo de formato. Tem caso proprio em
    `tests/test_formato.py` porque o texto e DESENHADO dentro do PNG e nenhum golden o le.
    """
    return formato.numero(parte, 1, milhar=False) + "%"


SERIES_NAMES = {"realizado": "Realizado", "projecao": "Projeção", "minimo": "Mínimo provável", "maximo": "Máximo provável", "valor": "Valor", "tendencia": "Tendência", "esperado": "Esperado"}


def _lines(panel: dict, result: dict, color: str) -> bytes:
    """Varias medidas no mesmo eixo, como realizado e projecao. A projecao fica tracejada."""
    columns = result["colunas"]
    names = [name for name in clean_visual(panel.get("visual"))["series"] if name in columns]
    labels = [str(row[0]) for row in result["linhas"]]
    figure, axis = plt.subplots(figsize=(7.2, 3.1), dpi=170)
    positions = list(range(len(labels)))
    for number, name in enumerate(names):
        index = columns.index(name)
        values = [float(row[index]) if is_number(row[index]) else float("nan") for row in result["linhas"]]
        style = {"color": color, "linewidth": 1.8} if number == 0 else {"color": color, "linewidth": 1.6, "linestyle": "--"} if number == 1 else {"color": "#898781", "linewidth": 1, "linestyle": ":"}
        axis.plot(positions, values, label=SERIES_NAMES.get(name, name), **style)
    step = max(1, len(labels) // 10)
    axis.set_xticks(range(0, len(labels), step), labels[::step], rotation=35, ha="right", fontsize=7)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.grid(axis="y", color="#e1e0d9", linewidth=0.6)
    axis.set_axisbelow(True)
    axis.tick_params(colors="#52514e", labelsize=7, length=0)
    axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number)))
    axis.set_ylim(bottom=0)
    axis.legend(frameon=False, fontsize=7, loc="lower left")
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    plt.close(figure)
    return buffer.getvalue()


def _short(text: str, size: int) -> str:
    """Corta rotulos longos com reticencias, para o leitor saber que o nome continua."""
    return text if len(text) <= size else text[: size - 1].rstrip() + "…"


def _png(figure) -> bytes:
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    plt.close(figure)
    return buffer.getvalue()


def _clean_axis(axis, grid: str = "y") -> None:
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color("#c3c2b7")
    if grid:
        axis.grid(axis=grid, color="#e1e0d9", linewidth=0.6)
    axis.set_axisbelow(True)
    axis.tick_params(colors="#52514e", labelsize=7, length=0)


def _category_ticks(axis, labels: list[str]) -> None:
    if len(labels) <= 6:
        axis.set_xticks(range(len(labels)), [textwrap.fill(_short(item, 40), 16) for item in labels], fontsize=7)
    else:
        axis.set_xticks(range(len(labels)), [_short(item, 20) for item in labels], rotation=30, ha="right", fontsize=7)


def _squarify(values: list[float], x: float, y: float, width: float, height: float) -> list[tuple[float, float, float, float]]:
    """Mosaico em retangulos quase quadrados (algoritmo squarified), na ordem dos valores."""
    total = sum(values)
    scaled = [value * width * height / total for value in values]
    boxes, row = [], []

    def worst(items: list[float], side: float) -> float:
        s = sum(items)
        return max(max(side * side * item / (s * s), s * s / (side * side * item)) for item in items)

    def place(items: list[float], x: float, y: float, width: float, height: float):
        s = sum(items)
        if width >= height:
            column = s / height
            offset = y
            for item in items:
                boxes.append((x, offset, column, item / column))
                offset += item / column
            return x + column, y, width - column, height
        line = s / width
        offset = x
        for item in items:
            boxes.append((offset, y, item / line, line))
            offset += item / line
        return x, y + line, width, height - line

    for value in scaled:
        side = min(width, height)
        if not row or worst(row + [value], side) <= worst(row, side):
            row.append(value)
            continue
        x, y, width, height = place(row, x, y, width, height)
        row = [value]
    if row:
        place(row, x, y, width, height)
    return boxes


def waterfall_floor(rows: list, step: int) -> float | None:
    """Na cascata importam as diferencas. Se elas sao pequenas perto dos totais, o eixo comeca perto do menor nivel."""
    levels, running = [], 0.0
    for row in rows:
        value = float(row[1]) if is_number(row[1]) else 0.0
        running = value if row[step] == "total" else running + value
        levels.append(running)
    low, high = min(levels), max(levels)
    if low <= 0 or high - low >= 0.5 * high:
        return None
    return max(0.0, low - (high - low) * 0.4)


def _special(kind: str, panel: dict, result: dict, color: str) -> bytes | None:
    """Graficos das analises avancadas, com o mesmo desenho da tela."""
    columns, rows = result["colunas"], result["linhas"]
    text = lambda value: _fmt(value) if is_number(value) else str(value)
    figure, axis = plt.subplots(figsize=(7.2, 3.1), dpi=170)
    if kind == "dispersao":
        points = [(row[0], row[1]) for row in rows if is_number(row[0]) and is_number(row[1])]
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        axis.scatter(xs, ys, s=5, color=color, alpha=0.4, linewidths=0)
        if len(set(xs)) > 1:
            mean_x, mean_y = sum(xs) / len(xs), sum(ys) / len(ys)
            slope = sum((a - mean_x) * (b - mean_y) for a, b in points) / sum((a - mean_x) ** 2 for a in xs)
            low, high = min(xs), max(xs)
            axis.plot([low, high], [mean_y + slope * (low - mean_x), mean_y + slope * (high - mean_x)], color="#1b1b1b", linewidth=1, linestyle="--")
        axis.set_xlabel(_short(columns[0], 60), fontsize=7, color="#52514e")
        axis.set_ylabel(_short(columns[1], 40), fontsize=7, color="#52514e")
        axis.xaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number)))
        axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number)))
        _clean_axis(axis, "both")
        return _png(figure)
    if kind == "calor":
        from matplotlib.colors import LinearSegmentedColormap
        ys = list(dict.fromkeys(row[0] for row in rows))
        xs = list(dict.fromkeys(row[1] for row in rows))
        grid = [[float("nan")] * len(xs) for _ in ys]
        for row in rows:
            if is_number(row[2]):
                grid[ys.index(row[0])][xs.index(row[1])] = float(row[2])
        values = [row[2] for row in rows if is_number(row[2])]
        low, high = min(values), max(values)
        if low < 0 < high:
            limit = max(abs(low), abs(high))
            cmap, low, high = LinearSegmentedColormap.from_list("div", ["#2f6db5", "#f2f1ec", "#c4472f"]), -limit, limit
        else:
            cmap = LinearSegmentedColormap.from_list("seq", ["#eef3f9", color])
        figure.set_size_inches(7.2, max(2.4, min(6.5, 0.9 + 0.26 * len(ys))))
        image = axis.imshow(grid, cmap=cmap, vmin=low, vmax=high, aspect="auto")
        axis.set_yticks(range(len(ys)), [_short(text(item), 28) for item in ys], fontsize=7)
        axis.set_xticks(range(len(xs)), [_short(text(item), 18) for item in xs], fontsize=7, rotation=30 if len(xs) > 6 else 0, ha="right" if len(xs) > 6 else "center")
        if len(ys) * len(xs) <= 120:
            for i, line in enumerate(grid):
                for j, value in enumerate(line):
                    if value == value:
                        axis.text(j, i, _compact(value), ha="center", va="center", fontsize=6, color="#1b1b1b")
        bar = figure.colorbar(image, ax=axis, fraction=0.03, pad=0.02)
        bar.ax.tick_params(labelsize=6, colors="#52514e")
        for side in axis.spines.values():
            side.set_visible(False)
        axis.tick_params(length=0, colors="#52514e")
        return _png(figure)
    if kind == "caixa":
        index = {name: columns.index(name) for name in ("p5", "q1", "mediana", "q3", "p95")}
        valid = [row for row in rows if all(is_number(row[i]) for i in index.values())][:25]
        stats = [{"label": _short(text(row[0]), 20), "whislo": row[index["p5"]], "q1": row[index["q1"]], "med": row[index["mediana"]], "q3": row[index["q3"]],
                  "whishi": row[index["p95"]], "fliers": []} for row in valid]
        axis.bxp(stats, showfliers=False, patch_artist=True, widths=0.5,
                 boxprops={"facecolor": "#f3f3f1", "edgecolor": color, "linewidth": 1.2}, medianprops={"color": color, "linewidth": 1.8},
                 whiskerprops={"color": color, "linewidth": 1}, capprops={"color": color, "linewidth": 1})
        axis.set_xticks(range(1, len(valid) + 1), [item["label"] for item in stats], rotation=30 if len(valid) > 6 else 0, ha="right" if len(valid) > 6 else "center", fontsize=7)
        axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number)))
        _clean_axis(axis)
        return _png(figure)
    if kind == "pareto":
        y = columns.index(clean_visual(panel.get("visual")).get("y")) if clean_visual(panel.get("visual")).get("y") in columns else 1
        labels = [text(row[0]) for row in rows]
        axis.bar(range(len(rows)), [row[y] or 0 for row in rows], color=color, width=0.62)
        twin = axis.twinx()
        twin.plot(range(len(rows)), [row[columns.index("acumulado_pct")] for row in rows], color="#eb6834", linewidth=1.6, marker="o", markersize=2.5)
        twin.set_ylim(0, 105)
        twin.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: f"{number:.0f}%"))
        twin.tick_params(colors="#52514e", labelsize=7, length=0)
        for side in ("top", "left", "bottom"):
            twin.spines[side].set_visible(False)
        twin.spines["right"].set_color("#c3c2b7")
        _category_ticks(axis, labels)
        percent = bool(PERCENT_COLUMN.search(str(columns[y])))
        axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number) + ("%" if percent else "")))
        _clean_axis(axis)
        return _png(figure)
    if kind == "cascata":
        step = columns.index("etapa")
        running, labels = 0.0, []
        for position, row in enumerate(rows):
            value = float(row[1]) if is_number(row[1]) else 0.0
            labels.append(text(row[0]))
            if row[step] == "total":
                running = value
                axis.bar(position, value, color=color, width=0.62)
                continue
            start, running = running, running + value
            axis.bar(position, abs(value), bottom=min(start, running), color="#1baf7a" if value >= 0 else "#d03b3b", width=0.62)
            if len(rows) <= 16:
                axis.text(position, max(start, running), ("+" if value >= 0 else "−") + _compact(abs(value)), ha="center", va="bottom", fontsize=6, color="#52514e")
        _category_ticks(axis, labels)
        floor = waterfall_floor(rows, step)
        if floor is not None:
            axis.set_ylim(bottom=floor)
        axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number)))
        _clean_axis(axis)
        return _png(figure)
    if kind == "degrau":
        xs = [row[0] for row in rows if is_number(row[1])]
        ys = [row[1] for row in rows if is_number(row[1])]
        positions = list(range(len(xs)))
        axis.step(positions, ys, where="post", color=color, linewidth=1.8)
        axis.fill_between(positions, ys, step="post", color=color, alpha=0.08, linewidth=0)
        stride = max(1, len(xs) // 12)
        axis.set_xticks(positions[::stride], [text(item) for item in xs[::stride]], fontsize=7)
        axis.set_xlabel(columns[0], fontsize=7, color="#52514e")
        if PERCENT_COLUMN.search(str(columns[1])):
            axis.set_ylim(0, 102)
            axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: f"{number:.0f}%"))
        _clean_axis(axis)
        return _png(figure)
    if kind == "referencia":
        labels = [text(row[0]) for row in rows]
        axis.bar(range(len(rows)), [row[1] or 0 for row in rows], color=color, width=0.62, label="Observado")
        axis.plot(range(len(rows)), [row[2] for row in rows], color="#1b1b1b", linestyle=":", linewidth=1, marker="o", markersize=3.5, label="Esperado")
        axis.set_xticks(range(len(rows)), labels, fontsize=7)
        percent = bool(PERCENT_COLUMN.search(str(columns[1])))
        axis.yaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number) + ("%" if percent else "")))
        axis.legend(frameon=False, fontsize=7)
        _clean_axis(axis)
        return _png(figure)
    if kind == "mosaico":
        series = chart_series(panel, result, apply_limit=False)
        pairs = sorted(((text(label), value) for label, value in zip(series["rotulos"], series["valores"]) if value > 0), key=lambda item: -item[1])
        total = sum(value for _label, value in pairs)
        for position, ((label, value), (x, y, width, height)) in enumerate(zip(pairs, _squarify([value for _label, value in pairs], 0, 0, 1, 1))):
            axis.add_patch(plt.Rectangle((x, y), width, height, facecolor=DONUT_COLORS[position % len(DONUT_COLORS)], edgecolor="white", linewidth=1.5))
            if width * height > 0.012:
                axis.text(x + 0.008, y + height - 0.012, f"{_short(label, 22)}\n{_fmt(round(100 * value / total, 1))}%", ha="left", va="top", fontsize=6.5, color="white")
        axis.set_xlim(0, 1)
        axis.set_ylim(0, 1)
        axis.invert_yaxis()
        axis.axis("off")
        return _png(figure)
    if kind == "mapa":
        return _map(panel, result, color, figure, axis)
    if kind == "funil":
        y = columns.index(clean_visual(panel.get("visual")).get("y")) if clean_visual(panel.get("visual")).get("y") in columns else 1
        previous = columns.index("pct_anterior")
        values = [row[y] if is_number(row[y]) else 0 for row in rows]
        top = max(values) or 1
        positions = range(len(rows))
        axis.barh(positions, values, left=[(top - value) / 2 for value in values], color=color, height=0.78)
        for position, (row, value) in enumerate(zip(rows, values)):
            note = _compact(value) + (f" · {_fmt(row[previous])}% da anterior" if position else "")
            axis.text(top * 1.02, position, note, va="center", fontsize=7, color="#1b1b1b")
        axis.set_yticks(list(positions), [_short(text(row[0]), 28) for row in rows], fontsize=7)
        axis.set_xlim(0, top * 1.45)
        axis.invert_yaxis()
        axis.xaxis.set_visible(False)
        for side in ("top", "right", "bottom", "left"):
            axis.spines[side].set_visible(False)
        axis.tick_params(axis="y", length=0, colors="#52514e")
        return _png(figure)
    plt.close(figure)
    return None


def _map(panel: dict, result: dict, color: str, figure, axis) -> bytes | None:
    """Mapa coroplético com a malha do IBGE embutida. Areas sem dados ficam cinza claro."""
    import math

    from matplotlib.collections import PatchCollection
    from matplotlib.colors import LinearSegmentedColormap, Normalize
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path as Outline

    from . import mapas

    series = chart_series(panel, result, apply_limit=False)
    level = mapas.map_level(series["rotulos"], series["x"])
    if not level:
        plt.close(figure)
        return None
    values = {mapas.area_code(label, level): value for label, value in zip(series["rotulos"], series["valores"])}
    low, high = min(values.values()), max(values.values())
    norm = Normalize(low, high if high > low else low + 1)
    cmap = LinearSegmentedColormap.from_list("sa_mapa", ["#eef3f9", color])
    def oriented(ring: list, outer: bool) -> list:
        # Contorno no sentido anti-horario e buracos no horario: assim o Distrito Federal nao some debaixo de Goias.
        area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]))
        return ring if (area > 0) == outer else ring[::-1]

    patches, colors, lats = [], [], []
    for code, area in mapas.shapes(level, mapas.states_of(level, series["rotulos"])).items():
        vertices, codes = [], []
        for polygon in area:
            for position, ring in enumerate(r for r in polygon if len(r) >= 3):
                ring = oriented(ring, position == 0)
                vertices += [*ring, ring[0]]
                codes += [Outline.MOVETO, *[Outline.LINETO] * (len(ring) - 1), Outline.CLOSEPOLY]
                lats += [lat for _lon, lat in ring]
        if vertices:
            patches.append(PathPatch(Outline(vertices, codes)))
            colors.append(cmap(norm(values[code])) if code in values else "#e4e3df")
    if not patches:
        plt.close(figure)
        return None
    figure.set_size_inches(7.2, 4.2)
    axis.add_collection(PatchCollection(patches, facecolors=colors, edgecolors="white", linewidths=0.6 if level == "uf" else 0.08))
    axis.autoscale_view()
    axis.set_aspect(1 / math.cos(math.radians(abs(sum(lats) / len(lats)))))
    axis.axis("off")
    bar = figure.colorbar(plt.cm.ScalarMappable(norm=norm, cmap=cmap), ax=axis, orientation="horizontal", fraction=0.04, pad=0.02, shrink=0.5)
    percent = bool(PERCENT_COLUMN.search(str(series["y"])))
    bar.ax.xaxis.set_major_formatter(FuncFormatter(lambda number, _position: _compact(number) + ("%" if percent else "")))
    bar.ax.tick_params(labelsize=6.5, colors="#52514e", length=0)
    bar.outline.set_visible(False)
    left_out = mapas.outside(series["rotulos"], level)
    notes = ([f"{left_out} {'item' if left_out == 1 else 'itens'} fora do mapa"] if left_out else []) + (["resultado cortado: faltam áreas"] if result.get("truncado") else [])
    if notes:
        axis.text(0, 0, " · ".join(notes), transform=axis.transAxes, fontsize=6.5, color="#52514e")
    return _png(figure)


def _chart(panel: dict, result: dict, color: str) -> bytes | None:
    if panel["tipo"] == "indicador":
        return None
    kind = resolve_chart(panel, result)
    if kind == "tabela":
        return None
    if kind in SPECIAL_CHARTS:
        return _special(kind, panel, result, color)
    if kind == "linha" and clean_visual(panel.get("visual")).get("series"):
        return _lines(panel, result, color)
    series = chart_series(panel, result, apply_limit=kind != "rosca")
    labels = [_fmt(item) if is_number(item) else str(item) for item in series["rotulos"]]
    values = series["valores"]
    show_values = clean_visual(panel.get("visual"))["rotulos"]
    percent = bool(PERCENT_COLUMN.search(str(series["y"])))
    compact = (lambda number: _compact(number) + "%") if percent else _compact
    figure, axis = plt.subplots(figsize=(7.2, 3.1), dpi=170)
    if kind == "rosca":
        names, parts = donut_slices(labels, values)
        colors = [("#898781" if name == "Outros" else DONUT_COLORS[index]) for index, name in enumerate(names)]
        wedges, _texts, _autotexts = axis.pie(parts, colors=colors, startangle=90, counterclock=False, autopct=fatia_da_rosca, pctdistance=0.8,
                                              wedgeprops={"width": 0.38, "edgecolor": "white", "linewidth": 1.5}, textprops={"fontsize": 6.5, "color": "white"})
        axis.legend(wedges, [name[:30] for name in names], loc="center left", bbox_to_anchor=(1, 0.5), frameon=False, fontsize=7)
        axis.set_aspect("equal")
        figure.tight_layout()
        buffer = io.BytesIO()
        figure.savefig(buffer, format="png")
        plt.close(figure)
        return buffer.getvalue()
    if kind in {"linha", "area"}:
        positions = list(range(len(values)))
        axis.plot(positions, values, color=color, linewidth=1.8)
        if kind == "area":
            axis.fill_between(positions, values, color=color, alpha=0.16, linewidth=0)
        step = max(1, len(labels) // 10)
        axis.set_xticks(range(0, len(labels), step), labels[::step], rotation=35, ha="right", fontsize=7)
    elif kind == "barra":
        shown = list(zip(labels, values))[:20][::-1]
        bars = axis.barh([_short(s[0], 30) for s in shown], [s[1] for s in shown], color=color, height=0.68)
        axis.tick_params(axis="y", labelsize=7)
        if show_values:
            axis.bar_label(bars, labels=[compact(s[1]) for s in shown], fontsize=6.5, padding=2, color="#52514e")
    else:
        bars = axis.bar(range(len(values)), values, color=color, width=0.88 if kind == "histograma" else 0.62)
        step = max(1, len(labels) // (8 if kind == "histograma" else 12))
        if len(labels) <= 7 and kind != "histograma":
            # Poucas colunas: o nome inteiro cabe em ate tres linhas, sem inclinar.
            axis.set_xticks(range(len(labels)), [textwrap.fill(_short(item, 54), 18) for item in labels], fontsize=7)
        else:
            axis.set_xticks(range(0, len(labels), step), [_short(item, 20) for item in labels[::step]], rotation=30, ha="right", fontsize=7)
        if show_values and len(values) <= 24:
            axis.bar_label(bars, labels=[compact(v) for v in values], fontsize=6.5, padding=2, color="#52514e")
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color("#c3c2b7")
    axis.grid(axis="x" if kind == "barra" else "y", color="#e1e0d9", linewidth=0.6)
    axis.set_axisbelow(True)
    axis.tick_params(colors="#52514e", labelsize=7, length=0)
    value_axis = axis.xaxis if kind == "barra" else axis.yaxis
    value_axis.set_major_formatter(FuncFormatter(lambda number, _position: compact(number)))
    # Eixo a partir de zero para uma pequena variacao nao parecer uma grande queda.
    if min(values) >= 0:
        if kind == "barra":
            axis.set_xlim(left=0)
        else:
            axis.set_ylim(bottom=0)
    if len(values) < series["total"]:
        figure.text(0.995, 0.012, f"Mostrando {len(values)} de {series['total']}", ha="right", fontsize=6, color="#52514e")
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    plt.close(figure)
    return buffer.getvalue()


def _quality_rows(profile: dict, labels: dict | None = None) -> list[list[str]]:
    rows = [["Coluna", "Classe", "Nulos", "Problemas"]]
    for col in profile["detalhe_colunas"]:
        issues = ", ".join(p["codigo"].replace("_", " ") for p in col["problemas"]) or "Nenhum"
        rows.append([(labels or {}).get(col["nome"], col["nome"]), col["classe"], formato.percentual(col["taxa_nulos"] * 100, 1, milhar=False), issues])
    return rows


def _chosen_focus(doc: dict) -> list[dict]:
    chosen = set(doc.get("focos_escolhidos") or [])
    return [item for item in doc.get("focos") or [] if item["id"] in chosen]


def _credit_lines(theme: dict, idioma: str = formato.IDIOMA_PADRAO) -> list[str]:
    # ACHADO DA VARREDURA DE JUNCAO, e nao do despacho: este sitio era a MESMA classe de
    # `negocio._categories` -- dado digitado pelo analista colado com pontuacao escrita no sitio e
    # entregue como argumento de mensagem. O separador ` · ` agora e chave
    # (`resumo.credito.separador`), porque ponto-medio entre nome, cargo e contato e convencao de
    # redacao: um idioma pode querer virgula, trago ou quebra de linha.
    analyst = [mensagens.especificacao("resumo.credito.parte", dado_parte=item)
               for item in (theme.get("autor"), theme.get("cargo"), theme.get("contato")) if item]
    lines = []
    if theme.get("empresa"):
        lines.append(t("resumo.credito.empresa", idioma, dado_empresa=theme["empresa"]))
    if analyst:
        lines.append(t("resumo.credito.analista", idioma, msg_analista=mensagens.render(
            mensagens.juncao(analyst, separador="resumo.credito.separador"), idioma)))
    lines.append(t("resumo.credito.emitido", idioma,
                   num_momento=formato.data_hora(datetime.now(), idioma=idioma)))
    return lines


# As chaves das linhas de "Base analisada", na ordem. `_brief_lines` escolhe POR CHAVE, e nao pelo
# comeco do texto: a versao anterior filtrava com `line.startswith("Última atualização")`, e com o
# texto vindo do catalogo esse filtro casaria so em portugues -- o resumo em outra lingua perderia
# silenciosamente as duas linhas que ele existe para mostrar.
CHAVE_DA_ATUALIZACAO = "resumo.base.atualizacao"
CHAVE_DAS_FONTES = "resumo.base.fontes_cruzadas"
CHAVES_DO_RESUMO_CURTO = (CHAVE_DA_ATUALIZACAO, CHAVE_DAS_FONTES)

# As cinco contagens extras da higienizacao, cada uma com a sua chave. A lista e (campo do registro,
# chave), e nao (campo, rotulo): o rotulo mora no catalogo.
EXTRAS_DA_HIGIENIZACAO = (
    ("grafias_unificadas", "resumo.higienizacao.grafias_unificadas"),
    ("acentos_corrigidos", "resumo.higienizacao.acentos_corrigidos"),
    ("datas_sentinela", "resumo.higienizacao.datas_sentinela"),
    ("linhas_vazias_removidas", "resumo.higienizacao.linhas_vazias_removidas"),
    ("cabecalhos_repetidos_removidos", "resumo.higienizacao.cabecalhos_repetidos_removidos"),
)


def _summary_items(doc: dict, idioma: str = formato.IDIOMA_PADRAO) -> list[tuple[str, str]]:
    """As linhas de "Base analisada" como (chave, texto).

    A CHAVE ANDA JUNTO DO TEXTO porque `_brief_lines` precisa escolher duas destas linhas, e escolher
    por prefixo de texto so funciona enquanto o texto esta em portugues.
    """
    profile, result = doc["resultado"]["perfil"], doc["resultado"]
    decisions = doc.get("privacidade_resumo", {})
    cleaning = doc.get("higienizacao_registro") or {}
    extras = [mensagens.especificacao(chave, num_quantidade=_fmt(cleaning[campo], idioma))
              for campo, chave in EXTRAS_DA_HIGIENIZACAO if cleaning.get(campo)]
    protecao = [mensagens.especificacao("resumo.protecao.por_coluna", cod_acao=acao,
                                        num_quantidade=_fmt(quantas, idioma))
                for acao, quantas in decisions.items() if quantas]
    itens: list[tuple[str, str]] = [
        ("resumo.base.registros", t("resumo.base.registros", idioma,
                                    num_quantidade=_fmt(profile["linhas"], idioma))),
        ("resumo.base.higienizacao", t(
            "resumo.base.higienizacao", idioma,
            num_ajustados=_fmt(cleaning.get("valores_ajustados", 0), idioma),
            num_convertidas=_fmt(cleaning.get("colunas_convertidas", 0), idioma),
            num_duplicatas=_fmt(cleaning.get("duplicatas_removidas", 0), idioma),
            # A continuacao ausente tambem sai do catalogo (`lista.vazio`): texto cru num argumento de
            # mensagem furaria a regra de (P4), que exige que todo `msg_` carregue uma especificacao.
            msg_extras=mensagens.render(mensagens.especificacao(
                "resumo.higienizacao.continuacao", msg_itens=mensagens.juncao(extras))
                if extras else mensagens.especificacao("lista.vazio"), idioma))),
    ]
    if (cleaning.get("correcoes") or {}).get("regras"):
        itens.append(("resumo.base.correcoes", t(
            "resumo.base.correcoes", idioma,
            num_regras=str(len([r for r in cleaning["correcoes"]["regras"] if r["ativa"]])),
            num_alterados=_fmt(cleaning["correcoes"]["valores_alterados"], idioma),
            num_excluidos=_fmt(cleaning["correcoes"]["linhas_excluidas"], idioma))))
    itens += [
        ("resumo.base.colunas", t("resumo.base.colunas", idioma,
                                  num_quantidade=str(profile["colunas"]))),
        ("resumo.base.duplicadas", t("resumo.base.duplicadas_nao_calculado", idioma)
         if profile["linhas_duplicadas"] is None
         else t("resumo.base.duplicadas", idioma, num_quantidade=_fmt(profile["linhas_duplicadas"], idioma))),
        ("resumo.base.apontamentos", t("resumo.base.apontamentos", idioma,
                                       num_quantidade=str(profile["total_problemas"]))),
        ("resumo.base.protecao", t("resumo.base.protecao", idioma,
                                   msg_detalhe=mensagens.render(mensagens.juncao(protecao), idioma))
         if protecao else t("resumo.base.protecao_nenhuma", idioma)),
        (CHAVE_DA_ATUALIZACAO, t(CHAVE_DA_ATUALIZACAO, idioma,
                                 num_carimbo=formato.carimbo_utc(result["atualizado_em"], idioma=idioma))),
    ]
    if doc.get("aviso_nivel"):
        nivel = doc["fonte"]["nivel"]
        itens.append((CHAVE_DAS_FONTES, t(
            CHAVE_DAS_FONTES, idioma,
            # `nome` AUSENTE cai no texto do catalogo; `nome` vazio continua vazio, como em 5754e46
            # (`nivel.get("nome", "campo comum")` so devolve o padrao quando a chave nao existe).
            dado_campo=(nivel["nome"] if "nome" in nivel else t("resumo.base.campo_comum", idioma)),
            # OS APELIDOS SAO JUNTADOS POR CHAVE DE CATALOGO (`lista.separador`), e nao por `", "`
            # escrito aqui. Ate `0def2ee` este era o ultimo sitio de juncao declarado do recorte, e a
            # declaracao dizia que ele sairia "no passo 7, junto com a decisao do dono sobre a analise
            # por nivel; a condicao e `nivel.py` passar a construir especificacao". E esta PR.
            msg_apelidos=mensagens.render(
                mensagens.juncao([f["apelido"] for f in nivel.get("fontes", [])]), idioma),
            # E O AVISO DE TAMANHO VEM DO CATALOGO, nao do campo GRAVADO. `doc["aviso_nivel"]` continua
            # no cofre (a tela o le) e continua sendo a CONDICAO desta linha existir, mas o texto
            # impresso e reconstruido da MESMA funcao que o gravou -- uma fonte so para a escolha de
            # "nome do campo ou a palavra padrao", que e o que `nivel.aviso_de_tamanho` decide.
            msg_aviso=mensagens.render(modulo_nivel.aviso_de_tamanho(nivel), idioma))))
    if doc.get("sigilo"):
        # A nota de sigilo JA VEM RENDERIZADA, e desde o passo 7 ela vem do catalogo: quem a escreve e
        # `sigilo.protect_view`, com o idioma que o servico passa, porque e la que o total de linhas
        # ocultadas e contado. Aqui ela entra como linha pronta -- a chave fica ao lado so para
        # `_brief_lines` poder escolher linha por CHAVE, e nao por prefixo de texto em portugues.
        itens.append((sigilo.CHAVE_DA_NOTA, doc["sigilo"]["nota"]))
    return itens


def _summary_lines(doc: dict, idioma: str = formato.IDIOMA_PADRAO) -> list[str]:
    return [texto for _chave, texto in _summary_items(doc, idioma)]


def _executive(doc: dict, idioma: str = formato.IDIOMA_PADRAO) -> dict | None:
    """Reune o que o gestor precisa ler primeiro. So existe com indicadores de negocio."""
    business = doc.get("negocio") or {}
    results = doc["resultado"]["paineis"]
    kpis = _indicator_rows(doc["paineis"], results, lambda panel: panel["id"].startswith("n_"), doc.get("metas"), idioma)
    # Sem indicadores de vendas, as conclusoes ainda formam um resumo (bases de reservas, pesquisas, saude).
    if not kpis and not business.get("conclusoes"):
        return None
    period = business.get("periodo") or {}
    # A JANELA SAI DO CATALOGO, e nao do `rotulo` GRAVADO. O `rotulo` continua no cofre, em portugues,
    # e campo gravado nao muda de valor nesta rodada -- mas imprimi-lo aqui congelaria o portugues no
    # resumo de uma analise em outra lingua. Os meses saem de `inicio` e `fim`, que sao chave ISO:
    # `inicio` e o primeiro dia do primeiro mes e `fim` e o primeiro dia do mes SEGUINTE ao ultimo.
    scope = t("resumo.periodo.escopo", idioma, num_meses=str(period["meses"]),
              msg_janela=mensagens.render(_janela_do_periodo(period), idioma)) if period.get("rotulo") else ""
    return {"escopo": scope, "indicadores": kpis, "conclusoes": (business.get("conclusoes") or [])[:MAX_CONCLUSIONS], "limites": business.get("limites") or []}


def _janela_do_periodo(period: dict) -> dict:
    """A janela do periodo analisado, derivada das chaves ISO gravadas em `inicio` e `fim`."""
    inicio = str(period["inicio"])[:7]
    ano, mes = int(str(period["fim"])[:4]), int(str(period["fim"])[5:7])
    ano, mes = (ano - 1, 12) if mes == 1 else (ano, mes - 1)
    fim = f"{ano:04d}-{mes:02d}"
    # O ANO SAI POR ESPECIFICACAO DE NUMERO, igual ao de `negocio._month`: a chave e a mesma, e duas
    # formas de `num_ano` na mesma chave seriam duas regras na mesma superficie. `milhar=formato.NUNCA`
    # porque `2.024` nao e ano em lingua nenhuma -- e `NUNCA`, e nao `False`, porque `False` deixa a
    # convencao do idioma sobrepor e `en-US` agrupa sempre: ate `d7c797c` as duas pontas desta janela
    # saiam `2,024` em ingles. Veja o bloco de `NUNCA` em `formato.py`.
    #
    # AS DUAS PONTAS SAO DOIS SITIOS, e nao um: `_janela_do_periodo` escreve o ano do inicio e o do
    # fim em chamadas separadas, entao a derivacao por `ast` conta dois aqui. O inventario por sentido
    # (`tests/test_formato_unico.py`) conta por CHAMADA e nao por funcao, pelo mesmo motivo
    # que o furo do `str()` conta por argumento e nao por linha.
    mes_do_inicio = mensagens.especificacao(
        "periodo.rotulo_do_mes", num_ano=mensagens.numero(int(inicio[:4]), 0, milhar=formato.NUNCA),
        msg_mes=mensagens.especificacao(f"periodo.mes.{inicio[5:7]}"))
    if inicio == fim:
        return mes_do_inicio
    return mensagens.especificacao(
        "periodo.janela", msg_inicio=mes_do_inicio,
        msg_fim=mensagens.especificacao(
            "periodo.rotulo_do_mes", num_ano=mensagens.numero(int(fim[:4]), 0, milhar=formato.NUNCA),
            msg_mes=mensagens.especificacao(f"periodo.mes.{fim[5:7]}")))


NOTES_HEAD = ["Quando", "Decisão", "Sobre", "Justificativa"]
NOTE_NAMES = {"colunas": "Significado das colunas", "periodo": "Período", "preparo": "Preparação dos dados", "correcoes": "Correções dos dados", "painel_removido": "Painel removido", "painel_alterado": "Painel alterado", "conclusao_retirada": "Conclusão retirada do resumo"}


def _support(doc: dict, item: dict) -> tuple[dict, dict] | None:
    """Painel que sustenta uma conclusao, para o resumo levar o grafico junto do texto."""
    for key in ("painel", "painel_correlacao"):
        panel = next((p for p in doc["paineis"] if p["id"] == item.get(key) and p["tipo"] != "indicador"), None)
        result = doc["resultado"]["paineis"].get(panel["id"]) if panel else None
        if panel and result and not result.get("erro"):
            return panel, result
    return None


def _brief_lines(doc: dict, idioma: str = formato.IDIOMA_PADRAO) -> list[str]:
    """Base analisada em duas linhas: quantos registros e de quando sao os dados.

    A escolha e POR CHAVE. Antes era por prefixo do texto (`startswith("Última atualização")`), e
    isso parava de funcionar no dia em que o texto deixasse o portugues -- o resumo em outra lingua
    perderia as duas linhas em silencio, que e a classe de defeito desta serie.
    """
    itens = _summary_items(doc, idioma)
    return [itens[0][1], *[texto for chave, texto in itens if chave in CHAVES_DO_RESUMO_CURTO]]


def _notes(doc: dict) -> list[list[str]]:
    """Justificativas registradas pelo analista, da mais antiga para a mais recente."""
    return [[item["quando"][:16].replace("T", " "), NOTE_NAMES.get(item["acao"], item["acao"]), item["alvo"], item["texto"]]
            for item in reversed(doc.get("justificativas") or [])]


def _investigations(doc: dict) -> list[dict]:
    """Perguntas marcadas para o relatorio, da mais antiga para a mais recente."""
    current = doc["resultado"]["fonte_hash"]
    chosen = [item for item in doc.get("investigacoes") or [] if item.get("no_relatorio", True)]
    return [{**item, "desatualizada": item.get("fonte_hash") != current} for item in reversed(chosen[:MAX_INVESTIGATIONS])]


def _evidence_line(item: dict) -> str:
    evidence = item.get("evidencia") or {}
    parts = [f"Método: {evidence.get('teste')}"] if evidence.get("teste") else []
    p_value = evidence.get("valor_p")
    if p_value is not None:
        parts.append("valor-p " + ("menor que 0,001" if p_value < 0.001 else formato.numero(p_value, 3, milhar=False)))
    if evidence.get("efeito") is not None and evidence.get("efeito_nome"):
        parts.append(f"{evidence['efeito_nome']} {formato.numero(evidence['efeito'], 3, milhar=False)}" + (f" ({evidence['leitura']})" if evidence.get("leitura") else ""))
    if evidence.get("n"):
        parts.append(f"n = {_fmt(evidence['n'])}")
    return " · ".join(parts)


def _sheet_lines(item: dict) -> list[str]:
    """Ficha tecnica resumida: recorte, premissas e limites, para quem revisa o metodo."""
    sheet = item.get("ficha") or {}
    if not sheet:
        return []
    scope = (f"Ficha técnica: {_fmt(sheet.get('registros_base'))} registros na base, {_fmt(sheet.get('registros_recorte'))} no recorte da pergunta"
             f" ({_fmt(sheet.get('registros_fora'))} fora)")
    if sheet.get("grupo_minimo"):
        scope += f"; grupo mínimo de {_fmt(sheet['grupo_minimo'])} registros"
    scope += f"; pesos: {sheet['peso']}" if sheet.get("peso") else "; sem pesos"
    if sheet.get("numero_pergunta"):
        scope += f"; {sheet['numero_pergunta']}ª pergunta nesta versão dos dados"
    lines = [scope + "."]
    if sheet.get("premissas"):
        lines.append("Premissas: " + " ".join(sheet["premissas"]))
    if sheet.get("limites"):
        lines.append("Limites: " + " ".join(sheet["limites"]))
    return lines


def build_pdf(doc: dict, theme: dict, output: Path, resumo: bool = False,
              idioma: str = formato.IDIOMA_PADRAO) -> Path:
    """Relatorio completo ou, com `resumo`, so a capa e o resumo executivo para o gestor.

    `idioma` chega por PARAMETRO, nunca por variavel global nem por atributo do servico: o `Service`
    o calcula uma vez (`mensagens.idioma_da_analise`) e o passa a cada gerador. O rastreio de
    `tests/test_idioma_por_analise.py` afirma que ele chega aos onze pontos de entrada.
    """
    primary, secondary = theme["cor_primaria"], theme["cor_secundaria"]
    base = getSampleStyleSheet()
    title = ParagraphStyle("T", parent=base["Title"], alignment=TA_LEFT, fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=colors.HexColor(primary))
    h1 = ParagraphStyle("H1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15, spaceBefore=12, spaceAfter=7, textColor=colors.HexColor(primary))
    h2 = ParagraphStyle("H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, spaceBefore=8, spaceAfter=4, textColor=colors.HexColor(secondary))
    body = ParagraphStyle("B", parent=base["BodyText"], fontName="Helvetica", fontSize=9.5, leading=14)
    cell = ParagraphStyle("C", parent=body, fontSize=7.5, leading=9.5)
    mono = ParagraphStyle("M", parent=body, fontName="Courier", fontSize=6.5, leading=8.5, wordWrap="CJK")

    def table(rows: list[list[str]], widths: list[float]) -> Table:
        data = [[Paragraph(escape(str(v)), cell) for v in row] for row in rows]
        item = Table(data, colWidths=widths, repeatRows=1)
        item.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f0efec")),
            ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#e1e0d9")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        return item

    story: list = [Spacer(1, 4.2 * cm)]
    story.append(Paragraph(escape(_texto_do_tema(theme, "titulo", idioma)), title))
    story.append(Paragraph(escape(doc["nome"]), h1))
    story += [Paragraph(escape(line), body) for line in _credit_lines(theme, idioma)]
    executive = _executive(doc, idioma)
    if resumo and not executive:
        raise ValueError("Esta análise não tem resumo executivo.")
    if doc.get("objetivo"):
        story += [Spacer(1, 0.4 * cm), Paragraph(f"<b>{escape(t('resumo.objetivo', idioma))}</b> {escape(doc['objetivo'])}", body)]
    if executive:
        story += [PageBreak(), Paragraph(escape(t("resumo.secao.resumo_executivo", idioma)), h1)]
        if executive["escopo"]:
            story.append(Paragraph(escape(executive["escopo"]), body))
        if executive["indicadores"]:
            story += [Spacer(1, 0.2 * cm), table([indicator_head(idioma), *executive["indicadores"]], [w * cm for w in INDICATOR_WIDTHS])]
        for number, item in enumerate(executive["conclusoes"], 1):
            # O titulo da secao vai junto da primeira conclusao, para nao ficar sozinho no pe da pagina.
            block = [Paragraph(escape(t("resumo.secao.principais_conclusoes", idioma)), h1)] if number == 1 else []
            block += [Paragraph(escape(t("resumo.conclusao.numerada", idioma, num_numero=str(number), dado_titulo=item["titulo"])), h2), Paragraph(escape(item["o_que"]), body),
                     Paragraph(f"<b>{escape(t('resumo.conclusao.por_que', idioma))}</b> {escape(item['por_que'])}", body), Paragraph(f"<b>{escape(t('resumo.conclusao.acao', idioma))}</b> {escape(item['acao'])}", body)]
            if item.get("limite"):
                block.append(Paragraph(f"<b>{escape(t('resumo.conclusao.limite', idioma))}</b> {escape(item['limite'])}", body))
            support = _support(doc, item) if resumo else None
            png = _chart(*support, primary) if support else None
            if png:
                block += [Paragraph(escape(support[0]["titulo"]), cell), RLImage(io.BytesIO(png), width=15 * cm, height=15 * cm * 3.1 / 7.2)]
            story.append(KeepTogether(block))
        story.append(Paragraph(escape(t("resumo.secao.limites", idioma)), h2))
        story += [Paragraph(escape(line), body) for line in executive["limites"]]
        story.append(Paragraph(escape(t("resumo.secao.base_analisada", idioma)), h1))
    if resumo:
        story += [Paragraph(escape(line), body) for line in _brief_lines(doc, idioma)]
        story += [Spacer(1, 0.3 * cm), Paragraph(escape(t("resumo.nota", idioma)), cell),
                  Paragraph(escape(t("resumo.hash_da_fonte", idioma, cod_hash=doc["resultado"]["fonte_hash"], num_versao=str(doc["resultado"]["versao"]))), mono)]
    elif not executive:
        story += [Spacer(1, 0.8 * cm), Paragraph("Resumo", h1)]
    if not resumo:
        story += [Paragraph(escape(line), body) for line in _summary_lines(doc, idioma)]
        focus = _chosen_focus(doc)
        if focus:
            story.append(Paragraph("Foco da análise", h1))
            for item in focus:
                story += [Paragraph(escape(f"{item['tipo_nome']}: {item['titulo']}"), h2), Paragraph(escape(item["por_que"]), body)]
        story.append(PageBreak())

        story.append(Paragraph("Resultados", h1))
        panels = doc["paineis"]
        results = doc["resultado"]["paineis"]
        # Os indicadores de negocio ja aparecem no resumo executivo.
        indicators = _indicator_rows(panels, results, lambda p: not (executive and p["id"].startswith("n_")), doc.get("metas"))
        if indicators:
            story.append(table([indicator_head(idioma), *indicators], [w * cm for w in INDICATOR_WIDTHS]))
        section = None
        for panel in panels:
            result = results.get(panel["id"])
            if panel["tipo"] == "indicador" or not result or result.get("erro"):
                continue
            # Secao escolhida pelo analista vira um titulo antes do primeiro painel do grupo.
            block = [Paragraph(escape(panel["secao"]), h1)] if panel.get("secao") and panel["secao"] != section else []
            section = panel.get("secao")
            block.append(Paragraph(escape(panel["titulo"]), h2))
            if (panel.get("visual") or {}).get("legenda"):
                block.append(Paragraph(escape(panel["visual"]["legenda"]), cell))
            png = _chart(panel, result, primary)
            if png:
                block.append(RLImage(io.BytesIO(png), width=17 * cm, height=17 * cm * 3.1 / 7.2))
            elif result["linhas"]:
                rows = [result["colunas"], *[[_fmt(v) for v in row] for row in result["linhas"][:MAX_TABLE_ROWS]]]
                block.append(table(rows, [17 * cm / len(result["colunas"])] * len(result["colunas"])))
            if small_groups(result, panel):
                block.append(Paragraph(f"<b>{escape(t('resumo.atencao', idioma))}</b> {escape(small_note(small_groups(result, panel), idioma))}", cell))
            if panel.get("comentario"):
                block.append(Paragraph(f"<b>{escape(t('resumo.comentario_do_analista', idioma))}</b> {escape(panel['comentario'])}", body))
            story.append(KeepTogether(block))

        investigations = _investigations(doc)
        if investigations:
            story += [PageBreak(), Paragraph("Aprofundamentos", h1)]
            for number, item in enumerate(investigations, 1):
                block = [Paragraph(escape(f"{number}. {item['pergunta']}"), h2), Paragraph(f"<b>Resposta:</b> {escape(item['resposta'])}", body)]
                block += [Paragraph(escape(line), body) for line in item.get("detalhes") or []]
                if item.get("desatualizada"):
                    block.append(Paragraph("<b>Atenção:</b> os dados mudaram depois desta resposta. Refaça a pergunta antes de usar.", body))
                story.append(KeepTogether(block))
                png = _chart({**item["painel"], "id": item["id"]}, item["resultado"], primary) if item.get("painel") and item.get("resultado") else None
                closing = [RLImage(io.BytesIO(png), width=17 * cm, height=17 * cm * 3.1 / 7.2)] if png else []
                closing.append(Paragraph(escape(_evidence_line(item)), cell))
                closing += [Paragraph(escape(line), cell) for line in _sheet_lines(item)]
                closing += [Paragraph(f"<b>Cuidado:</b> {escape(line)}", cell) for line in item.get("cuidados") or []]
                story.append(KeepTogether(closing))
        story += [PageBreak(), Paragraph("Qualidade dos dados", h1), table(_quality_rows(doc["resultado"]["perfil"], doc.get("rotulos")), [4.5 * cm, 2.5 * cm, 1.6 * cm, 8.4 * cm])]
        notes = _notes(doc)
        if notes:
            story += [PageBreak(), Paragraph("Decisões do analista", h1), table([NOTES_HEAD, *notes], [3 * cm, 3.2 * cm, 4.4 * cm, 6.4 * cm])]
        story += [PageBreak(), Paragraph("Anexo de verificação", h1), Paragraph("Cada resultado pode ser reproduzido com a consulta abaixo. O hash confirma que o resultado não foi alterado.", body)]
        story.append(Paragraph(f"Hash da fonte: {escape(doc['resultado']['fonte_hash'])}", mono))
        for panel in panels:
            result = results.get(panel["id"], {})
            story.append(KeepTogether([Paragraph(escape(panel["titulo"]), h2), Paragraph(escape(panel["sql"]), mono), Paragraph(f"SHA-256: {escape(str(result.get('sha256')))}", mono)]))
        for item in investigations:
            if (item.get("painel") or {}).get("sql"):
                story.append(KeepTogether([Paragraph(escape(f"Aprofundamento: {item['pergunta']}"), h2), Paragraph(escape(item["painel"]["sql"]), mono), Paragraph(f"SHA-256: {escape(str((item.get('resultado') or {}).get('sha256')))}", mono)]))

    footer = _texto_do_tema(theme, "rodape", idioma)

    def on_page(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#52514e"))
        canvas.drawImage(ImageReader(io.BytesIO(mark_png(128))), 2 * cm, 0.95 * cm, width=0.45 * cm, height=0.45 * cm, mask="auto")
        canvas.drawString(2.6 * cm, 1.1 * cm, t("marca.assinatura", idioma, dado_produto=NAME))
        canvas.drawCentredString(A4[0] / 2, 1.1 * cm, footer)
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, t("resumo.rodape.pagina", idioma, num_numero=str(document.page)))
        canvas.restoreState()

    def on_cover(canvas, document):
        band = 4.6 * cm
        canvas.saveState()
        canvas.setFillColor(colors.HexColor(NAVY))
        canvas.rect(0, A4[1] - band, A4[0], band, stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor(CYAN))
        canvas.rect(0, A4[1] - band - 0.09 * cm, A4[0], 0.09 * cm, stroke=0, fill=1)
        canvas.drawImage(ImageReader(io.BytesIO(mark_png(256, on_dark=True))), 2 * cm, A4[1] - 3.3 * cm, width=2 * cm, height=2 * cm, mask="auto")
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 20)
        canvas.drawString(4.3 * cm, A4[1] - 2.5 * cm, "Safe")
        offset = canvas.stringWidth("Safe ", "Helvetica-Bold", 20)
        canvas.setFont("Helvetica", 20)
        canvas.drawString(4.3 * cm + offset, A4[1] - 2.5 * cm, "Analytics")
        if theme.get("logo"):
            raw = base64.b64decode(theme["logo"])
            with Image.open(io.BytesIO(raw)) as picture:
                ratio = picture.height / picture.width
            height = min(2.2 * cm, 4.6 * cm * ratio)
            width = height / ratio
            x, y = A4[0] - 2 * cm - width, A4[1] - band / 2 - height / 2
            canvas.setFillColor(colors.white)
            canvas.roundRect(x - 0.25 * cm, y - 0.25 * cm, width + 0.5 * cm, height + 0.5 * cm, 4, stroke=0, fill=1)
            canvas.drawImage(ImageReader(io.BytesIO(raw)), x, y, width=width, height=height, mask="auto")
        canvas.restoreState()
        on_page(canvas, document)

    SimpleDocTemplate(str(output), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.9 * cm,
                      title=_texto_do_tema(theme, "titulo", idioma), author=theme.get("autor") or "").build(story, onFirstPage=on_cover, onLaterPages=on_page)
    return output


def _rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color[1:].upper())


def build_docx(doc: dict, theme: dict, output: Path, resumo: bool = False,
               idioma: str = formato.IDIOMA_PADRAO) -> Path:
    """Relatorio completo ou, com `resumo`, so a capa e o resumo executivo para o gestor.

    `idioma` chega por PARAMETRO, igual ao gemeo em PDF. Veja `build_pdf`.
    """
    if resumo and not _executive(doc, idioma):
        raise ValueError("Esta análise não tem resumo executivo.")
    document = Document(io.BytesIO(base64.b64decode(theme["modelo_docx"]))) if theme.get("modelo_docx") else Document()
    primary = _rgb(theme["cor_primaria"])
    secondary = _rgb(theme["cor_secundaria"])
    if not theme.get("modelo_docx"):
        section = document.sections[0]
        section.page_width, section.page_height = Cm(21), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2)
        document.styles["Normal"].font.name = "Calibri"
        document.styles["Normal"].font.size = Pt(10.5)
        for style, size, color in (("Title", 26, primary), ("Heading 1", 16, primary), ("Heading 2", 12, secondary)):
            document.styles[style].font.name = "Calibri"
            document.styles[style].font.size = Pt(size)
            document.styles[style].font.color.rgb = color

    def add_table(rows: list[list[str]]) -> None:
        item = document.add_table(rows=len(rows), cols=len(rows[0]))
        try:
            item.style = "Light List"
        except KeyError:
            item.style = "Table Grid"
        for r_index, row in enumerate(rows):
            for c_index, value in enumerate(row):
                cell = item.cell(r_index, c_index)
                cell.text = str(value)
                for paragraph in cell.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)
                        run.font.bold = r_index == 0

    masthead = document.add_table(rows=1, cols=2)
    brand_run = masthead.cell(0, 0).paragraphs[0].add_run()
    brand_run.add_picture(io.BytesIO(mark_png(256)), height=Cm(1.5))
    name_run = masthead.cell(0, 0).paragraphs[0].add_run("  Safe Analytics")
    name_run.font.size, name_run.font.bold, name_run.font.color.rgb = Pt(18), True, _rgb(NAVY)
    if theme.get("logo"):
        client = masthead.cell(0, 1).paragraphs[0]
        client.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        client.add_run().add_picture(io.BytesIO(base64.b64decode(theme["logo"])), height=Cm(1.8))
    document.add_heading(_texto_do_tema(theme, "titulo", idioma), 0)
    document.add_heading(doc["nome"], 1)
    for line in _credit_lines(theme, idioma):
        document.add_paragraph(line)
    if doc.get("objetivo"):
        paragraph = document.add_paragraph()
        paragraph.add_run(f"{t('resumo.objetivo', idioma)} ").bold = True
        paragraph.add_run(doc["objetivo"])
    executive = _executive(doc, idioma)
    if executive:
        document.add_page_break()
        document.add_heading(t("resumo.secao.resumo_executivo", idioma), 1)
        if executive["escopo"]:
            document.add_paragraph(executive["escopo"])
        if executive["indicadores"]:
            add_table([indicator_head(idioma), *executive["indicadores"]])
        if executive["conclusoes"]:
            document.add_heading(t("resumo.secao.principais_conclusoes", idioma), 1)
        for number, item in enumerate(executive["conclusoes"], 1):
            document.add_heading(t("resumo.conclusao.numerada", idioma, num_numero=str(number), dado_titulo=item["titulo"]), 2)
            document.add_paragraph(item["o_que"])
            for chave, key in (("resumo.conclusao.por_que", "por_que"), ("resumo.conclusao.acao", "acao"), ("resumo.conclusao.limite", "limite")):
                if item.get(key):
                    paragraph = document.add_paragraph()
                    paragraph.add_run(f"{t(chave, idioma)} ").bold = True
                    paragraph.add_run(item[key])
            support = _support(doc, item) if resumo else None
            png = _chart(*support, theme["cor_primaria"]) if support else None
            if png:
                caption = document.add_paragraph(support[0]["titulo"])
                caption.runs[0].font.size = Pt(8)
                caption.paragraph_format.keep_with_next = True
                document.add_picture(io.BytesIO(png), width=Cm(15))
                document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        document.add_heading(t("resumo.secao.limites", idioma), 2)
        for line in executive["limites"]:
            document.add_paragraph(line, style="List Bullet")
        if resumo:
            document.add_heading(t("resumo.secao.base_analisada", idioma), 2)
            for line in _brief_lines(doc, idioma):
                document.add_paragraph(line, style="List Bullet")
            note = document.add_paragraph(t("resumo.nota", idioma))
            note.runs[0].font.size = Pt(8)
            stamp = document.add_paragraph(t("resumo.hash_da_fonte", idioma, cod_hash=doc["resultado"]["fonte_hash"], num_versao=str(doc["resultado"]["versao"])))
            stamp.runs[0].font.size = Pt(7)
            return _save_docx(document, theme, output, idioma)
        document.add_page_break()
    document.add_heading(t("resumo.secao.base_analisada", idioma) if executive else "Resumo", 1)
    for line in _summary_lines(doc, idioma):
        document.add_paragraph(line, style="List Bullet")
    focus = _chosen_focus(doc)
    if focus:
        document.add_heading("Foco da análise", 1)
        for item in focus:
            document.add_heading(f"{item['tipo_nome']}: {item['titulo']}", 2)
            document.add_paragraph(item["por_que"])
    document.add_page_break()

    document.add_heading("Resultados", 1)
    panels, results = doc["paineis"], doc["resultado"]["paineis"]
    indicators = _indicator_rows(panels, results, lambda p: not (executive and p["id"].startswith("n_")), doc.get("metas"), idioma)
    if indicators:
        add_table([indicator_head(idioma), *indicators])
    section = None
    for panel in panels:
        result = results.get(panel["id"])
        if panel["tipo"] == "indicador" or not result or result.get("erro"):
            continue
        if panel.get("secao") and panel["secao"] != section:
            document.add_heading(panel["secao"], 1).paragraph_format.keep_with_next = True
        section = panel.get("secao")
        heading = document.add_heading(panel["titulo"], 2)
        heading.paragraph_format.keep_with_next = True
        if (panel.get("visual") or {}).get("legenda"):
            caption = document.add_paragraph(panel["visual"]["legenda"])
            caption.paragraph_format.keep_with_next = True
        png = _chart(panel, result, theme["cor_primaria"])
        if png:
            document.add_picture(io.BytesIO(png), width=Cm(17))
            document.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif result["linhas"]:
            add_table([result["colunas"], *[[_fmt(v) for v in row] for row in result["linhas"][:MAX_TABLE_ROWS]]])
        if small_groups(result, panel):
            note = document.add_paragraph()
            note.add_run(f"{t('resumo.atencao', idioma)} ").bold = True
            note.add_run(small_note(small_groups(result, panel), idioma))
        if panel.get("comentario"):
            comment = document.add_paragraph()
            comment.add_run(f"{t('resumo.comentario_do_analista', idioma)} ").bold = True
            comment.add_run(panel["comentario"])

    investigations = _investigations(doc)
    if investigations:
        document.add_page_break()
        document.add_heading("Aprofundamentos", 1)
        for number, item in enumerate(investigations, 1):
            document.add_heading(f"{number}. {item['pergunta']}", 2)
            answer = document.add_paragraph()
            answer.add_run("Resposta: ").bold = True
            answer.add_run(item["resposta"])
            for line in item.get("detalhes") or []:
                document.add_paragraph(line, style="List Bullet")
            if item.get("desatualizada"):
                document.add_paragraph().add_run("Atenção: os dados mudaram depois desta resposta. Refaça a pergunta antes de usar.").bold = True
            png = _chart({**item["painel"], "id": item["id"]}, item["resultado"], theme["cor_primaria"]) if item.get("painel") and item.get("resultado") else None
            if png:
                document.add_picture(io.BytesIO(png), width=Cm(17))
            document.add_paragraph(_evidence_line(item)).runs[0].font.size = Pt(8)
            for line in _sheet_lines(item):
                document.add_paragraph(line).runs[0].font.size = Pt(8)
            for line in item.get("cuidados") or []:
                document.add_paragraph(f"Cuidado: {line}").runs[0].font.size = Pt(8)
    document.add_page_break()
    document.add_heading("Qualidade dos dados", 1)
    add_table(_quality_rows(doc["resultado"]["perfil"], doc.get("rotulos")))
    notes = _notes(doc)
    if notes:
        document.add_page_break()
        document.add_heading("Decisões do analista", 1)
        add_table([NOTES_HEAD, *notes])
    document.add_page_break()
    document.add_heading("Anexo de verificação", 1)
    document.add_paragraph("Cada resultado pode ser reproduzido com a consulta abaixo. O hash confirma que o resultado não foi alterado.")
    document.add_paragraph(f"Hash da fonte: {doc['resultado']['fonte_hash']}")
    for panel in panels:
        document.add_heading(panel["titulo"], 2)
        code = document.add_paragraph().add_run(panel["sql"])
        code.font.name = "Consolas"
        code.font.size = Pt(7.5)
        digest = document.add_paragraph().add_run(f"SHA-256: {results.get(panel['id'], {}).get('sha256')}")
        digest.font.size = Pt(7.5)
    for item in investigations:
        if (item.get("painel") or {}).get("sql"):
            document.add_heading(f"Aprofundamento: {item['pergunta']}", 2)
            code = document.add_paragraph().add_run(item["painel"]["sql"])
            code.font.name = "Consolas"
            code.font.size = Pt(7.5)
            digest = document.add_paragraph().add_run(f"SHA-256: {(item.get('resultado') or {}).get('sha256')}")
            digest.font.size = Pt(7.5)

    return _save_docx(document, theme, output, idioma)


def _save_docx(document, theme: dict, output: Path, idioma: str = formato.IDIOMA_PADRAO) -> Path:
    """Rodape com a assinatura e propriedades do arquivo, iguais no relatorio e no resumo.

    `idioma` CHEGA POR PARAMETRO, como em todo o caminho migrado: os tres sitios daqui (a
    assinatura, o rodape do tema e o titulo nas propriedades do arquivo) sao os ultimos do resumo
    que ainda imprimiam portugues gravado sem passar pelo catalogo.
    """
    footer = document.sections[0].footer.paragraphs[0]
    footer.text = ""
    footer.add_run().add_picture(io.BytesIO(mark_png(128)), height=Cm(0.45))
    rodape = _texto_do_tema(theme, "rodape", idioma)
    signature = footer.add_run(f"  {t('marca.assinatura', idioma, dado_produto=NAME)}"
                               + (f"  ·  {rodape}" if rodape else ""))
    signature.font.size = Pt(8)
    document.core_properties.title = _texto_do_tema(theme, "titulo", idioma)
    document.core_properties.author = theme.get("autor") or ""
    document.save(output)
    return output
