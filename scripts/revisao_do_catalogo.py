"""Gera a pagina de revisao do catalogo em ingles: uma linha por chave, para o dono ler e corrigir.

PARA QUE SERVE. A tradução do resumo executivo não pode ser aceita por "parece certo": frase certa
de gramática e torta de estatística passa em todo teste que este repositório tem. O que só o olho
do dono pega é "moderate correlation" onde o método diz outra coisa, "trend" onde a inclinação não
foi confirmada, "average" onde o produto calcula mediana. Então o catálogo inglês entra em revisão
HUMANA antes de virar golden, e esta página é o que ele abre.

O QUE A PÁGINA É. Um arquivo HTML local, sozinho, sem rede e sem script de fora -- a varredura
`_externos` de `tests/test_sigilo.py` aplicada a ele tem de dar vazio, e é por isso que não há
`<link>`, `<img src=//...>` nem `fetch`. O estilo e o JavaScript são inline, e as imagens das páginas
são `data:` embutido -- há imagem na página, e nenhuma dela vem de fora. Nenhum dado real: os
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

E TAMBÉM A IMAGEM DE CADA PÁGINA DO PDF, lado a lado, inglês à esquerda e português à direita. São
19 pares e 38 imagens nas seis bases, embutidas como `data:` e não como requisição. O texto extraído
cobre a frase e a ordem; a imagem cobre o que só aparece com a página inteira diante do olho — fluxo
de uma seção para a outra, a mesma palavra repetida em parágrafos vizinhos, registro que muda do
título para a legenda.

**ESTE PARÁGRAFO ESTAVA ERRADO** até a rodada 1 da auditoria: ele dizia "POR QUE TEXTO E NÃO IMAGEM"
e afirmava que o repositório não tem rasterizador — e o mesmo arquivo, no mesmo head, rasteriza e
embute. Ficou da versão anterior a as folhas entrarem. A varredura que a auditoria pediu achou mais
duas ocorrências da mesma afirmação envelhecida neste arquivo, e as três estão corrigidas abaixo.

O RASTERIZADOR CONTINUA FORA DO `pyproject.toml`, e isso não mudou: a regra que mantém `pypdf` fora
vale, porque esta página não é teste nem produto. Quem gera instala `pypdfium2` no próprio ambiente;
sem ele a página sai com a tabela e os textos e SEM as imagens, dizendo na própria página que faltam.
Veja `paginas_renderizadas`.

COMO O DONO DEVOLVE CORREÇÃO. Cada caixa é editável; o botão "exportar correções" baixa
`correcoes-en-US.json` com `{chave: texto}` SÓ do que mudou, montado pelo JavaScript da própria
página, sem rede. O arquivo volta ao construtor, que aplica, regera os vetores, o anti-vazamento e
o golden, e devolve o diff das frases.

USO:

    python scripts/revisao_do_catalogo.py --en <catalogo en-US.json> --saida <arquivo .html>

`--en` nasceu porque a página precisava ser gerada ANTES de o catálogo inglês entrar no repositório
— era a revisão que decidia se ele entrava. **Essa razão venceu**: o dono aprovou e o `en-US.json`
está na árvore, então o uso normal é SEM `--en`, lendo o catálogo da pasta do produto. A opção fica
para o próximo idioma, que vai passar pela mesma porta, e para regerar a página a partir de um
catálogo candidato sem tocar no que está entregue.
"""

from __future__ import annotations

import argparse
import ast
import base64
import html
import json
import re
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

