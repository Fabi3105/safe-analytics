"""Gera a pagina de revisao do catalogo em ingles: uma linha por chave, para o dono ler e corrigir.

PARA QUE SERVE. A tradução do resumo executivo não pode ser aceita por "parece certo": frase certa
de gramática e torta de estatística passa em todo teste que este repositório tem. O que só o olho
do dono pega é "moderate correlation" onde o método diz outra coisa, "trend" onde a inclinação não
foi confirmada, "average" onde o produto calcula mediana. Então o catálogo inglês entra em revisão
HUMANA antes de virar golden, e esta página é o que ele abre.

O QUE A PÁGINA É. Um arquivo HTML local, sozinho, sem rede e sem script de fora -- a varredura
`_externos` de `tests/test_sigilo.py` aplicada a ele tem de dar vazio, e é por isso que não há
`<link>`, `<img src=//...>` nem `fetch`. O estilo e o JavaScript são inline. Nenhum dado real: os
exemplos saem das bases sintéticas do golden e dos argumentos sintéticos deste arquivo.

O QUE ELA MOSTRA, por chave:

  - a chave;
  - o português como está no `pt-BR.json`;
  - o inglês como está no `en-US.json`, numa CAIXA EDITÁVEL;
  - a frase INTERPOLADA nos dois idiomas, lado a lado, com argumentos de exemplo -- e uma linha por
    ramo quando a mensagem tem `plural` ou `select`, porque é dentro do ramo que a frase muda de
    sentido e é lá que o erro se esconde;
  - a marca "estatística" com o nome do método ao lado, nas famílias em que a frase AFIRMA um
    resultado de método (Spearman, Theil-Sen, Welch), para o dono saber onde demorar.

E, abaixo da tabela, o TEXTO INTEIRO de cada resumo executivo gerado em inglês, lado a lado com o
mesmo resumo em português, na ordem em que o documento imprime. É para o dono ler a página inteira
e não só a frase: uma frase pode estar certa sozinha e errada ao lado da anterior.

POR QUE TEXTO E NÃO IMAGEM DA PÁGINA DO PDF. O plano pedia imagem de cada página. Este repositório
não tem rasterizador de PDF e não ganha dependência por causa de revisão (a mesma regra que mantém
`pypdf` fora): o extrator de texto do golden é biblioteca padrão e lê os dois formatos. Então a
página mostra a SEQUÊNCIA DE TEXTO extraída do `.docx`, que é a mesma sequência que o golden
compara byte a byte -- declarado aqui para ninguém contar com o que não existe.

COMO O DONO DEVOLVE CORREÇÃO. Cada caixa é editável; o botão "exportar correções" baixa
`correcoes-en-US.json` com `{chave: texto}` SÓ do que mudou, montado pelo JavaScript da própria
página, sem rede. O arquivo volta ao construtor, que aplica, regera os vetores, o anti-vazamento e
o golden, e devolve o diff das frases.

USO:

    python scripts/revisao_do_catalogo.py --en <catalogo en-US.json> --saida <arquivo .html>

`--en` existe porque a página precisa ser gerada ANTES de o catálogo inglês entrar no repositório:
é a revisão que decide se ele entra. Sem `--en`, o script usa o catálogo da pasta do produto.
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ / "src") not in sys.path:
    sys.path.insert(0, str(RAIZ / "src"))
if str(RAIZ / "tests") not in sys.path:
    sys.path.insert(0, str(RAIZ / "tests"))

from safe_analytics import formato, mensagens  # noqa: E402

INGLES = "en-US"

# O teto de linhas por mensagem. Acima dele o corte e por COBERTURA e nunca pelo comeco da lista:
# veja `combinacoes_de_ramo`.
LIMITE_DE_LINHAS = 12

# AS FAMÍLIAS QUE AFIRMAM RESULTADO DE MÉTODO, com o nome do método. É aqui que a revisão demora:
# uma palavra trocada muda o que a frase afirma sobre a estatística, e nenhum teste deste
# repositório sabe disso. O prefixo é comparado por `startswith`, então família nova entra pela
# chave e não por uma segunda lista.
METODO_POR_FAMILIA = {
    "negocio.correlacao.": "Spearman (correlação de postos) e intervalo de 95%",
    "negocio.atraso_nota.correlacao": "Spearman (correlação de postos)",
    "negocio.forca.": "faixa de força da correlação de Spearman",
    "negocio.tendencia.": "Theil-Sen (inclinação robusta) com confirmação de tendência",
    "negocio.projecao.": "tendência linear ou sazonal, com faixa de previsão",
    "negocio.termos.": "teste t de Welch (p-valor)",
    "nivel.": "Spearman por lugar, com controle por UF e corte de robustez",
    "painel.legenda.margem": "margem de erro de 95%",
    "painel.correlacao.": "Spearman (correlação de postos)",
    "painel.nivel.": "Spearman por lugar, com controle por UF",
    "resumo.grupos_pequenos.": "mínimo de grupo (proteção de grupos pequenos)",
    "sigilo.": "mínimo de grupo (proteção de grupos pequenos)",
}

# A ORDEM DE LEITURA, por família. É a ordem em que o documento imprime, e não a alfabética: o dono
# lê a página do começo ao fim, e a tabela tem de acompanhar. Família que não esteja aqui vai para o
# fim, em ordem alfabética, e o teste de completude da própria página o diz.
ORDEM_DAS_FAMILIAS = (
    "resumo.secao.", "resumo.tema.", "resumo.credito.", "resumo.objetivo", "resumo.periodo.",
    "resumo.conclusao.", "resumo.atencao", "resumo.comentario_do_analista",
    "negocio.tendencia.", "negocio.concentracao.", "negocio.categorias.", "negocio.abc.",
    "negocio.correlacao.", "negocio.atraso_nota.", "negocio.regiao_atraso.", "negocio.frete.",
    "negocio.perdas.", "negocio.recompra.", "negocio.rfm.", "negocio.projecao.", "negocio.termos.",
    "negocio.entidade.", "negocio.forca.", "negocio.grande.", "negocio.dinheiro",
    "negocio.limite.", "negocio.papel.",
    "nivel.conclusao.", "nivel.o_que.", "nivel.foco.", "nivel.robustez.", "nivel.aviso_tamanho",
    "nivel.limite_pessoas", "nivel.campo.", "nivel.por_mil.", "nivel.rotulo.",
    "resumo.indicadores.", "resumo.variacao.", "resumo.base.", "resumo.higienizacao.",
    "resumo.protecao.", "resumo.grupos_pequenos.", "resumo.hash_da_fonte", "resumo.nota",
    "resumo.rodape.", "painel.", "rotulos.coluna.", "rotulos.palavra.", "rotulos.moldura.",
    "rotulos.preposicao.", "enum.", "periodo.", "lista.", "marca.", "sigilo.",
)


def metodo_da_chave(chave: str) -> str:
    """O método que a frase afirma, ou texto vazio. Prefixo mais longo vence."""
    casados = [prefixo for prefixo in METODO_POR_FAMILIA if chave.startswith(prefixo)]
    return METODO_POR_FAMILIA[max(casados, key=len)] if casados else ""


def posicao_na_ordem(chave: str) -> tuple:
    """A posição da chave na ordem de leitura. Chave de família não declarada vai para o fim."""
    casados = [prefixo for prefixo in ORDEM_DAS_FAMILIAS if chave.startswith(prefixo)]
    if not casados:
        return (len(ORDEM_DAS_FAMILIAS), chave)
    escolhido = max(casados, key=len)
    return (ORDEM_DAS_FAMILIAS.index(escolhido), chave)


# ------------------------------------------------------------------------------------------------
# OS ARGUMENTOS DE EXEMPLO. Sintéticos, declarados, e escolhidos no LIMITE de cada ramo.
#
# O limite é o que o plano pede e é onde o erro aparece: correlação negativa, inclinação zero, taxa
# de 100%. Número redondo (`1.234,56`) esconde erro de convenção; número com quatro dígitos e uma
# casa, não.
# ------------------------------------------------------------------------------------------------
EXEMPLOS_POR_NOME = {
    "dado_categoria": "cama_mesa_banho", "dado_par": "price x freight_value",
    "dado_medida": "review_score", "dado_tema": "atraso", "dado_regiao": "SP",
    "dado_status": "canceled", "dado_moeda": "R$", "dado_produto": "Safe Analytics",
    "dado_empresa": "EMPRESA_SINTETICA_Y", "dado_parte": "CARGO_SINTETICO_X",
    "dado_titulo": "Cancellations consume a relevant share of sales",
    "dado_campo": "codigo_municipio", "dado_esquerda": "pib_per_capita",
    "dado_direita": "n_anuncios", "dado_nivel": "municipality", "dado_nome": "populacao",
    "dado_texto": "Registros", "dado_fonte": "ibge", "dado_resto": "populacao",
    "dado_comparacao": "jan/2025 a jun/2025", "dado_sentido": "melhorou",
}
# Os `msg_*` são frases montadas por OUTRA chave e chegam prontas. O exemplo mostra uma frase
# plausível do próprio catálogo, para o dono ver a costura e não um marcador.
EXEMPLOS_DE_MENSAGEM = {
    "msg_entidade": ("produtos", "products"),
    "msg_forca": ("moderada", "moderate"),
    "msg_lideres": ("cama_mesa_banho, beleza_saude e esporte_lazer",
                    "cama_mesa_banho, beleza_saude and esporte_lazer"),
    "msg_medidas": ("freight_value (0,31), price (0,18)", "freight_value (0.31), price (0.18)"),
    "msg_margem": ("", ""),
    "msg_seguintes": ("", ""),
    "msg_colunas": ("nota, frete", "score, freight"),
    "msg_janela": ("jan/2025 a dez/2025", "Jan/2025 to Dec/2025"),
    "msg_medio": ("R$ 1.234,5 mil", "R$ 1,234.5 thousand"),
    "msg_minimo": ("R$ 1.100,0 mil", "R$ 1,100.0 thousand"),
    "msg_maximo": ("R$ 1.370,0 mil", "R$ 1,370.0 thousand"),
    "msg_valor": ("1.234,5", "1,234.5"),
    "msg_unidade": ("pedidos", "orders"),
    "msg_medida": ("Faturamento", "Revenue"),
    "msg_recente": ("jul/2025 a dez/2025", "Jul/2025 to Dec/2025"),
    "msg_anterior": ("jan/2025 a jun/2025", "Jan/2025 to Jun/2025"),
    "msg_frete": ("", ""),
    "msg_perdidos": ("canceled, unavailable", "canceled, unavailable"),
    "msg_itens": ("12 grafias unificadas", "12 spellings unified"),
    "msg_extras": ("", ""),
    "msg_detalhe": ("mascarar em 2 coluna(s)", "mask in 2 column(s)"),
    "msg_apelidos": ("ibge, tse", "ibge, tse"),
    "msg_aviso": ("", ""),
    "msg_analista": ("PESSOA_SINTETICA_Z", "PESSOA_SINTETICA_Z"),
    "msg_variacao": ("14.774,7%", "14,774.7%"),
    "msg_valor_p": ("menor que 0,001", "less than 0.001"),
    "msg_nivel": ("municipality", "municipality"),
    "msg_limite": ("", ""),
    "msg_veredito": ("a relação se mantém", "the relationship holds"),
    "msg_regioes": ("RR (42,0%), AP (38,1%)", "RR (42.0%), AP (38.1%)"),
    "msg_inicio": ("jan/2025", "Jan/2025"),
    "msg_fim": ("dez/2025", "Dec/2025"),
    "msg_mes": ("nov", "Nov"),
    "msg_itens_extra": ("", ""),
    "msg_rotulo": ("Frete", "Freight"),
}
# Os `num_*` chegam JÁ FORMATADOS pelo idioma (é a regra do módulo: a mensagem recebe texto). O
# exemplo formata o mesmo valor nos dois idiomas, e é essa diferença que mostra a convenção.
VALORES_DE_NUMERO = {
    "num_quantidade": (14774.7, 1), "num_total": (5570.0, 0), "num_itens": (1114.0, 0),
    "num_valor": (-0.87, 2), "num_registros": (9876.0, 0), "num_minimo": (-0.95, 2),
    "num_maximo": (-0.71, 2), "num_fatia": (20.0, 1), "num_faturamento": (80.0, 1),
    "num_fatia_c": (50.0, 1), "num_faturamento_c": (5.0, 1), "num_taxa": (100.0, 1),
    "num_no_prazo": (4.6, 1), "num_com_atraso": (2.1, 1), "num_geral": (4.2, 1),
    "num_participacao": (62.5, 1), "num_maiores": (10.0, 0), "num_meses": (12.0, 0),
    "num_variacao": (0.0, 3), "num_crescimento": (14.8, 1), "num_clientes": (1234.0, 0),
    "num_dias": (180.0, 0), "num_fieis": (3.0, 1), "num_tipico": (45.0, 0),
    "num_recompras": (75.0, 1), "num_media": (2.3, 1), "num_quarto": (31.4, 1),
    "num_corte": (54.9, 2), "num_lugares": (1234.0, 0), "num_rho": (-0.87, 2),
    "num_dentro": (-0.12, 2), "num_de": (-0.95, 2), "num_ate": (-0.71, 2),
    "num_solido": (-0.64, 2), "num_escala": (5.0, 0), "num_numero": (1.0, 0),
    "num_ano": (2025.0, 0), "num_versao": (3.0, 0), "num_regras": (1.0, 0),
    "num_alterados": (1234.0, 0), "num_excluidos": (0.0, 0), "num_ajustados": (4321.0, 0),
    "num_convertidas": (7.0, 0), "num_duplicatas": (0.0, 0), "num_momento": (0.0, 0),
    "num_carimbo": (0.0, 0),
}
# Dois `num_*` não são número: eles carregam carimbo e momento, que `formato` escreve por padrão de
# data. Declarados aqui em vez de virarem `0`.
CARIMBOS = {"num_carimbo": "2026-12-31 23:45:07", "num_momento": "31/12/2026 23:45"}
CARIMBOS_EN = {"num_carimbo": "2026-12-31 23:45:07", "num_momento": "12/31/2026 23:45"}
# `cod_*` sem ramo é código cru que a mensagem imprime como texto.
EXEMPLOS_DE_CODIGO = {"cod_hash": "3f2a9c1b", "cod_acao": "Mascarar"}

# O MESMO NOME DE ARGUMENTO SIGNIFICA COISAS DIFERENTES EM CHAVES DIFERENTES, e isso é medida e não
# suposição: `num_minimo` é o limite inferior do intervalo de confiança em `negocio.correlacao.margem`
# (−0,95) e é o MÍNIMO DE REGISTROS DE UM GRUPO em `resumo.grupos_pequenos.aviso` e em `sigilo.nota`.
# Com um valor só, a página mostrava "fewer than -0.95 records" ao dono -- frase sem sentido que
# distrai de exatamente o que ele foi chamado para conferir.
#
# A sobrescrita é POR CHAVE E POR NOME, e vale para as duas colunas de exemplo. Ela não some com o
# problema geral (nome de argumento que significa duas coisas), que é do produto e não desta página;
# ela só impede que a página invente frase absurda onde o significado é conhecido.
EXEMPLOS_POR_CHAVE = {
    ("resumo.grupos_pequenos.aviso", "num_minimo"): (10.0, 0),
    ("sigilo.nota", "num_minimo"): (10.0, 0),
    ("nivel.o_que.robustez", "num_minimo"): (30.0, 0),
    ("painel.nivel.ranking.titulo", "num_minimo"): (30.0, 0),
    ("negocio.regiao_atraso.limite", "num_minimo"): (30.0, 0),
    # O NÚMERO MOSTRADO TEM DE CONCORDAR COM O RAMO. Nestas duas chaves, quem escolhe o ramo é
    # `n_total` e quem aparece na frase é outro argumento: com um valor fixo, a linha do ramo `one`
    # saía "3 group has" e "12 row", e o dono leria uma frase que o produto nunca imprime. O valor
    # é dado por ramo, e a página escolhe junto com o ramo.
    ("resumo.grupos_pequenos.aviso", "num_quantidade"): {"one": (1.0, 0), "other": (3.0, 0)},
    ("sigilo.nota", "num_total"): {"one": (1.0, 0), "other": (12.0, 0)},
}


def _argumentos(nos: list, idioma: str, ramos: dict, chave: str = "") -> dict:
    """Os argumentos de exemplo desta mensagem, no idioma pedido e com os ramos escolhidos."""
    args: dict = {}

    def andar(lista: list) -> None:
        for no in lista:
            if isinstance(no, mensagens._Argumento):
                args[no.nome] = _valor_de_exemplo(no.nome, idioma, chave, ramos)
            elif isinstance(no, mensagens._Contagem):
                args[no.nome] = 1 if ramos.get(no.nome) == "one" else 2
            elif isinstance(no, mensagens._Plural):
                args[no.nome] = 1 if ramos.get(no.nome) == "one" else 2
                andar(no.ramos[ramos.get(no.nome, "other")])
            elif isinstance(no, mensagens._Selecao):
                escolhido = ramos.get(no.nome, "other")
                args[no.nome] = escolhido
                andar(no.ramos[escolhido])

    andar(nos)
    return args


def _valor_de_exemplo(nome: str, idioma: str, chave: str = "", ramos: dict | None = None):
    if (chave, nome) in EXEMPLOS_POR_CHAVE:
        escolhido = EXEMPLOS_POR_CHAVE[(chave, nome)]
        if isinstance(escolhido, dict):
            ramo = "one" if "one" in (ramos or {}).values() else "other"
            escolhido = escolhido[ramo]
        valor, casas = escolhido
        return formato.numero(valor, casas, idioma=idioma)
    if nome in CARIMBOS:
        return (CARIMBOS_EN if idioma == INGLES else CARIMBOS)[nome]
    if nome in VALORES_DE_NUMERO:
        valor, casas = VALORES_DE_NUMERO[nome]
        texto = formato.numero(valor, casas, idioma=idioma)
        return f"{texto}%" if nome in ("num_taxa", "num_fatia", "num_faturamento", "num_fatia_c",
                                       "num_faturamento_c", "num_participacao", "num_quarto",
                                       "num_fieis", "num_recompras", "num_crescimento") else texto
    if nome in EXEMPLOS_DE_MENSAGEM:
        pt, en = EXEMPLOS_DE_MENSAGEM[nome]
        return en if idioma == INGLES else pt
    if nome in EXEMPLOS_DE_CODIGO:
        return EXEMPLOS_DE_CODIGO[nome]
    if nome in EXEMPLOS_POR_NOME:
        return EXEMPLOS_POR_NOME[nome]
    # Nome que ninguem declarou aparece COMO NOME, e de proposito: marcador silencioso faria a
    # revisao acontecer sobre frase que nao e a frase do produto.
    return f"<{nome}>"


def combinacoes_de_ramo(nos: list) -> list[dict]:
    """Uma escolha por ramo, para a tabela ter uma linha por ramo e nao uma por mensagem.

    E dentro do ramo que a frase muda de sentido ("estão em alta" x "pararam de crescer"), e e la
    que a traducao erra sem ninguem ver.
    """
    escolhas: list[tuple[str, tuple]] = []

    def andar(lista: list) -> None:
        for no in lista:
            if isinstance(no, (mensagens._Plural, mensagens._Selecao)):
                escolhas.append((no.nome, tuple(no.ramos)))
                for corpo in no.ramos.values():
                    andar(corpo)

    andar(nos)
    if not escolhas:
        return [{}]
    combinacoes: list[dict] = [{}]
    for nome, ramos in escolhas:
        combinacoes = [{**parcial, nome: ramo} for parcial in combinacoes for ramo in ramos]
    if len(combinacoes) <= LIMITE_DE_LINHAS:
        return combinacoes
    # EXPLOSAO COMBINATORIA NAO AJUDA NINGUEM A REVISAR, mas CORTAR PELO COMECO PERDE RAMO: o corte
    # ingenuo (`[:12]`) apagava ramos inteiros de mensagem aninhada, e ramo que nao aparece na
    # pagina e ramo que o dono nao revisa. Entao o corte e por COBERTURA: escolhe-se o menor
    # conjunto em que cada valor de cada ramo aparece ao menos uma vez.
    faltando = {(nome, ramo) for nome, ramos in escolhas for ramo in ramos}
    escolhidas: list[dict] = []
    for combinacao in combinacoes:
        cobre = {(nome, ramo) for nome, ramo in combinacao.items()} & faltando
        if cobre:
            escolhidas.append(combinacao)
            faltando -= cobre
        if not faltando:
            break
    return escolhidas


def linhas_da_tabela(pt: dict, en: dict) -> list[dict]:
    """Uma linha por chave e por combinacao de ramo, na ordem de leitura do documento."""
    linhas = []
    for chave in sorted(pt, key=posicao_na_ordem):
        nos_pt = mensagens.analisar(pt[chave])
        nos_en = mensagens.analisar(en[chave])
        for ramos in combinacoes_de_ramo(nos_pt):
            try:
                exemplo_pt = mensagens._render(nos_pt, _argumentos(nos_pt, "pt-BR", ramos, chave),
                                               "pt-BR", chave)
                exemplo_en = mensagens._render(nos_en, _argumentos(nos_en, INGLES, ramos, chave),
                                               INGLES, chave)
            except Exception as erro:  # noqa: BLE001
                exemplo_pt = exemplo_en = f"[nao foi possivel interpolar: {erro}]"
            linhas.append({
                "chave": chave, "ramos": ramos, "pt": pt[chave], "en": en[chave],
                "exemplo_pt": exemplo_pt, "exemplo_en": exemplo_en,
                "metodo": metodo_da_chave(chave),
            })
    return linhas


# ------------------------------------------------------------------------------------------------
# OS DOCUMENTOS INTEIROS, lado a lado
# ------------------------------------------------------------------------------------------------

def documentos_lado_a_lado(catalogo_en: mensagens.Catalogo) -> dict[str, tuple[list, list]]:
    """O texto dos resumos das seis bases do golden, em ingles e em portugues, na ordem do documento.

    Gerado pelo CAMINHO DO PRODUTO e lido pelo extrator do golden -- a mesma sequencia que o golden
    compara byte a byte. Nenhum dado real: as seis bases sao sinteticas.
    """
    import tempfile

    from _pytest.monkeypatch import MonkeyPatch  # so em desenvolvimento; a pagina e ferramenta

    import test_resumo_em_pseudo_idioma as pseudo

    saida: dict[str, tuple[list, list]] = {}
    for idioma, catalogo in ((INGLES, catalogo_en), ("pt-BR", None)):
        patch = MonkeyPatch()
        if catalogo is not None:
            patch.setitem(mensagens.CATALOGOS, idioma, catalogo)
        try:
            geracoes = pseudo._gerar(patch, Path(tempfile.mkdtemp()), idioma)
        finally:
            patch.undo()
        for nome, geracao in geracoes.items():
            texto = [linha.split("\t", 1)[1] for linha in geracao.nos["docx"]]
            antes = saida.get(nome, ([], []))
            saida[nome] = (texto, antes[1]) if idioma == INGLES else (antes[0], texto)
    return saida


# ------------------------------------------------------------------------------------------------
# A PAGINA. Sem rede, sem script de fora, sem imagem de fora.
# ------------------------------------------------------------------------------------------------

ESTILO = """
:root { color-scheme: light; }
body { font: 14px/1.5 system-ui, -apple-system, Segoe UI, Roboto, sans-serif; margin: 0;
       background: #fbfbfa; color: #1a1a1a; }
header { padding: 24px 32px; background: #fff; border-bottom: 1px solid #e3e3e0; position: sticky;
         top: 0; z-index: 5; }
h1 { margin: 0 0 6px; font-size: 20px; }
.sub { color: #555; font-size: 13px; max-width: 70ch; }
main { padding: 0 32px 64px; }
section { margin-top: 32px; }
h2 { font-size: 16px; border-bottom: 1px solid #e3e3e0; padding-bottom: 6px; }
table { border-collapse: collapse; width: 100%; font-size: 13px; }
th, td { border: 1px solid #e3e3e0; padding: 8px 10px; vertical-align: top; text-align: left; }
th { background: #f2f2ef; position: sticky; top: 88px; }
td.chave { font-family: ui-monospace, Consolas, monospace; font-size: 12px; white-space: nowrap; }
td.pt { color: #444; }
textarea { width: 100%; min-height: 3.2em; font: inherit; border: 1px solid #d5d5d1;
           border-radius: 4px; padding: 6px; background: #fff; resize: vertical; }
textarea.mudou { border-color: #b26b00; background: #fffaf0; }
.ramo { font-family: ui-monospace, Consolas, monospace; font-size: 11px; color: #70708c; }
.metodo { display: inline-block; font-size: 11px; background: #eef2ff; color: #2b3a7a;
          border-radius: 3px; padding: 1px 6px; margin-top: 4px; }
.exemplo { font-size: 12px; background: #f7f7f5; border-radius: 4px; padding: 6px 8px; }
.docs { display: grid; grid-template-columns: 1fr 1fr; gap: 0 16px; font-size: 12px; }
.docs div { border: 1px solid #e3e3e0; padding: 10px 12px; background: #fff; overflow-x: auto; }
.docs p { margin: 0 0 4px; white-space: pre-wrap; }
.barra { padding: 12px 32px; background: #1a1a1a; color: #fff; position: sticky; bottom: 0;
         display: flex; gap: 16px; align-items: center; }
button { font: inherit; padding: 8px 16px; border-radius: 4px; border: 0; background: #fff;
         color: #1a1a1a; cursor: pointer; }
.contagem { font-variant-numeric: tabular-nums; }
"""

SCRIPT = """
const mudadas = () => {
  const fora = {};
  for (const campo of document.querySelectorAll("textarea[data-chave]")) {
    const atual = campo.value;
    const original = campo.dataset.original;
    campo.classList.toggle("mudou", atual !== original);
    if (atual !== original) fora[campo.dataset.chave] = atual;
  }
  return fora;
};
const atualizar = () => {
  const fora = mudadas();
  document.getElementById("contagem").textContent = Object.keys(fora).length;
};
document.addEventListener("input", (evento) => {
  if (evento.target.matches("textarea[data-chave]")) atualizar();
});
document.getElementById("exportar").addEventListener("click", () => {
  const fora = mudadas();
  const blob = new Blob([JSON.stringify(fora, null, 2)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "correcoes-en-US.json";
  link.click();
  URL.revokeObjectURL(link.href);
});
atualizar();
"""


def _esc(texto: str) -> str:
    return html.escape(texto, quote=True)


def montar_pagina(linhas: list[dict], documentos: dict, total_de_chaves: int) -> str:
    partes = ["<!doctype html>", '<html lang="pt-BR">', "<head>",
              '<meta charset="utf-8">',
              '<meta name="viewport" content="width=device-width, initial-scale=1">',
              "<title>Revisão do catálogo en-US — resumo executivo</title>",
              f"<style>{ESTILO}</style>", "</head>", "<body>"]
    partes.append(
        "<header><h1>Revisão do catálogo <code>en-US</code></h1>"
        f'<p class="sub">{total_de_chaves} chaves, uma linha por ramo de <code>plural</code> e de '
        "<code>select</code>. A caixa de cada linha é editável; o botão no rodapé baixa um JSON só "
        "com o que mudou, montado nesta página, sem rede. Os exemplos usam argumentos sintéticos "
        "escolhidos no <strong>limite</strong> de cada ramo (correlação negativa, inclinação zero, "
        "taxa de 100%) e nenhum dado real. Mensagem com muitos ramos tem a tabela cortada em 12 "
        "linhas, por legibilidade.</p></header>")
    partes.append("<main>")

    partes.append('<section><h2>Frase por frase</h2><table><thead><tr>'
                  "<th>Chave</th><th>Português</th><th>Inglês (editável)</th>"
                  "<th>Exemplo em português</th><th>Exemplo em inglês</th>"
                  "</tr></thead><tbody>")
    vistas: set[str] = set()
    for linha in linhas:
        chave = linha["chave"]
        ramo = ", ".join(f"{nome}={valor}" for nome, valor in sorted(linha["ramos"].items()))
        primeira = chave not in vistas
        vistas.add(chave)
        caixa = (f'<textarea data-chave="{_esc(chave)}" data-original="{_esc(linha["en"])}" '
                 f'>{_esc(linha["en"])}</textarea>' if primeira
                 else f'<span class="pt">{_esc(linha["en"])}</span>')
        metodo = (f'<span class="metodo">estatística · {_esc(linha["metodo"])}</span>'
                  if linha["metodo"] else "")
        partes.append(
            f'<tr><td class="chave">{_esc(chave)}'
            + (f'<div class="ramo">{_esc(ramo)}</div>' if ramo else "")
            + metodo
            + f'</td><td class="pt">{_esc(linha["pt"])}</td><td>{caixa}</td>'
            + f'<td class="exemplo">{_esc(linha["exemplo_pt"])}</td>'
            + f'<td class="exemplo">{_esc(linha["exemplo_en"])}</td></tr>')
    partes.append("</tbody></table></section>")

    for nome, (ingles, portugues) in sorted(documentos.items()):
        partes.append(f"<section><h2>Resumo executivo da base <code>{_esc(nome)}</code></h2>"
                      '<div class="docs"><div><strong>Inglês</strong>')
        partes.extend(f"<p>{_esc(item)}</p>" for item in ingles)
        partes.append("</div><div><strong>Português (como está hoje)</strong>")
        partes.extend(f"<p>{_esc(item)}</p>" for item in portugues)
        partes.append("</div></div></section>")

    partes.append("</main>")
    partes.append('<div class="barra"><button id="exportar">exportar correções</button>'
                  '<span><span class="contagem" id="contagem">0</span> frase(s) alterada(s)</span>'
                  "</div>")
    partes.append(f"<script>{SCRIPT}</script>")
    partes.append("</body></html>")
    return "\n".join(partes)


def main(argv: list[str] | None = None) -> int:
    analisador = argparse.ArgumentParser(description=__doc__)
    analisador.add_argument("--en", type=Path, default=None,
                            help="o catalogo en-US.json a revisar (padrao: o da pasta do produto)")
    analisador.add_argument("--saida", type=Path, required=True, help="o arquivo .html a gravar")
    analisador.add_argument("--sem-documentos", action="store_true",
                            help="so a tabela, sem gerar os seis resumos (mais rapido)")
    opcoes = analisador.parse_args(argv)

    caminho = opcoes.en or (mensagens.PASTA_DOS_CATALOGOS / f"{INGLES}.json")
    if not caminho.exists():
        print(f"catalogo ingles nao encontrado em {caminho.name}; passe --en", file=sys.stderr)
        return 2
    dados = json.loads(caminho.read_text(encoding="utf-8"))
    catalogo_en = mensagens.Catalogo(INGLES, dict(dados["mensagens"]), dict(dados["pendentes"]))
    pt = mensagens.CATALOGOS["pt-BR"].mensagens

    faltando = sorted(set(pt) - set(catalogo_en.mensagens))
    sobrando = sorted(set(catalogo_en.mensagens) - set(pt))
    if faltando or sobrando:
        print(f"o catalogo ingles nao tem as mesmas chaves do portugues: "
              f"{len(faltando)} faltando, {len(sobrando)} sobrando", file=sys.stderr)
        return 3

    linhas = linhas_da_tabela(pt, catalogo_en.mensagens)
    documentos = {} if opcoes.sem_documentos else documentos_lado_a_lado(catalogo_en)
    pagina = montar_pagina(linhas, documentos, len(pt))
    opcoes.saida.parent.mkdir(parents=True, exist_ok=True)
    opcoes.saida.write_text(pagina, encoding="utf-8", newline="\n")
    print(f"{len(linhas)} linha(s) de {len(pt)} chave(s), {len(documentos)} base(s), "
          f"{len(pagina)} caracteres")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