# ------------------------------------------------------------------------------------------------
# O ESTADO DE MILHAR DO EXEMPLO VEM DO PRODUTO, E NÃO DESTA PÁGINA
#
# O DEFEITO QUE ESTE BLOCO CONSERTA, medido e não suposto. A coluna de exemplo escrevia o número
# chamando `formato.numero(valor, casas, idioma=idioma)` **sem `milhar`**, isto é, no estado PADRÃO.
# Medido: o padrão AGRUPA nos dois idiomas (`2.025` em `pt-BR`, `2,025` em `en-US`), enquanto
# `formato.NUNCA` -- o estado que os quatro sítios do ano passam -- escreve `2025` nos dois. Então a
# página mostrava `nov/2.025` e `Nov/2,025` numa chave que o produto imprime `nov/2025` nos vinte
# entregáveis que ela alcança. Era defeito DA PÁGINA, e página de revisão que mostra frase diferente
# da que o produto imprime gasta a única revisão humana que este passo tem.
#
# POR QUE DERIVADO E NÃO DECLARADO À MÃO. Uma linha `("periodo.rotulo_do_mes", "num_ano"): NUNCA`
# consertaria o caso de hoje e envelheceria calada: o dia em que um sítio do produto trocar de estado,
# a página voltaria a mostrar outra frase. Derivando das chamadas do próprio produto, ela acompanha.
# Medido nesta árvore: três pares são deriváveis e NENHUM é ambíguo.
#
# O QUE A DERIVAÇÃO NÃO ALCANÇA, dito para ninguém contar com o que não existe: argumento que o
# produto monta por `str(...)` em vez de por `formato.numero(...)` não tem estado literal para ler --
# são os onze de `SENTIDO_DO_ARGUMENTO_VIVO` em `tests/test_catalogo_do_resumo.py`, que a PR C ainda
# vai consertar. Esses caem no padrão declarado abaixo.
# ------------------------------------------------------------------------------------------------

# O estado do exemplo quando o produto não tem chamada literal para ler. `False` é o estado de
# GRANDEZA: em português escreve exatamente o texto de hoje e em inglês agrupa pela convenção, que é
# o que a decisão 2 do dono quer para grandeza. Designação sem chamada literal fica neste padrão e
# aparece na página como o produto a imprime hoje -- inclusive o defeito, se houver.
MILHAR_PADRAO_DO_EXEMPLO = False

CHAMADAS_DE_MENSAGEM = ("especificacao", "t", "renderizar")
CHAMADAS_DE_FORMATO = ("numero", "percentual", "inteiro")


def estados_de_milhar_do_produto() -> dict[tuple[str, str], object]:
    """O estado de `milhar` que o PRODUTO passa a cada `(chave, argumento)`, derivado por `ast`.

    Par com mais de um estado no fonte fica FORA do mapa, de propósito: dois sítios que discordam são
    notícia do produto, e a página não escolhe por eles -- ela cai no padrão e o diz no aviso.
    """
    achados: dict[tuple[str, str], set] = {}
    for caminho in sorted((RAIZ / "src" / "safe_analytics").glob("*.py")):
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call) or not no.args:
                continue
            if getattr(no.func, "attr", getattr(no.func, "id", "")) not in CHAMADAS_DE_MENSAGEM:
                continue
            primeiro = no.args[0]
            if not (isinstance(primeiro, ast.Constant) and isinstance(primeiro.value, str)):
                continue
            for kw in no.keywords:
                if not (kw.arg or "").startswith("num_") or not isinstance(kw.value, ast.Call):
                    continue
                alvo = getattr(kw.value.func, "attr", getattr(kw.value.func, "id", ""))
                if alvo not in CHAMADAS_DE_FORMATO:
                    continue
                bruto = next((k.value for k in kw.value.keywords if k.arg == "milhar"), None)
                estado = MILHAR_PADRAO_DO_EXEMPLO
                if isinstance(bruto, ast.Constant):
                    estado = bruto.value
                elif bruto is not None and ast.unparse(bruto).endswith("NUNCA"):
                    estado = formato.NUNCA
                achados.setdefault((primeiro.value, kw.arg), set()).add(estado)
    return {par: next(iter(estados)) for par, estados in achados.items() if len(estados) == 1}


ESTADOS_DE_MILHAR = estados_de_milhar_do_produto()


def milhar_do_exemplo(chave: str, nome: str):
    """O estado de milhar deste argumento NESTA chave. Do produto quando ele diz; padrão quando não."""
    return ESTADOS_DE_MILHAR.get((chave, nome), MILHAR_PADRAO_DO_EXEMPLO)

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
    milhar = milhar_do_exemplo(chave, nome)
    if (chave, nome) in EXEMPLOS_POR_CHAVE:
        escolhido = EXEMPLOS_POR_CHAVE[(chave, nome)]
        if isinstance(escolhido, dict):
            ramo = "one" if "one" in (ramos or {}).values() else "other"
            escolhido = escolhido[ramo]
        valor, casas = escolhido
        return formato.numero(valor, casas, milhar=milhar, idioma=idioma)
    if nome in CARIMBOS:
        return (CARIMBOS_EN if idioma == INGLES else CARIMBOS)[nome]
    if nome in VALORES_DE_NUMERO:
        valor, casas = VALORES_DE_NUMERO[nome]
        texto = formato.numero(valor, casas, milhar=milhar, idioma=idioma)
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
# AS PAGINAS RENDERIZADAS, lado a lado -- o que a tabela por frase NAO cobre
#
# A tabela mede FRASE: ela pega "moderate" onde o metodo diz outra coisa. O que ela nao pega e o que
# so aparece quando a pagina inteira esta diante do olho: fluxo de uma secao para a outra, a mesma
# palavra repetida tres vezes em paragrafos vizinhos, registro que muda do titulo para a legenda. E
# risco de segunda ordem, e a secao 5 do plano o cobre com a PAGINA RENDERIZADA, nao com a frase.
#
# O RASTERIZADOR E OPCIONAL E NAO E DEPENDENCIA DO PROJETO, e isso e deliberado. `pyproject.toml` NAO
# ganha entrada nenhuma: a regra do repositorio -- "o projeto nao tem `pypdf` e nao ganha dependencia
# por causa de teste" -- vale, e a pagina de revisao nao e teste nem produto, e um artefato
# DESCARTAVEL gerado fora da arvore. Quem gera a pagina instala `pypdfium2` no proprio ambiente; sem
# ele, a pagina sai COM a tabela e os textos e SEM as imagens, dizendo na propria pagina que elas
# faltam. Falhar seria pior: a tabela por frase e o nucleo da revisao e nao pode depender disto.
#
# E TUDO ACONTECE EM PASTA DESCARTAVEL FORA DA ARVORE: os PDFs sao gerados num diretorio temporario,
# rasterizados, e o diretorio e apagado. Nenhum entregavel e commitado, nenhum golden e gerado.
# ------------------------------------------------------------------------------------------------

# A escala e a paleta foram MEDIDAS, nao escolhidas por gosto: a 1.5 a pagina sai com 893x1263, que e
# legivel na tela; e a pagina mais pesada das 38 (a segunda da base `nivel`, cheia de grafico) cai de
# 257 KB em PNG direto para 81 KB com 128 cores, sem borrar o texto -- texto e preto sobre branco e
# nao sente a reducao de paleta, so o degrade de grafico sente.
ESCALA_DA_PAGINA = 1.5
CORES_DA_PAGINA = 128


def _rasterizador():
    """O rasterizador, se houver um no ambiente. `None` quando nao ha -- e isso nao e erro."""
    try:
        import pypdfium2
    except ImportError:
        return None
    return pypdfium2


def _png_da_pagina(pagina) -> bytes:
    """Uma pagina de PDF como PNG, com a paleta reduzida. Veja `ESCALA_DA_PAGINA`."""
    import io

    from PIL import Image

    imagem = pagina.render(scale=ESCALA_DA_PAGINA).to_pil().convert("RGB")
    reduzida = imagem.convert("P", palette=Image.ADAPTIVE, colors=CORES_DA_PAGINA)
    buffer = io.BytesIO()
    reduzida.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


def paginas_renderizadas(catalogo_en: mensagens.Catalogo) -> tuple[dict, list[str]]:
    """Os resumos em PDF das seis bases, pagina a pagina, nos dois idiomas. Devolve (paginas, avisos).

    O PAREAMENTO E POR INDICE DE PAGINA, e por isso a contagem de paginas dos dois idiomas tem de
    bater: parear a pagina 2 do ingles com a 3 do portugues mostraria ao dono uma comparacao que nao
    existe. Medido nesta arvore: as seis bases tem a MESMA contagem nos dois idiomas (4, 3, 3, 2, 4,
    3), o que ja e uma informacao para o dono -- a traducao nao mudou a paginacao. Se um dia nao
    bater, a divergencia entra como AVISO na propria pagina, em vez de virar pareamento errado.
    """
    import shutil
    import tempfile

    from _pytest.monkeypatch import MonkeyPatch  # so em desenvolvimento; a pagina e ferramenta

    import test_resumo_em_pseudo_idioma as pseudo

    pdfium = _rasterizador()
    if pdfium is None:
        return {}, ["Sem rasterizador de PDF no ambiente (`pypdfium2`): a pagina saiu com a tabela e "
                    "os textos, e SEM as imagens das paginas. Instale `pypdfium2` e gere de novo "
                    "para ter a leitura pagina a pagina."]

    por_idioma: dict[str, dict[str, list[bytes]]] = {}
    for idioma, catalogo in ((INGLES, catalogo_en), ("pt-BR", None)):
        descartavel = Path(tempfile.mkdtemp(prefix="revisao-"))
        patch = MonkeyPatch()
        if catalogo is not None:
            patch.setitem(mensagens.CATALOGOS, idioma, catalogo)
        try:
            pseudo._gerar(patch, descartavel, idioma)
            por_idioma[idioma] = {}
            for arquivo in sorted(descartavel.glob("*/saida/resumo.pdf")):
                documento = pdfium.PdfDocument(arquivo)
                por_idioma[idioma][arquivo.parent.parent.name] = [
                    _png_da_pagina(documento[n]) for n in range(len(documento))]
                documento.close()
        finally:
            patch.undo()
            shutil.rmtree(descartavel, ignore_errors=True)

    paginas: dict[str, list[tuple[bytes | None, bytes | None]]] = {}
    avisos: list[str] = []
    for base in sorted(set(por_idioma.get(INGLES, {})) | set(por_idioma.get("pt-BR", {}))):
        em_ingles = por_idioma.get(INGLES, {}).get(base, [])
        em_portugues = por_idioma.get("pt-BR", {}).get(base, [])
        if len(em_ingles) != len(em_portugues):
            avisos.append(
                f"A base `{base}` rendeu {len(em_ingles)} pagina(s) em ingles e "
                f"{len(em_portugues)} em portugues. As colunas desta base NAO estao pareadas pagina "
                f"a pagina, e a diferenca de paginacao e, ela propria, coisa a revisar.")
        total = max(len(em_ingles), len(em_portugues))
        paginas[base] = [(em_ingles[n] if n < len(em_ingles) else None,
                          em_portugues[n] if n < len(em_portugues) else None)
                         for n in range(total)]
    return paginas, avisos


# ------------------------------------------------------------------------------------------------
# A PAGINA. Sem rede, sem script de fora -- e com as imagens das paginas EMBUTIDAS em `data:`.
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
.folhas { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 16px; margin-top: 12px; }
.folhas figure { margin: 0; }
.folhas figcaption { font-size: 11px; color: #555; padding: 4px 0; }
.folhas img { width: 100%; height: auto; border: 1px solid #d5d5d1; background: #fff;
              box-shadow: 0 1px 3px rgba(0,0,0,.08); }
.folhas .vazio { border: 1px dashed #d5d5d1; min-height: 200px; display: flex; align-items: center;
                 justify-content: center; color: #888; font-size: 12px; padding: 12px; }
.aviso { background: #fff6e5; border: 1px solid #e3c98f; border-radius: 4px; padding: 10px 12px;
         margin: 12px 0; font-size: 13px; }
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


# ------------------------------------------------------------------------------------------------
# A CENA QUE ACENDE: ano agrupado na página gerada reprova a geração, nos DOIS idiomas.
#
# Ela existe porque este defeito já voltou uma vez por caminho diferente: a PR #23 consertou o ano
# nos quatro sítios do produto, os seis resumos foram recontados em zero, e a COLUNA DE EXEMPLO desta
# mesma página continuava imprimindo `nov/2.025` e `Nov/2,025` -- quem viu foi o Mestre, não o
# instrumento. Agora o instrumento vê: a geração varre a própria saída e RECUSA gravar se achar ano
# agrupado.
#
# O separador sai da CONVENÇÃO de cada idioma, não escrito à mão: idioma novo entra na varredura
# sozinho, e idioma que troque de separador é acompanhado.
# ------------------------------------------------------------------------------------------------

PREFIXO_DO_MES = "periodo.mes."


def _meses(catalogo: dict) -> list[str]:
    """Os doze tokens de mês deste catálogo, DERIVADOS das chaves `periodo.mes.*`.

    Derivados e não escritos à mão: o dono pode trocar `Jan` por `January` na revisão, e uma lista
    à mão deixaria a varredura cega justamente na forma que ele escolheu.
    """
    return [valor for chave, valor in catalogo.items()
            if chave.startswith(PREFIXO_DO_MES) and valor]


def anos_agrupados(pagina: str, catalogos: dict[str, dict]) -> dict[str, list[str]]:
    r"""As ocorrências de ANO com separador de milhar, por idioma. Vazio é o único resultado aceito.

    POR QUE PELA FORMA `mês/ano` E NÃO POR "QUALQUER NÚMERO DE QUATRO DÍGITOS AGRUPADO". A primeira
    versão desta varredura procurava `[12]<sep>\d{3}` na página inteira, e o controle negativo
    mostrou que ela acusava também `1,234`, `1,114`, `1,100` e `1,370` -- que são GRANDEZA e agrupam
    por decisão do dono. Guarda que reprova o certo acaba desligada; então ela procura a forma em que
    o ano de fato aparece, e os tokens de mês saem do catálogo de cada idioma.

    O que ela NÃO alcança, declarado: ano solto, fora da forma `mês/ano`. Hoje não existe nenhum --
    `periodo.rotulo_do_mes` é a única chave do catálogo com `num_ano`, medido por varredura de todo
    arquivo versionado, e é ela que compõe toda janela de período.
    """
    achados: dict[str, list[str]] = {}
    for idioma in ("pt-BR", INGLES):
        separador = re.escape(formato.CONVENCOES[idioma].milhar)
        meses = "|".join(re.escape(mes) for mes in _meses(catalogos[idioma]))
        padrao = re.compile(r"(?:" + meses + r")/[12]" + separador + r"[0-9]{3}(?![0-9])")
        achados[idioma] = sorted(set(padrao.findall(pagina)))
    return achados


def _esc(texto: str) -> str:
    return html.escape(texto, quote=True)


def montar_pagina(linhas: list[dict], documentos: dict, total_de_chaves: int,
                  paginas: dict | None = None, avisos: list[str] | None = None) -> str:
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
        "linhas, por legibilidade.</p>"
        '<p class="sub"><strong>O nome da análise não é traduzido, e isso é de propósito.</strong> '
        "Ele é <em>dado autoral</em> — quem cria a análise é quem o escreve —, e não texto do "
        "programa: se o analista chamar a análise de &ldquo;Vendas Q4 Nordeste&rdquo;, é assim que "
        "ela tem de aparecer no relatório em inglês. Nos resumos abaixo ele sai em português porque "
        "as bases de teste têm nome português, e isso é bom para a comparação: com as duas análises "
        "usando o mesmo nome, qualquer diferença entre o documento em português e o em inglês é de "
        "idioma e de mais nada. Vale o mesmo para o nome da empresa, o nome do analista e qualquer "
        "nome de coluna que o programa não reconheça.</p></header>")
    partes.append("<main>")
    for aviso in (avisos or []):
        partes.append(f'<div class="aviso">{_esc(aviso)}</div>')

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
        partes.append("</div></div>")
        folhas = (paginas or {}).get(nome) or []
        if folhas:
            partes.append(f"<h3>As {len(folhas)} página(s) do PDF, lado a lado</h3>"
                          '<div class="folhas">')
            for numero, (em_ingles, em_portugues) in enumerate(folhas, 1):
                for rotulo, png in (("Inglês", em_ingles), ("Português", em_portugues)):
                    legenda = f"{rotulo} — página {numero} de {len(folhas)}"
                    if png is None:
                        partes.append(f'<figure><figcaption>{_esc(legenda)}</figcaption>'
                                      '<div class="vazio">esta página não existe neste idioma</div>'
                                      "</figure>")
                        continue
                    dados = base64.b64encode(png).decode("ascii")
                    partes.append(f'<figure><figcaption>{_esc(legenda)}</figcaption>'
                                  f'<img alt="{_esc(legenda)}" src="data:image/png;base64,{dados}">'
                                  "</figure>")
            partes.append("</div>")
        partes.append("</section>")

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
                            help="so a tabela, sem gerar os seis resumos nem as imagens (mais rapido)")
    analisador.add_argument("--sem-imagens", action="store_true",
                            help="gera os textos dos seis resumos mas nao rasteriza as paginas")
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
    # `--sem-documentos` implica sem imagens: sem os PDFs nao ha pagina para rasterizar.
    if opcoes.sem_documentos or opcoes.sem_imagens:
        paginas, avisos = {}, []
    else:
        paginas, avisos = paginas_renderizadas(catalogo_en)
    pagina = montar_pagina(linhas, documentos, len(pt), paginas, avisos)

    # A RECUSA VEM ANTES DA GRAVACAO: pagina com ano agrupado nao chega ao dono.
    agrupados = anos_agrupados(pagina, {"pt-BR": pt, INGLES: catalogo_en.mensagens})
    if any(agrupados.values()):
        for idioma, achados in sorted(agrupados.items()):
            if achados:
                print(f"ano agrupado em {idioma}: {achados}", file=sys.stderr)
        print("a pagina NAO foi gravada: o ano nao agrupa em idioma nenhum, e a coluna de exemplo "
              "tem de mostrar a frase que o produto imprime", file=sys.stderr)
        return 4

    opcoes.saida.parent.mkdir(parents=True, exist_ok=True)
    opcoes.saida.write_text(pagina, encoding="utf-8", newline="\n")
    # DOIS numeros, porque sao duas coisas: cada PAR de pagina rende DUAS imagens (uma por idioma),
    # e dizer so um dos dois faria a prosa afirmar metade do que a pagina carrega.
    pares = sum(len(v) for v in paginas.values())
    imagens = sum(1 for v in paginas.values() for par in v for folha in par if folha is not None)
    print(f"{len(linhas)} linha(s) de {len(pt)} chave(s), {len(documentos)} base(s), "
          f"{pares} par(es) de pagina de PDF e {imagens} imagem(ns) embutida(s), "
          f"{len(pagina)} caracteres")
    for aviso in avisos:
        print(f"  aviso: {aviso}")
    print("ano agrupado na pagina inteira: "
          + ", ".join(f"{idioma} {len(a)}" for idioma, a in sorted(agrupados.items())))
    print(f"estados de milhar derivados do produto: {len(ESTADOS_DE_MILHAR)} par(es) -- "
          + ", ".join(f"{c}/{n}={e!r}" for (c, n), e in sorted(ESTADOS_DE_MILHAR.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
