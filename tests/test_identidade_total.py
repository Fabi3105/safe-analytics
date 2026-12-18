"""Identidade e TOTAL: o campo existe sempre, e valor gravado nao reconhecido nunca e benigno.

O buraco que este arquivo fecha foi medido, nao imaginado. `_derivar` so escrevia o campo de codigo
quando a tabela congelada reconhecia o valor gravado; quando nao reconhecia, a chave ficava
**ausente** -- nem `None`, ausente -- e ninguem era avisado. Tres danos, nenhum com teste vermelho:

  1. `export_dossier` em PDF **e** em DOCX estourando `KeyError: 'codigo'`, no caminho que entrega o
     documento ao auditor. Antes do passo 4 a mesma linha lia `status`, campo sempre presente: a PR
     trocou leitura total por leitura parcial.
  2. `reprodutibilidade.contagem` dizendo 1 painel divergente e `contagem_codigo` dizendo 0, lado a
     lado no mesmo dossie.
  3. o bloco "Como resolver a divergencia" desaparecendo da tela -- causa provavel, tamanho da
     diferenca e correcao.

`codigo: None` consertaria so o primeiro. Com `None`, `codigo == "divergente"` continua falso e os
outros dois ficam de pe: o painel continua deixando de bloquear, calado. Por isso a identidade e
total nos dois sentidos -- sempre escrita, e nunca benigna. O mecanismo esta em
`src/safe_analytics/identidade.py`.

## INVENTARIO DOS LEITORES, E DE ONDE VEM A GARANTIA DE PRESENCA DE CADA UM

A garantia vem de UM lugar: `service._normalizar_dossie`. Todo dossie que sai do `Service` passa por
ele -- `get_dossier`, `audit_overview` e `generate_dossier` (que normaliza depois de gravar, para
nao mexer no byte gravado). `LEITORES` abaixo e esse inventario, e ele e EXECUTAVEL: o teste varre
o fonte e reprova subscrito nu novo em campo de identidade fora da lista de geracao declarada.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from safe_analytics.identidade import (
    AVISO_NAO_RECONHECIDO,
    CAMPO_DE_DIVERGENCIA,
    CAMPO_GRAVADO,
    CODIGO_NAO_RECONHECIDO,
    PIOR_CASO,
    codigo_de,
    conta_como,
    contar_por_codigo,
    frase_de_divergencia,
    nao_reconhecido,
    para_documento,
)
from safe_analytics.rotulos_auditoria import ENUMS
from safe_analytics.service import _normalizar_dossie
from test_cofre_dossie import congelado
from test_dossie import criar, servico  # noqa: F401  (fixture)

RAIZ = Path(__file__).resolve().parents[1]

# Os campos de identidade que o passo 4 acrescentou ao dossie: os nomes dos campos de CODIGO.
#
# DERIVADOS do mapa, e nao escritos a mao. A versao anterior desta guarda era a lista literal
# ("codigo", "decisao_codigo") -- dois nomes --, e foi exatamente isso que deixou SEIS sitios do
# modulo de entrega de fora: o documento lia `opinion["situacao"]`, `p["severidade"]`, `c["status"]`,
# `fit["faixa"]`, `c["avaliacao"]` e `f["relevancia"]` -- os campos que carregam o ROTULO gravado --
# e imprimia o texto limpo, como se tivesse entendido, enquanto a tela marcava o mesmo valor como
# nao reconhecido. Lista a mao tambem deixaria enum novo de fora, calado.
CAMPOS_DE_IDENTIDADE = tuple(sorted({campo_do_codigo for _, campo_do_codigo in CAMPO_GRAVADO.values()}))

# E os nomes dos campos que carregam o ROTULO GRAVADO, por enum, tambem derivados. No modulo de
# entrega, ler qualquer um deles com subscrito nu e proibido: tem de passar por
# `identidade.para_documento`, que imprime o texto E o aviso quando a identidade nao foi reconhecida.
CAMPO_BRUTO_POR_ENUM = {enum: rotulo for enum, (rotulo, _) in CAMPO_GRAVADO.items()}
CAMPOS_BRUTOS = frozenset(CAMPO_BRUTO_POR_ENUM.values())

# A unica leitura de campo bruto que o modulo de entrega pode fazer sem passar pela identidade, com
# arquivo, linha de referencia e motivo. Nao e "deixa passar": e divida com endereco.
#
# `conciliacao.colunas[].status` e OUTRO ENUM -- o da conciliacao, com valores proprios (Conciliado,
# Explicado por ..., Divergente) -- e nao e enum do passo 4. O backend ainda o entrega como texto
# solto, sem codigo ao lado, entao nao ha identidade por onde passar; converte-lo e trabalho do
# passo 6, junto com os outros rotulos legados da tela. O teste confere que a excecao continua sendo
# exatamente uma.
BRUTO_PERMITIDO_NA_ENTREGA = {
    ("src/safe_analytics/audit_report.py", "status"):
        "conciliacao.colunas[].status: enum proprio da conciliacao, entregue como texto solto sem "
        "codigo ao lado; nao e enum do passo 4 e sua conversao e do passo 6",
}

# Inventario dos leitores. Cada linha diz o sitio e de onde vem a garantia de que o campo existe.
#
# "normalizador" = o dossie chegou por `get_dossier`, `audit_overview` ou `generate_dossier`, e os
# tres passam por `_normalizar_dossie`, que escreve o campo SEMPRE.
# "geracao" = o dicionario foi construido na mesma chamada, poucas linhas acima, pelo codigo que
# escreve o proprio campo. Aqui o campo nao pode faltar nem em teoria -- mas o leitor usa
# `identidade.conta_como` de todo jeito nos sitios de DECISAO, porque e a mesma linha de codigo
# esperando o mesmo dado.
LEITORES = (
    ("src/safe_analytics/audit_report.py", "paragrafo de diagnostico do PDF e do DOCX", "normalizador", "conta_como"),
    ("src/safe_analytics/audit_report.py", "coluna de situacao da tabela de reproducao", "normalizador", "nao_reconhecido"),
    ("src/safe_analytics/audit_report.py", "paragrafo-sintese do checklist", "normalizador", "dicionario sempre escrito pelo normalizador"),
    ("src/safe_analytics/audit_checks.py", "paineis divergentes na evidencia do checklist", "geracao", "conta_como"),
    ("src/safe_analytics/service.py", "situacao no resumo da auditoria", "normalizador", "leitura com .get"),
    ("frontend/src/AuditPage.jsx", "bloco Como resolver a divergencia", "normalizador", "desconhecido() inclui o nao reconhecido"),
    ("frontend/src/AuditPage.jsx", "tom e marca do componente Status", "normalizador", "desconhecido() cai no pior caso do enum"),
    ("frontend/src/AuditPage.jsx", "classe do veredito e data-situacao", "normalizador", "desconhecido() cai no pior caso do enum"),
    ("frontend/src/AuditPage.jsx", "contagem do checklist no cartao", "normalizador", "dicionario sempre escrito pelo normalizador"),
    ("frontend/src/AuditPage.jsx", "decisao atual da revisao", "normalizador", "leitura opcional, so exibicao"),
    ("frontend/src/AuditPage.jsx", "aviso de divergencia na secao do veredito", "normalizador", "lista vazia quando nao ha divergencia"),
)

# EXATO, nao piso. `>= 10` era a forma que o achado C mandou embora de `FURO_DECLARADO`, e ela tinha
# ficado aqui: com piso, leitor novo entrava sem ninguem decidir e leitor que saisse nao reprovava.
# O sentido inverso (leitor que existe no repositorio e nao esta nesta lista) continua coberto, para
# Python, pelo pino derivado e pela particao de modulos; para `frontend/src` ele e trabalho do passo
# 6, declarado no achado 2 de `tests/test_contrato_auditoria.py`.
LEITORES_INVENTARIADOS = 11

# Subscrito nu em campo de identidade SO e aceito onde o dicionario acabou de ser construido pela
# geracao, na mesma funcao. Cada entrada e arquivo e motivo; linha nao, para a lista nao virar
# manutencao de numero. Sitio novo fora daqui reprova.
SUBSCRITO_NU_PERMITIDO = {
    "src/safe_analytics/evidence.py": "geracao: evidence.py escreve o codigo de cada item poucas linhas acima, na mesma funcao",
    "src/safe_analytics/audit_checks.py": "geracao: o checklist e os pontos sao construidos aqui, com o codigo escrito pelo proprio _item",
}

# `codigo` e nome sobrecarregado neste repositorio: `problemas[].codigo` do perfil de qualidade
# (`coluna_constante`, `muitos_nulos`, `numero_armazenado_como_texto`...) existe desde antes do passo
# 4 e nao tem nada a ver com identidade de auditoria. Varrer por nome de campo pegaria esses cinco
# sitios legitimos, e guarda que grita no legitimo acaba desligada.
#
# O discriminador e o VOCABULARIO: o que caracteriza o sitio perigoso e comparar o campo com um
# codigo de enum de AUDITORIA. `r["codigo"] == "divergente"` e o defeito; `p["codigo"] ==
# "coluna_constante"` e outro assunto. Entao a varredura olha a comparacao, nao so o nome.
CODIGOS_DE_AUDITORIA = {codigo for enum in ENUMS.values() for codigo in enum}

# E no modulo que ENTREGA o documento a regra e mais dura: ali qualquer subscrito nu em campo de
# identidade reprova, com ou sem comparacao, porque foi dali que saiu o `KeyError` no PDF e no DOCX.
MODULO_DE_ENTREGA = "src/safe_analytics/audit_report.py"


def _adulterar(service, doc_id: str) -> None:
    salvo = service.vault.read_json(f"analises/{doc_id}")
    salvo["resultado"]["paineis"]["p_total"]["linhas"] = [[1]]
    service.vault.write_json(f"analises/{doc_id}", salvo)


def _dossie_de_cliente_antigo(dossie: dict, enum: str, campo: str, valor: str, apagar_codigo: bool = True) -> dict:
    """O dossie como um cliente antigo o tem: sem campo derivado nenhum, e com um valor estranho.

    AS DUAS PONTAS SAO INDEPENDENTES, e isso e parte do conserto do achado A. Este auxiliar apagava
    o codigo SEMPRE, antes de plantar o rotulo, entao a cena "codigo valido e rotulo que nenhuma
    tabela conhece" era IMPOSSIVEL de construir: os oito casos da bateria exercitavam uma porta so
    (codigo ausente) e a outra -- codigo presente e discordante do rotulo -- ficava fail-open por
    tres rodadas, com o rotulo desconhecido saindo limpo no PDF e no DOCX dos sete enums.

    Auxiliar de fixture que fecha uma combinacao e uma guarda invisivel: nenhum teste fica vermelho
    por causa dele, e a cena que ele impede simplesmente nao existe para ninguem.
    `test_o_auxiliar_de_fixture_monta_a_cena_de_codigo_valido_com_rotulo_estranho` cobra que esta
    ponta continue montavel.
    """
    bruto = json.loads(json.dumps(dossie))
    if apagar_codigo:
        for alvo in (bruto.get("parecer") or {}, bruto.get("aptidao") or {}):
            alvo.pop("codigo", None)
        bruto.get("parecer", {}).pop("checklist_codigo", None)
        bruto.get("reprodutibilidade", {}).pop("contagem_codigo", None)
        for lista in ("checklist", "pontos", "criterios_analise", "resultados"):
            for item in bruto.get(lista) or []:
                item.pop("codigo", None)
        for painel in bruto.get("reprodutibilidade", {}).get("paineis") or []:
            painel.pop("codigo", None)
    # E agora o valor que nenhuma tabela conhece, no campo do enum pedido.
    if enum == "situacao":
        bruto["parecer"][campo] = valor
    elif enum == "faixa":
        bruto["aptidao"][campo] = valor
    elif enum == "reproducao":
        next(p for p in bruto["reprodutibilidade"]["paineis"] if p.get("diagnostico"))[campo] = valor
    elif enum == "checklist":
        bruto["checklist"][0][campo] = valor
    elif enum == "severidade":
        bruto["pontos"][0][campo] = valor
    elif enum == "avaliacao":
        bruto["criterios_analise"][0][campo] = valor
    elif enum == "relevancia":
        bruto["resultados"][0][campo] = valor
    # `decisao` nao vive no dossie: `get_dossier` le a revisao do proprio cofre, em
    # `revisoes/{analise}`, e sobrescreve o campo. Entao quem planta o valor estranho desse enum e o
    # teste, gravando a revisao, e nao esta funcao.
    return bruto


# Onde cada enum guarda o rotulo no dossie, para a bateria dos oito poder plantar o valor estranho.
CAMPO_DO_ENUM = {
    "situacao": "situacao", "faixa": "faixa", "reproducao": "status", "checklist": "status",
    "severidade": "severidade", "avaliacao": "avaliacao", "relevancia": "relevancia", "decisao": "decisao",
}
# As quatro familias de valor estranho que o Auditor mediu, mais lixo.
VALORES_ESTRANHOS = ("Diverging", "Divergencia", "Divergente ", "divergente?")


def test_o_inventario_de_leitores_esta_escrito_e_os_arquivos_existem():
    """Inventario que cita arquivo que nao existe nao inventaria nada."""
    assert len(LEITORES) == LEITORES_INVENTARIADOS, (
        f"o inventario tem {len(LEITORES)} leitor(es) e esta escrito {LEITORES_INVENTARIADOS}. "
        "Igualdade exata, nao piso: com piso, leitor novo entra sem ninguem decidir."
    )
    for arquivo, sitio, garantia, mecanismo in LEITORES:
        assert (RAIZ / arquivo).is_file(), f"{arquivo} nao existe (sitio: {sitio})"
        assert garantia in {"normalizador", "geracao"}, f"{arquivo}/{sitio}: garantia {garantia!r} nao declarada"
        assert mecanismo, f"{arquivo}/{sitio}: sem mecanismo declarado"
    # A garantia vem de um lugar so, e ele existe com esse nome.
    fonte = (RAIZ / "src" / "safe_analytics" / "service.py").read_text(encoding="utf-8")
    assert "def _normalizar_dossie(" in fonte
    assert fonte.count("_normalizar_dossie(") >= 4, "o normalizador deixou de ser chamado nos tres caminhos de saida"


def test_o_modulo_de_entrega_nao_le_campo_bruto_de_enum_sem_passar_pela_identidade():
    """O documento nao pode saber menos que a tela, e esta guarda DERIVA do mapa, enum por enum.

    Para cada um dos oito enums, o nome do campo que carrega o rotulo gravado e leitura proibida em
    `audit_report.py` com subscrito nu: tem de passar por `identidade.para_documento`, que imprime o
    texto gravado E o aviso quando a identidade nao foi reconhecida.

    POR QUE DERIVADA. A guarda anterior afirmava, no proprio cabecalho deste arquivo, que "no modulo
    que ENTREGA o documento a regra e mais dura: ali qualquer subscrito nu em campo de identidade
    reprova" -- e a lista de campos era `("codigo", "decisao_codigo")`, dois nomes escritos a mao.
    Ela era honesta quanto a PRESENCA da chave e cega quanto ao ROTULO: seis sitios imprimiam o texto
    gravado sem aviso e nenhum teste reclamava. Derivada do mapa, enum novo entra na guarda sozinho.
    """
    # ANTES DE VARRER: a tabela de onde a guarda deriva tem de cobrir o mapa inteiro.
    #
    # Buraco achado mutando esta propria guarda POR EIXO: tirando a linha de um enum de
    # `CAMPO_GRAVADO`, a guarda simplesmente deixava de conhecer aquele campo bruto e a varredura
    # ficava verde -- os oito eixos passavam. Guarda que pode ser estreitada encolhendo a propria
    # entrada nao e guarda derivada, e uma lista a mao com mais passos. Entao a completude da tabela
    # e a primeira asercao, e ela nomeia o enum que faltou.
    faltando = sorted(set(ENUMS) - set(CAMPO_GRAVADO))
    sobrando = sorted(set(CAMPO_GRAVADO) - set(ENUMS))
    assert not faltando and not sobrando, (
        f"a tabela de campo gravado nao cobre o mapa: falta {faltando}, sobra {sobrando}. "
        "Enum fora dela sai da varredura do modulo de entrega em silencio, que e exatamente o "
        "defeito que esta guarda existe para fechar."
    )
    for enum, (rotulo, campo_do_codigo) in CAMPO_GRAVADO.items():
        assert rotulo and campo_do_codigo, f"{enum}: campo vazio na tabela de campo gravado"
        assert campo_do_codigo in CAMPOS_DE_IDENTIDADE, f"{enum}: campo de codigo {campo_do_codigo!r} desconhecido"

    entrega = RAIZ / MODULO_DE_ENTREGA
    fonte = entrega.read_text(encoding="utf-8")
    arvore = ast.parse(fonte)

    # Leitura de campo bruto fora de uma chamada a identidade. A arvore e percorrida de cima para
    # baixo guardando em que chamada cada no esta, porque `para_documento(p, "severidade")` le o
    # item, e nao o campo -- quem le o campo e a propria funcao de identidade.
    permitido_dentro_de = {"para_documento", "codigo_de", "nao_reconhecido", "conta_como", "frase_de_contagem"}
    fora = []

    def visitar(no, dentro_de_identidade: bool) -> None:
        if isinstance(no, ast.Call):
            nome = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            dentro_de_identidade = dentro_de_identidade or nome in permitido_dentro_de
        if (isinstance(no, ast.Subscript) and isinstance(no.slice, ast.Constant)
                and no.slice.value in CAMPOS_BRUTOS and not isinstance(no.ctx, ast.Store)
                and not dentro_de_identidade):
            chave = (MODULO_DE_ENTREGA, no.slice.value)
            if chave not in BRUTO_PERMITIDO_NA_ENTREGA:
                donos = sorted(e for e, c in CAMPO_BRUTO_POR_ENUM.items() if c == no.slice.value)
                fora.append(f"{MODULO_DE_ENTREGA}:{no.lineno} le [{no.slice.value!r}] cru (enum {donos})")
        for filho in ast.iter_child_nodes(no):
            visitar(filho, dentro_de_identidade)

    visitar(arvore, False)
    assert not fora, (
        "o modulo que entrega o documento le campo bruto de enum sem passar pela identidade:\n"
        + "\n".join(fora)
        + "\n\nO documento nao pode saber menos que a tela: valor gravado que nenhuma tabela "
          "reconhece tem de aparecer NO DOCUMENTO com o aviso. Use identidade.para_documento."
    )
    # A guarda tem de ter OLHADO: campo bruto nenhum lido e tao suspeito quanto campo lido cru.
    usos = fonte.count("para_documento(")
    assert usos >= len(CAMPO_GRAVADO), (
        f"so {usos} uso(s) de para_documento no modulo de entrega, e o mapa tem {len(CAMPO_GRAVADO)} "
        "enums. A guarda pode estar verde por o modulo ter deixado de imprimir enum."
    )
    # E a excecao declarada continua sendo exatamente uma, com motivo.
    assert len(BRUTO_PERMITIDO_NA_ENTREGA) == 1, f"a lista de excecao mudou de tamanho: {BRUTO_PERMITIDO_NA_ENTREGA}"
    for chave, motivo in BRUTO_PERMITIDO_NA_ENTREGA.items():
        assert len(motivo) > 60, f"{chave}: motivo curto demais"


def test_nenhum_subscrito_nu_novo_em_campo_de_identidade():
    """Varre o fonte: subscrito nu em campo de identidade so onde a geracao acabou de escrever.

    Esta e a parte executavel do inventario. Sem ela, "os quatro sitios foram consertados" seria uma
    frase, e o quinto sitio entraria amanha sem ninguem notar.
    """
    def de_identidade(no) -> bool:
        return (isinstance(no, ast.Subscript) and isinstance(no.slice, ast.Constant)
                and no.slice.value in CAMPOS_DE_IDENTIDADE and not isinstance(no.ctx, ast.Store))

    fora = []
    lidos = 0
    for caminho in sorted((RAIZ / "src" / "safe_analytics").glob("*.py")):
        nome = caminho.relative_to(RAIZ).as_posix()
        arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        lidos += 1
        for no in ast.walk(arvore):
            # No modulo que entrega o documento, qualquer subscrito nu reprova.
            if nome == MODULO_DE_ENTREGA and de_identidade(no):
                fora.append(f"{nome}:{no.lineno} le [{no.slice.value!r}] com subscrito nu, no modulo de entrega")
            # Em qualquer outro, reprova o que compara identidade com codigo de auditoria.
            if not isinstance(no, ast.Compare) or nome in SUBSCRITO_NU_PERMITIDO:
                continue
            lados = [no.left, *no.comparators]
            if not any(de_identidade(lado) for lado in lados):
                continue
            literais = {lado.value for lado in lados if isinstance(lado, ast.Constant) and isinstance(lado.value, str)}
            if literais & CODIGOS_DE_AUDITORIA:
                fora.append(f"{nome}:{no.lineno} compara campo de identidade com {sorted(literais & CODIGOS_DE_AUDITORIA)} por subscrito nu")
    assert lidos >= 40, f"a varredura leu so {lidos} modulo(s); ela pode estar cega"
    assert not fora, (
        "subscrito nu em campo de identidade fora do caminho de geracao:\n" + "\n".join(fora)
        + "\n\nCampo de identidade e total, mas quem le tem de continuar correto se um dia chegar um "
          "dossie que nao passou pelo normalizador. Use identidade.conta_como / codigo_de."
    )
    assert SUBSCRITO_NU_PERMITIDO, "a lista de permitidos nao pode ficar vazia sem revisar este teste"


def test_o_pior_caso_de_cada_enum_existe_no_enum():
    """Pior caso apontando para codigo inexistente faria o desconhecido virar outro desconhecido.

    ALCANCE: este teste verifica que o codigo EXISTE no enum, e nada alem. Que ele seja de fato o
    PIOR -- e nao, por exemplo, `media` em vez de `alta` na severidade -- e verificado em
    `tests/test_contrato_auditoria.py::test_o_pior_caso_declarado_e_de_fato_o_pior_tom_do_enum`,
    porque a autoridade sobre gravidade e a tabela de tom da tela. Achado mutando esta propria
    guarda: so com a verificacao de existencia, trocar o pior caso pelo mais brando passava verde.
    """
    assert set(PIOR_CASO) == set(ENUMS), f"PIOR_CASO cobre {sorted(PIOR_CASO)} e os enums sao {sorted(ENUMS)}"
    erros = [f"{enum}: pior caso {codigo!r} nao e codigo deste enum ({sorted(ENUMS[enum])})"
             for enum, codigo in PIOR_CASO.items() if codigo not in ENUMS[enum]]
    assert not erros, "\n".join(erros)
    # E a marca nao pode ser codigo de nenhum enum, senao ela se confundiria com um veredito valido.
    colisao = [enum for enum, mapa in ENUMS.items() if CODIGO_NAO_RECONHECIDO in mapa]
    assert not colisao, f"a marca de nao reconhecido colide com codigo valido em {colisao}"


def test_leitura_total_nunca_estoura_e_nunca_devolve_vazio():
    """`codigo_de` responde para tudo: chave ausente, vazio, numero, texto estranho."""
    for item in ({}, {"codigo": None}, {"codigo": ""}, {"codigo": 7}, {"codigo": "inventado"}, None, "nao e dicionario"):
        for enum in ENUMS:
            lido = codigo_de(item, enum)
            assert lido == CODIGO_NAO_RECONHECIDO, f"{enum} com {item!r} deu {lido!r}"
            assert nao_reconhecido(item, enum)
    # E o reconhecido passa reto.
    assert codigo_de({"codigo": "divergente"}, "reproducao") == "divergente"
    assert not nao_reconhecido({"codigo": "divergente"}, "reproducao")


@pytest.mark.parametrize("enum", sorted(ENUMS))
def test_desconhecido_conta_como_o_pior_caso_e_nunca_como_outro(enum):
    """Nao reconhecido nunca e benigno: conta como o pior caso, e como nada mais."""
    estranho = {"codigo": "valor que ninguem conhece"}
    assert conta_como(estranho, enum, PIOR_CASO[enum]), f"{enum}: desconhecido deixou de contar como o pior caso"
    for codigo in ENUMS[enum]:
        if codigo != PIOR_CASO[enum]:
            assert not conta_como(estranho, enum, codigo), f"{enum}: desconhecido contou como {codigo!r}"


@pytest.mark.parametrize("enum", sorted(ENUMS))
def test_a_soma_da_contagem_por_codigo_bate_sempre(enum):
    """Contagem derivada que nao fecha e divergencia silenciosa; aqui ela fecha ou o teste reprova."""
    itens = [{"codigo": codigo} for codigo in ENUMS[enum]] + [{"codigo": "estranho"}, {}, {"codigo": None}]
    contagem = contar_por_codigo(itens, enum)
    assert sum(contagem.values()) == len(itens), f"{enum}: a soma {sum(contagem.values())} e {len(itens)} itens"
    assert contagem[CODIGO_NAO_RECONHECIDO] == 3, f"{enum}: o nao reconhecido tem de aparecer NOMEADO: {contagem}"
    assert set(ENUMS[enum]) <= set(contagem), f"{enum}: codigo do enum faltando na contagem: {contagem}"
    # Sem valor estranho, a chave da marca nao aparece: o formato nao carrega ruido quando nao ha.
    limpa = contar_por_codigo([{"codigo": codigo} for codigo in ENUMS[enum]], enum)
    assert CODIGO_NAO_RECONHECIDO not in limpa, limpa


def test_a_marca_e_o_aviso_tem_texto_distinto_e_nao_vazio():
    """A marca e identidade, o aviso e texto de leitor; confundir os dois reabre o defeito."""
    assert CODIGO_NAO_RECONHECIDO and AVISO_NAO_RECONHECIDO
    assert CODIGO_NAO_RECONHECIDO != AVISO_NAO_RECONHECIDO
    assert " " not in CODIGO_NAO_RECONHECIDO, "a marca e codigo: sem espaco, como os outros codigos"


# ---------------------------------------------------------------------------------------------
# A bateria dos oito enums: dossie de cliente antigo com valor gravado que ninguem reconhece.
# ---------------------------------------------------------------------------------------------
#
# Caminho de verdade, nao simulacao: `Service` com cofre novo, dossie gerado com um painel
# divergente de verdade, o dossie GRAVADO transformado em dossie de cliente antigo (campos derivados
# removidos, um valor estranho plantado), gravado de volta no cofre e lido por `get_dossier`. E
# dessa leitura que saem o PDF, o DOCX e a tela.
#
# Cada caso afirma as quatro propriedades que o aceite pede, e o motivo esperado de cada uma:
#   1. `export_dossier` em pdf e em docx PRODUZ documento (antes: KeyError no caminho de entrega);
#   2. o painel divergente continua aparecendo e bloqueando (antes: sumia da tela em silencio);
#   3. a soma da contagem derivada bate com a soma da gravada (antes: 1 gravado contra 0 derivado);
#   4. nenhum campo de identidade ausente, e desconhecido contando como o PIOR CASO do enum (antes:
#      ausente, e o tom caindo no alerta generico, mais brando que o pior caso).


@pytest.fixture(scope="module")
def dossie_gerado(tmp_path_factory):
    """Um dossie de verdade, com painel divergente, gerado uma vez e reaproveitado pela bateria."""
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault
    from test_dossie import FRASE, base

    raiz = tmp_path_factory.mktemp("identidade")
    service = Service(raiz / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    fonte = base(raiz / "base.csv")
    doc = service.create("Auditada", {"tipo": "arquivo", "caminho": str(fonte)}, {"nome_cliente": "mascarar"})
    _adulterar(service, doc["id"])
    dossie = service.generate_dossier(doc["id"])
    assert dossie["reprodutibilidade"]["contagem_codigo"]["divergente"] >= 1, "a bateria precisa de painel divergente"
    return service, doc["id"], dossie


ASSINATURA = {"pdf": b"%PDF", "docx": b"PK"}


@pytest.mark.parametrize("enum", sorted(CAMPO_DO_ENUM))
@pytest.mark.parametrize("estranho", VALORES_ESTRANHOS)
def test_valor_gravado_nao_reconhecido_nao_quebra_nem_abranda(dossie_gerado, tmp_path, enum, estranho):
    """Os oito enums, quatro familias de valor estranho cada: entrega sai, divergencia fica, soma bate."""
    from safe_analytics.audit_report import blocks

    service, analise, _ = dossie_gerado
    gravado = service.vault.read_json(f"auditorias/{analise}")
    antigo = _dossie_de_cliente_antigo(gravado, enum, CAMPO_DO_ENUM[enum], estranho)
    service.vault.write_json(f"auditorias/{analise}", antigo)
    revisao_antes = service.vault.read_json(f"revisoes/{analise}")
    if enum == "decisao":
        # Revisao de cliente antigo: gravada com o rotulo, presa ao hash do dossie, e com um texto
        # que a tabela congelada nao conhece.
        service.vault.write_json(f"revisoes/{analise}", {
            "revisor": "Auditor", "decisao": estranho, "comentario": "", "dossie_sha256": gravado["sha256"],
            "registrado_em": "2026-01-01T00:00:00+00:00",
        })
    try:
        lido = service.get_dossier(analise)

        # 1. O documento entregue ao auditor SAI, nos dois formatos.
        destino = tmp_path / "auditor"
        destino.mkdir()
        for formato, assinatura in ASSINATURA.items():
            service.export_dossier(analise, formato, str(destino), f"dossie_{formato}")
            conteudo = (destino / f"dossie_{formato}.{formato}").read_bytes()
            assert conteudo.startswith(assinatura), f"{enum}/{estranho!r}: {formato} nao saiu"

        # 2. A divergencia continua visivel: o paragrafo de diagnostico esta no conteudo entregue.
        diagnosticados = [p for p in lido["reprodutibilidade"]["paineis"] if p.get("diagnostico")]
        assert diagnosticados, f"{enum}/{estranho!r}: a fixture perdeu o painel diagnosticado"
        paragrafos = [b[1] for b in blocks(lido) if b[0] == "p" and any(p["titulo"] in b[1] for p in diagnosticados)]
        assert len(paragrafos) == len(diagnosticados), (
            f"{enum}/{estranho!r}: {len(paragrafos)} paragrafo(s) de diagnostico para "
            f"{len(diagnosticados)} painel(eis) diagnosticado(s) -- a divergencia sumiu do documento"
        )

        # 3. As somas batem, e a divergencia entre gravado e derivado, quando existe, e NOMEADA.
        reproducao = lido["reprodutibilidade"]
        assert sum(reproducao["contagem_codigo"].values()) == sum(reproducao["contagem"].values()), (
            f"{enum}/{estranho!r}: derivada {reproducao['contagem_codigo']} contra gravada {reproducao['contagem']}"
        )
        assert sum(lido["parecer"]["checklist_codigo"].values()) == sum(lido["parecer"]["checklist"].values())
        if enum == "reproducao":
            assert reproducao["contagem_codigo"].get(CODIGO_NAO_RECONHECIDO) == 1, reproducao["contagem_codigo"]
        if enum == "checklist":
            assert lido["parecer"]["checklist_codigo"].get(CODIGO_NAO_RECONHECIDO) == 1

        # 4. Nada de campo ausente, e o desconhecido conta como o pior caso do enum.
        for lista in ("checklist", "pontos", "criterios_analise", "resultados"):
            for item in lido[lista]:
                assert "codigo" in item, f"{enum}/{estranho!r}: {lista} com campo de identidade ausente"
        for painel in reproducao["paineis"]:
            assert "codigo" in painel, f"{enum}/{estranho!r}: painel com campo de identidade ausente"
        assert "codigo" in lido["parecer"] and "codigo" in lido["aptidao"]
        if enum == "reproducao":
            alvo = next(p for p in reproducao["paineis"] if p["status"] == estranho)
            assert nao_reconhecido(alvo, "reproducao")
            assert conta_como(alvo, "reproducao", PIOR_CASO["reproducao"]), "desconhecido parou de contar como divergente"
        if enum == "decisao":
            assert lido["revisao"]["decisao_codigo"] == CODIGO_NAO_RECONHECIDO
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)
        if revisao_antes is None:
            service.vault.delete(f"revisoes/{analise}")
        else:
            service.vault.write_json(f"revisoes/{analise}", revisao_antes)


def test_o_caminho_normal_nao_cegou(dossie_gerado, tmp_path):
    """Controle: dossie novo, tudo reconhecido, resultado identico ao de antes do conserto.

    Sem este caso, a bateria acima poderia estar verde por o conserto ter passado a aceitar
    qualquer coisa -- e "aceita tudo" tambem faz o documento sair.
    """
    service, analise, dossie = dossie_gerado
    lido = service.get_dossier(analise)
    assert lido["parecer"]["codigo"] == "nao_apta"
    assert lido["reprodutibilidade"]["contagem_codigo"]["divergente"] == 1
    assert CODIGO_NAO_RECONHECIDO not in lido["reprodutibilidade"]["contagem_codigo"]
    assert CODIGO_NAO_RECONHECIDO not in lido["parecer"]["checklist_codigo"]
    assert sum(lido["reprodutibilidade"]["contagem_codigo"].values()) == sum(lido["reprodutibilidade"]["contagem"].values())
    assert not any(nao_reconhecido(p, "reproducao") for p in lido["reprodutibilidade"]["paineis"])
    assert not any(nao_reconhecido(i, "checklist") for i in lido["checklist"])
    # E o dossie gravado continua sem campo derivado novo: normalizar nao reescreveu o cofre.
    gravado = service.vault.read_json(f"auditorias/{analise}")
    assert gravado["sha256"] == dossie["sha256"]
    destino = tmp_path / "normal"
    destino.mkdir()
    service.export_dossier(analise, "pdf", str(destino), "dossie")
    assert (destino / "dossie.pdf").read_bytes().startswith(b"%PDF")


def test_o_dossie_congelado_de_0_22_continua_total():
    """O dossie da 0.22, sem campo derivado nenhum, sai da leitura com todos eles escritos."""
    lido = _normalizar_dossie(congelado())
    assert all("codigo" in p for p in lido["reprodutibilidade"]["paineis"])
    assert all("codigo" in i for i in lido["checklist"])
    assert sum(lido["reprodutibilidade"]["contagem_codigo"].values()) == sum(lido["reprodutibilidade"]["contagem"].values())
    assert CODIGO_NAO_RECONHECIDO not in lido["reprodutibilidade"]["contagem_codigo"], (
        "algum valor da fixture congelada deixou de ser reconhecido"
    )


# ---------------------------------------------------------------------------------------------
# B1, rodada 2: o DOCUMENTO nao pode saber menos que a tela -- bateria POR EIXO
# ---------------------------------------------------------------------------------------------
#
# A rodada 1 fechou a presenca da chave e o estouro. Ficou de pe o que o cliente LE: em seis dos
# sete sitios de enum, o documento imprimia o texto gravado limpo, como se o tivesse entendido,
# enquanto a tela marcava o mesmo valor. Um PDF dizendo "Situacao da analise: Apta com reservas"
# para um veredito que o programa nao reconheceu, e que na tela sai em vermelho com o aviso ao lado.
#
# POR EIXO, e nao por interruptor: um caso por enum. A asercao e sobre o TEXTO RENDERIZADO do PDF e
# do DOCX -- os bytes do arquivo entregue --, e nao sobre o dicionario. A promessa antiga valia para
# o dicionario, que o teste media, e nao valia para a frase, que e o que o cliente le; medir o
# dicionario de novo repetiria o mesmo erro com outra aritmetica.

import re as _re
import zipfile
from xml.etree import ElementTree

TEXTO_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"

# Os oito enums que aparecem no documento, com o sitio que cada um ocupa. `decisao` so aparece
# quando ha revisao registrada, entao o caso dele grava a revisao antes.
EIXOS_DO_DOCUMENTO = (
    ("situacao", "veredito da sintese"),
    ("faixa", "linha da aptidao na tabela de indicadores"),
    ("checklist", "coluna de situacao da tabela do checklist"),
    ("severidade", "coluna de severidade da tabela de pontos"),
    ("avaliacao", "coluna de avaliacao da tabela de criterios"),
    ("relevancia", "coluna de relevancia da tabela de achados"),
    ("reproducao", "coluna de situacao da tabela de reproducao"),
    ("decisao", "linha de decisao da ficha de revisao"),
)


def _sem_espaco(texto: str) -> str:
    """O texto sem espaco nenhum, para comparar sem depender de onde a pagina quebrou a linha.

    Nao e frouxidao, e necessidade medida: a coluna "Sev." da tabela de pontos tem 1,2 cm, e o
    reportlab quebra "Valor Traduzido (valor gravado nao reconhecido)" no meio da palavra, em
    varias operacoes de desenho. Procurar a frase inteira no texto extraido falharia por causa da
    quebra, e nao por causa do produto -- e teste que reprova pelo motivo errado conta como teste
    que nao reprova. Comparando sem espaco, a quebra deixa de importar e a presenca continua medida.
    """
    return "".join(texto.split())


def _texto_do_docx(caminho: Path) -> str:
    with zipfile.ZipFile(caminho) as pacote:
        arvore = ElementTree.fromstring(pacote.read("word/document.xml"))
    return " ".join(no.text or "" for no in arvore.iter(TEXTO_W))


# Um objeto de conteudo de PDF guarda o texto desenhado entre parenteses, antes dos operadores
# Tj/TJ. A expressao abaixo pega um desses grupos respeitando a barra de escape.
TEXTO_ENTRE_PARENTESES = _re.compile(rb"\((?:\\.|[^()\\])*\)", _re.S)
FLUXO_DE_CONTEUDO = _re.compile(rb"stream\r?\n(.*?)endstream", _re.S)


def _texto_do_pdf(caminho: Path) -> str:
    """O texto legivel do PDF entregue, lido dos objetos de conteudo, sem biblioteca externa.

    O projeto nao tem leitor de PDF nas dependencias e nao ganha dependencia por causa de teste --
    e por isso a rodada anterior afirmava o PDF so pela assinatura `%PDF`. Isso nao serve aqui: o
    achado desta rodada e sobre o que o cliente LE no documento, e afirmar o dicionario de novo
    repetiria o mesmo erro com outra aritmetica.

    A stdlib da conta: o reportlab escreve os fluxos em ASCII85 e depois flate, os dois com nome
    declarado no proprio PDF. `base64.a85decode` mais `zlib.decompress` devolvem o objeto de
    conteudo, e o texto desenhado esta entre parenteses dentro dele.
    """
    import base64
    import zlib

    pedacos = []
    for fluxo in FLUXO_DE_CONTEUDO.findall(caminho.read_bytes()):
        dados = fluxo.strip(b"\r\n")
        if dados.endswith(b"~>"):
            dados = dados[:-2]
        try:
            inflado = zlib.decompress(base64.a85decode(b"".join(dados.split())))
        except Exception:
            continue  # fonte embutida, imagem, ou fluxo que nao e conteudo de pagina
        for texto in TEXTO_ENTRE_PARENTESES.findall(inflado):
            pedacos.append(texto[1:-1])
    bruto = b" ".join(pedacos)
    # Dentro de uma string de PDF, caractere acentuado sai como escape OCTAL (`\343` para "a" com
    # til) e os parenteses saem escapados. Sem desfazer os dois, procurar "valor gravado nao
    # reconhecido" no texto do PDF nunca acha nada -- e o teste ficaria verde por nao enxergar.
    bruto = _re.sub(rb"\\([0-7]{1,3})", lambda m: bytes([int(m.group(1), 8)]), bruto)
    for escapado, cru in ((rb"\(", b"("), (rb"\)", b")"), (rb"\\", b"\\")):
        bruto = bruto.replace(escapado, cru)
    # O reportlab escreve estes textos em WinAnsi/latin-1, que e o que a fonte padrao usa.
    return bruto.decode("latin-1", "replace")


def test_a_bateria_por_eixo_cobre_os_oito_enums():
    """Bateria por eixo que deixa um eixo de fora mede sete oitavos e afirma oito.

    Mesmo buraco da tabela de derivacao, visto do lado da bateria: se um enum sair de
    `EIXOS_DO_DOCUMENTO`, o caso dele simplesmente deixa de existir e a suite fica verde.
    """
    medidos = {enum for enum, _ in EIXOS_DO_DOCUMENTO}
    assert medidos == set(ENUMS), (
        f"a bateria por eixo cobre {sorted(medidos)} e o mapa tem {sorted(ENUMS)}. "
        f"Eixo sem caso e eixo sem medida: falta {sorted(set(ENUMS) - medidos)}."
    )
    for enum, sitio in EIXOS_DO_DOCUMENTO:
        assert len(sitio) > 15, f"{enum}: o sitio do documento nao esta descrito"


@pytest.mark.parametrize("enum,sitio", EIXOS_DO_DOCUMENTO, ids=[e for e, _ in EIXOS_DO_DOCUMENTO])
def test_o_documento_avisa_o_valor_nao_reconhecido_em_cada_eixo(dossie_gerado, tmp_path, enum, sitio):
    """Um caso por enum: o TEXTO do PDF e do DOCX tem de trazer o aviso naquele eixo.

    Motivo esperado, se falhar: o documento imprimiu o texto gravado como se tivesse entendido, e
    quem recebe o documento nao tem como saber -- o dano do achado 2, naquele eixo.
    """
    service, analise, _ = dossie_gerado
    gravado = service.vault.read_json(f"auditorias/{analise}")
    estranho = "Valor Traduzido"
    antigo = _dossie_de_cliente_antigo(gravado, enum, CAMPO_DO_ENUM[enum], estranho)
    service.vault.write_json(f"auditorias/{analise}", antigo)
    revisao_antes = service.vault.read_json(f"revisoes/{analise}")
    if enum == "decisao":
        service.vault.write_json(f"revisoes/{analise}", {
            "revisor": "Auditor", "decisao": estranho, "comentario": "", "dossie_sha256": gravado["sha256"],
            "registrado_em": "2026-01-01T00:00:00+00:00"})
    try:
        lido = service.get_dossier(analise)
        assert nao_reconhecido(*( (lido["revisao"], "decisao", "decisao_codigo") if enum == "decisao"
                                  else (_alvo_do_enum(lido, enum), enum, "codigo") )), (
            f"{enum}: o valor plantado foi reconhecido; o caso mediria vazio"
        )

        destino = tmp_path / "entrega"
        destino.mkdir()
        service.export_dossier(analise, "pdf", str(destino), "dossie")
        service.export_dossier(analise, "docx", str(destino), "dossie")
        texto_pdf = _texto_do_pdf(destino / "dossie.pdf")
        texto_docx = _texto_do_docx(destino / "dossie.docx")

        for formato, texto in (("pdf", texto_pdf), ("docx", texto_docx)):
            comprimido = _sem_espaco(texto)
            assert _sem_espaco(estranho) in comprimido, (
                f"{enum} ({sitio}): o {formato} nao traz nem o texto gravado {estranho!r}; a leitura "
                "do documento pode estar cega e este caso estaria verde por nao ter olhado"
            )
            assert _sem_espaco(AVISO_NAO_RECONHECIDO) in comprimido, (
                f"{enum} ({sitio}): o {formato} imprimiu o valor gravado SEM o aviso de nao "
                f"reconhecido. O documento esta sabendo menos que a tela, que marca o mesmo valor."
            )
            # E o aviso tem de estar JUNTO do texto gravado, nao em outro lugar do documento: o
            # par "texto gravado seguido do aviso" e o que `para_documento` produz, e e ele que
            # tem de aparecer. Aviso em outra secao do documento nao avisa sobre este campo.
            par = _sem_espaco(f"{estranho} ({AVISO_NAO_RECONHECIDO})")
            assert par in comprimido, (
                f"{enum} ({sitio}): o {formato} tem o texto gravado e o aviso, mas nao lado a lado. "
                f"Esperava o par {par!r} em algum ponto do documento."
            )
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)
        if revisao_antes is None:
            service.vault.delete(f"revisoes/{analise}")
        else:
            service.vault.write_json(f"revisoes/{analise}", revisao_antes)


def test_a_frase_do_checklist_fecha_no_documento_entregue(dossie_gerado, tmp_path):
    """A frase somava so as quatro chaves conhecidas: 19 de um checklist de 20, sem dizer de quantos.

    Motivo esperado, se falhar: o total impresso nao fecha com o numero de itens, ou a chave da
    marca existe no dicionario e nao e impressa -- o dano do achado 3.
    """
    service, analise, _ = dossie_gerado
    gravado = service.vault.read_json(f"auditorias/{analise}")
    antigo = _dossie_de_cliente_antigo(gravado, "checklist", CAMPO_DO_ENUM["checklist"], "Valor Traduzido")
    service.vault.write_json(f"auditorias/{analise}", antigo)
    try:
        lido = service.get_dossier(analise)
        total = len(lido["checklist"])
        contagem = lido["parecer"]["checklist_codigo"]
        assert contagem.get(CODIGO_NAO_RECONHECIDO) == 1, contagem
        assert sum(contagem.values()) == total

        destino = tmp_path / "entrega"
        destino.mkdir()
        service.export_dossier(analise, "docx", str(destino), "dossie")
        texto = _texto_do_docx(destino / "dossie.docx")

        frase = next((f for f in _re.findall(r"Checklist: [^.]+\.(?: \d+ com [^.]+\.)?", texto)), None)
        assert frase, f"a frase do checklist nao saiu no documento. Texto: {texto[:400]!r}"
        numeros = [int(n) for n in _re.findall(r"\d+", frase)]
        assert total in numeros, (
            f"a frase do checklist nao diz o TOTAL de itens ({total}): {frase!r}. Sem o total, "
            "'19 conformes' num checklist de 20 nao tem com o que ser comparado."
        )
        assert AVISO_NAO_RECONHECIDO in frase, (
            f"a frase do checklist nao nomeia o item nao reconhecido: {frase!r}. A chave da marca "
            "existe no dicionario e tem de ser IMPRESSA -- nomear so no dicionario foi o defeito."
        )
        conhecidas = [contagem[c] for c in ("conforme", "atencao", "nao_conforme", "nao_aplicavel")]
        assert sum(conhecidas) + contagem[CODIGO_NAO_RECONHECIDO] == total
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)


def test_campo_gravado_divergente_do_derivado_aparece_nomeado_no_documento(dossie_gerado, tmp_path):
    """Achado 4: campo gravado preso pelo sha256 nunca e substituido em silencio pelo derivado.

    Motivo esperado, se falhar: a leitura descartou o gravado sem registro, e a tela e o documento
    mostram um numero que nao e o que o revisor assinou.
    """
    service, analise, _ = dossie_gerado
    gravado = service.vault.read_json(f"auditorias/{analise}")
    revisao_antes = service.vault.read_json(f"revisoes/{analise}")
    plantado = json.loads(json.dumps(gravado))
    # Gravado discordando do que os itens dizem, sem tocar no campo sha256.
    plantado["reprodutibilidade"]["contagem_codigo"] = {"reproduzido": 1, "divergente": 99, "fonte_alterada": 0, "com_erro": 0}
    plantado["parecer"]["checklist_codigo"] = {"conforme": 3, "atencao": 0, "nao_conforme": 0, "nao_aplicavel": 0}
    service.vault.write_json(f"auditorias/{analise}", plantado)
    service.vault.write_json(f"revisoes/{analise}", {
        "revisor": "Auditor", "decisao": "aprovado", "comentario": "", "dossie_sha256": gravado["sha256"],
        "registrado_em": "2026-01-01T00:00:00+00:00"})
    try:
        lido = service.get_dossier(analise)

        # 1. A divergencia esta NOMEADA, com o campo, o gravado e o derivado.
        divergencias = lido.get(CAMPO_DE_DIVERGENCIA) or []
        campos = sorted(d["campo"] for d in divergencias)
        assert campos == ["parecer.checklist_codigo", "reprodutibilidade.contagem_codigo"], (
            f"a divergencia entre gravado e derivado nao foi nomeada: {divergencias}"
        )
        for divergencia in divergencias:
            assert divergencia["gravado"] != divergencia["derivado"]

        # 2. O DOCUMENTO entregue a imprime -- nomear so no dicionario foi o defeito do achado 3.
        destino = tmp_path / "entrega"
        destino.mkdir()
        service.export_dossier(analise, "docx", str(destino), "dossie")
        texto = _texto_do_docx(destino / "dossie.docx")
        for campo in campos:
            assert campo in texto, (
                f"o documento nao nomeia a divergencia do campo {campo}. O revisor assinou o "
                f"conteudo gravado, e o documento mostra outro numero sem dizer."
            )

        # 3. A revisao continua presa ao sha256 do conteudo GRAVADO.
        assert lido["revisao"] is not None, "a revisao deixou de valer para o dossie gravado"
        assert lido["revisao"]["dossie_sha256"] == gravado["sha256"] == lido["sha256"]

        # 4. E nada foi reescrito no cofre.
        assert service.vault.read_json(f"auditorias/{analise}")["parecer"]["checklist_codigo"] == plantado["parecer"]["checklist_codigo"]
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)
        if revisao_antes is None:
            service.vault.delete(f"revisoes/{analise}")
        else:
            service.vault.write_json(f"revisoes/{analise}", revisao_antes)


def test_sem_divergencia_o_campo_fica_vazio_e_o_documento_nao_inventa_aviso(dossie_gerado, tmp_path):
    """Controle do achado 4: dossie coerente nao produz aviso nenhum.

    Sem este caso, a guarda acima poderia estar verde por o aviso ser impresso sempre -- e aviso que
    aparece sempre nao avisa nada.
    """
    service, analise, _ = dossie_gerado
    lido = service.get_dossier(analise)
    assert lido.get(CAMPO_DE_DIVERGENCIA) == []
    destino = tmp_path / "entrega"
    destino.mkdir()
    service.export_dossier(analise, "docx", str(destino), "dossie")
    texto = _texto_do_docx(destino / "dossie.docx")
    assert "contagem_codigo" not in texto, "o documento inventou aviso de divergencia num dossie coerente"
    assert AVISO_NAO_RECONHECIDO not in texto, "o documento inventou aviso de valor nao reconhecido"


def _alvo_do_enum(dossie: dict, enum: str) -> dict:
    """O item do dossie que carrega o valor daquele enum, para a bateria conferir o que plantou."""
    if enum == "situacao":
        return dossie["parecer"]
    if enum == "faixa":
        return dossie["aptidao"]
    if enum == "reproducao":
        return next(p for p in dossie["reprodutibilidade"]["paineis"] if p["status"] == "Valor Traduzido")
    return {"checklist": dossie["checklist"], "severidade": dossie["pontos"],
            "avaliacao": dossie["criterios_analise"], "relevancia": dossie["resultados"]}[enum][0]


# =============================================================================================
# RODADA 3, NONO SITIO: o alcance do pino deixa de ser um arquivo escrito a mao
# =============================================================================================
#
# O pino do documento varria UM arquivo, `audit_report.py`, escrito a mao em `MODULO_DE_ENTREGA`.
# Medido: o nono sitio passava inteiro por fora dele, e nada ficava vermelho.
#
#   service.py      logava `situacao=dossier["parecer"]["situacao"]` no evento `dossie_gerado`
#                   (o ROTULO), e `situacao=DECISAO[codigo]` no `revisao_registrada` -- dois enums
#                   diferentes sob a MESMA chave de detalhe
#   audit.py:49     montava o detalhe do evento com `str(details["situacao"])`
#   audit_report    imprime esse detalhe na secao 11, "Ressalvas e trilha"
#
# `dados v1, Nao apta` chegando ao PDF entregue ao cliente. Invisivel as tres guardas por
# construcao: o pino derivado varria so o modulo de entrega e procurava nomes de campo bruto, e
# `e["detalhe"]` nao e um deles; `test_nenhum_subscrito_nu_novo_...` procura COMPARACAO com codigo de
# auditoria, e `str()` nao compara nada; e a regra dura valia so no modulo de entrega.
#
# ESTA E A MESMA CORRECAO DE FORMA QUE A VARREDURA DE ROTULO JA RECEBEU: o alcance para de ser uma
# lista escrita a mao e passa a ser DERIVADO. Aqui ele sai de quem importa o que -- o modulo de
# entrega, quem o importa (direta ou transitivamente) e tudo o que esses importam: o conjunto de
# modulos cujo texto pode chegar ao documento. E a totalidade do alcance e verificada como particao,
# contra o universo que se enumera sozinho (os modulos do pacote), e nao prometida em comentario.
#
# E A REGRA DENTRO DO ALCANCE E A PROPRIEDADE, nao o nome do arquivo: enum de identidade que CHEGA A
# TEXTO ENTREGUE passa pela identidade. O discriminador e virar texto -- f-string, `str()`, `format`,
# `join` --, porque e isso que distingue o sitio perigoso do subscrito que so decide (coberto pela
# outra varredura) ou que so passa o valor adiante. Sem esse discriminador a regra dura em 51 modulos
# gritaria em 30 sitios legitimos, e guarda que grita no legitimo acaba desligada.

PACOTE = RAIZ / "src" / "safe_analytics"

# Chamadas que CONSTROEM TEXTO a partir do valor lido. Dentro de uma delas, o campo bruto esta a
# caminho do leitor humano.
CONSTROEM_TEXTO = {"str", "format", "join", "upper", "lower", "title", "capitalize"}

# As funcoes da identidade. Leitura de campo bruto dentro de uma delas e a propria identidade
# trabalhando, e nao um desvio dela.
CHAMADAS_DE_IDENTIDADE = {
    "para_documento", "codigo_de", "nao_reconhecido", "conta_como", "frase_de_contagem",
    "rotulo_do_codigo", "texto_da_trilha", "derivar", "divergencia_do_par", "codigo_de_rotulo",
    "frase_de_divergencia", "texto_do_cofre", "contar_por_codigo",
}

# Modulos do pacote declarados FORA do alcance, com motivo e condicao de saida. A particao abaixo
# cobra que nao haja mais nenhum: modulo que nao esta no alcance derivado nem aqui reprova NOMEANDO
# o modulo, que e o que faltava quando o nono sitio existia.
FORA_DO_ALCANCE = {
    "__init__.py": (
        "marcador do pacote: carrega so a versao, e nenhum caminho de entrega passa por ele -- ele e "
        "importado por todo mundo e nao importa ninguem, entao nao ha texto dele para chegar ao "
        "documento.",
        "nao sai: marcador de pacote nao carrega texto de enum",
    ),
}

# Leitura de campo bruto de enum que vira TEXTO dentro do alcance, declarada uma por uma, com
# CONTAGEM, motivo e condicao de saida. Mesma forma do furo declarado da varredura de rotulo: nao e
# "deixa passar", e divida com endereco, e contagem que muda reprova nomeando o arquivo.
#
# As duas entradas sao o mesmo homonimo: `roles["status"]` e NOME DE COLUNA da base do cliente, lido
# do mapa de papeis, e o texto construido com ele e SQL -- nao chega a leitor nenhum como rotulo. O
# enum `status` do dossie (checklist e reproducao) nao passa por aqui.
LEITURA_BRUTA_DECLARADA = {
    ("src/safe_analytics/negocio.py", "status"): (
        2,
        "roles['status']: nome da coluna de situacao da base do cliente, interpolado em SQL de "
        "negocio. Nao e enum do dossie e nao vira texto para leitor nenhum.",
        "nao sai: nome de coluna e identificador, e renomea-lo invalidaria analise gravada",
    ),
    ("src/safe_analytics/exportacao.py", "status"): (
        1,
        "roles['status']: o mesmo nome de coluna, interpolado na clausula do SQL exportado ao "
        "cliente. Identificador de coluna, nao rotulo de enum.",
        "nao sai: mesmo motivo do sitio de negocio.py",
    ),
}


def _importes_do_pacote() -> dict[str, set[str]]:
    """Para cada modulo do pacote, os modulos DO PROPRIO PACOTE que ele importa."""
    modulos = {caminho.stem: caminho for caminho in PACOTE.glob("*.py")}
    grafo: dict[str, set[str]] = {}
    for nome, caminho in modulos.items():
        vizinhos: set[str] = set()
        for no in ast.walk(ast.parse(caminho.read_text(encoding="utf-8"))):
            if isinstance(no, ast.ImportFrom) and no.level == 1:
                if no.module:
                    vizinhos.add(no.module.split(".")[0])
                vizinhos.update(alias.name for alias in no.names)
            elif isinstance(no, ast.Import):
                vizinhos.update(alias.name.split(".")[1] for alias in no.names
                                if alias.name.startswith("safe_analytics."))
        grafo[nome] = {vizinho for vizinho in vizinhos if vizinho in modulos}
    return grafo


def _fecho(grafo: dict[str, set[str]], inicio) -> set[str]:
    vistos: set[str] = set()
    pilha = list(inicio)
    while pilha:
        atual = pilha.pop()
        if atual in vistos:
            continue
        vistos.add(atual)
        pilha.extend(grafo.get(atual, ()))
    return vistos


def alcance_da_entrega() -> set[str]:
    """Os modulos cujo texto pode chegar ao documento entregue, DERIVADOS de quem importa o que.

    O modulo de entrega, quem o importa (direta ou transitivamente) e tudo o que esses importam. O
    terceiro termo e o que pega `audit.py`: ele nao e importado pelo modulo de entrega -- a trilha
    entra no dossie como ARGUMENTO, montada pelo `service`, que importa os dois.
    """
    grafo = _importes_do_pacote()
    entrega = Path(MODULO_DE_ENTREGA).stem
    importadores = {nome for nome in grafo if nome != entrega and entrega in _fecho(grafo, {nome})}
    return {f"{nome}.py" for nome in _fecho(grafo, {entrega} | importadores)}


def test_o_alcance_do_pino_e_derivado_e_a_particao_dos_modulos_e_total():
    """EIXO 1: modulo do pacote que nao esta no alcance derivado nem declarado fora reprova nomeando.

    Motivo esperado, se falhar: o alcance encolheu (ou um modulo novo entrou) e existe modulo cujo
    texto pode chegar ao documento sem ninguem varrer e sem ninguem declarar -- exatamente a posicao
    em que `audit.py` estava quando `dados v1, Nao apta` chegava ao PDF.

    MUTACAO POR EIXO desta guarda: tirando um modulo do alcance derivado (por exemplo `audit`), ele
    cai em nenhum dos dois conjuntos e este teste fica vermelho NOMEANDO o modulo. Guarda cujo
    alcance pode ser encolhido em silencio nao e guarda derivada.
    """
    universo = {caminho.name for caminho in PACOTE.glob("*.py")}
    assert len(universo) >= 50, f"so {len(universo)} modulo(s) no pacote; a enumeracao pode estar cega"
    alcance = alcance_da_entrega()
    fora = set(FORA_DO_ALCANCE)

    nos_dois = sorted(alcance & fora)
    assert not nos_dois, (
        f"modulo(s) ao mesmo tempo no alcance e declarado(s) fora: {nos_dois}. "
        "A particao e exclusiva: ou o texto dele pode chegar ao documento, ou nao pode."
    )
    em_nenhum = sorted(universo - alcance - fora)
    assert not em_nenhum, (
        "modulo(s) do pacote que o pino nao alcanca e ninguem declarou fora:\n"
        + "\n".join(f"  {nome}" for nome in em_nenhum)
        + "\n\nOu ele entra no alcance (se o texto dele pode chegar ao documento entregue), ou entra "
          "em FORA_DO_ALCANCE com motivo e condicao de saida. Alcance escrito a mao foi o que deixou "
          "o nono sitio passar."
    )
    sobrando = sorted(fora - universo)
    assert not sobrando, f"declaracao de fora-do-alcance para modulo que nao existe: {sobrando}"
    assert alcance | fora == universo
    # O proprio modulo de entrega esta no alcance, e os tres modulos do nono sitio tambem.
    for nome in (Path(MODULO_DE_ENTREGA).name, "audit.py", "service.py", "evidence.py"):
        assert nome in alcance, f"{nome} saiu do alcance derivado do pino"
    for nome, (motivo, saida) in FORA_DO_ALCANCE.items():
        assert len(motivo) > 60, f"{nome}: motivo curto demais"
        assert len(saida) > 20, f"{nome}: sem condicao de saida escrita"


def _leituras_brutas_que_viram_texto(fonte: str) -> list[tuple[int, str]]:
    """Linhas do modulo onde um campo bruto de enum e lido e vira TEXTO, fora da identidade."""
    achados: list[tuple[int, str]] = []

    def visitar(no, em_texto: bool, em_identidade: bool) -> None:
        if isinstance(no, ast.JoinedStr):
            em_texto = True
        if isinstance(no, ast.Call):
            chamada = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
            em_texto = em_texto or chamada in CONSTROEM_TEXTO
            em_identidade = em_identidade or chamada in CHAMADAS_DE_IDENTIDADE
        if (isinstance(no, ast.Subscript) and isinstance(no.slice, ast.Constant)
                and no.slice.value in CAMPOS_BRUTOS and not isinstance(no.ctx, ast.Store)
                and em_texto and not em_identidade):
            achados.append((no.lineno, no.slice.value))
        for filho in ast.iter_child_nodes(no):
            visitar(filho, em_texto, em_identidade)

    visitar(ast.parse(fonte), False, False)
    return achados


def test_enum_que_chega_a_texto_entregue_passa_pela_identidade_em_todo_o_alcance():
    """EIXO 2: campo bruto de enum virando texto, em QUALQUER modulo do alcance, reprova.

    A propriedade nao e sobre o nome do arquivo: enum de identidade que chega a texto entregue passa
    pela identidade. O nono sitio ficava de fora porque a regra dura valia num arquivo so.

    Motivo esperado, se falhar: um modulo do alcance voltou a montar texto com o rotulo gravado sem
    passar por `identidade` -- e esse texto chega ao documento do cliente congelado no idioma e na
    redacao do dia em que foi escrito, sem aviso quando o valor nao e reconhecido.
    """
    alcance = alcance_da_entrega()
    fora, lidos = [], 0
    medido: dict[tuple[str, str], int] = {}
    for caminho in sorted(PACOTE.glob("*.py")):
        nome = caminho.relative_to(RAIZ).as_posix()
        if caminho.name not in alcance:
            continue
        lidos += 1
        for linha, campo in _leituras_brutas_que_viram_texto(caminho.read_text(encoding="utf-8")):
            chave = (nome, campo)
            if chave in LEITURA_BRUTA_DECLARADA:
                medido[chave] = medido.get(chave, 0) + 1
                continue
            donos = sorted(e for e, c in CAMPO_BRUTO_POR_ENUM.items() if c == campo)
            fora.append(f"{nome}:{linha} monta texto com [{campo!r}] cru (enum {donos})")
    assert lidos >= 50, f"a varredura leu so {lidos} modulo(s) do alcance; ela pode estar cega"
    assert not fora, (
        "campo bruto de enum virando texto entregue sem passar pela identidade:\n" + "\n".join(fora)
        + "\n\nUse identidade.para_documento (item com o par rotulo/codigo) ou "
          "identidade.rotulo_do_codigo (so o codigo, como na trilha). O documento entregue nao pode "
          "imprimir enum que nenhuma guarda olhou."
    )
    # E a declaracao e conferida NOS DOIS SENTIDOS, com contagem: entrada que deixou de descrever o
    # repositorio serve para calar surpresa, e contagem que cresceu e sitio novo entrando calado.
    erradas = {}
    for chave, (quantos, motivo, saida) in LEITURA_BRUTA_DECLARADA.items():
        assert (RAIZ / chave[0]).is_file(), f"{chave}: arquivo declarado nao existe"
        assert chave[0] in {f"src/safe_analytics/{n}" for n in alcance}, f"{chave}: declarado fora do alcance"
        assert len(motivo) > 60, f"{chave}: motivo curto demais"
        assert len(saida) > 20, f"{chave}: sem condicao de saida escrita"
        if medido.get(chave, 0) != quantos:
            erradas[chave] = (medido.get(chave, 0), quantos)
    assert not erradas, (
        "leitura bruta declarada cuja contagem nao fecha (medido, escrito): "
        + ", ".join(f"{chave}: medido {m}, escrito {e}" for chave, (m, e) in sorted(erradas.items()))
        + ". Contagem de excecao que nao fecha e afirmacao mais larga que o medido."
    )


# Os sitios NOVOS que o alcance derivado passou a cobrir, com o sitio do documento que cada um
# alimenta. Um caso de bateria por sitio, afirmando o texto que chega ao documento.
SITIOS_NOVOS_NO_ALCANCE = (
    ("src/safe_analytics/audit.py", "detalhe do evento na tabela da trilha, secao 11"),
    ("src/safe_analytics/evidence.py", "resultado do criterio de aptidao, secao 3"),
    ("src/safe_analytics/audit_checks.py", "evidencia do item de qualidade do checklist, secao 2"),
)


def test_os_sitios_novos_do_alcance_estao_inventariados_e_consertados():
    """Sitio novo alcancado sem caso de bateria e alcance que cresceu sem medir nada."""
    alcance = alcance_da_entrega()
    for arquivo, sitio in SITIOS_NOVOS_NO_ALCANCE:
        assert (RAIZ / arquivo).is_file(), f"{arquivo} nao existe"
        assert Path(arquivo).name in alcance, f"{arquivo} nao esta no alcance derivado"
        assert len(sitio) > 20, f"{arquivo}: o sitio do documento nao esta descrito"
        # E nenhum deles le campo bruto virando texto: eles foram CONSERTADOS, nao declarados.
        achados = _leituras_brutas_que_viram_texto((RAIZ / arquivo).read_text(encoding="utf-8"))
        nao_declarados = [(linha, campo) for linha, campo in achados
                          if (arquivo, campo) not in LEITURA_BRUTA_DECLARADA]
        assert not nao_declarados, (
            f"{arquivo} ({sitio}): sitio novo voltou a montar texto com campo bruto: {nao_declarados}"
        )


# =============================================================================================
# RODADA 3, ACHADO A: a apresentacao vem do CODIGO, e discordancia do par e NOMEADA
# =============================================================================================
#
# A versao anterior de `para_documento` imprimia `item[rotulo]` e so acrescentava o aviso. Com o
# codigo VALIDO, o rotulo gravado nunca era consultado -- `_derivar` devolve antes de olha-lo --,
# entao rotulo que nenhuma tabela conhece saia LIMPO no PDF e no DOCX dos sete enums do dossie.
# Medido, com o codigo preservado e o rotulo trocado por "Texto Que Nenhuma Tabela Conhece":
#
#   situacao / faixa / reproducao / checklist / severidade / avaliacao / relevancia
#   no PDF=True  no DOCX=True  COM aviso=False
#
# Falsificava a promessa do corpo da PR em letra: "valor gravado que nenhuma tabela reconhece recebe
# uma marca declarada". E A BATERIA NAO PODIA VER: `_dossie_de_cliente_antigo` apagava o codigo
# antes de plantar o rotulo, entao a cena era INATINGIVEL. Auxiliar de fixture que fecha uma
# combinacao e uma guarda invisivel -- nenhum teste fica vermelho por causa dele.
#
# A propriedade agora: com codigo valido, o texto impresso e o rotulo do mapa DE HOJE para aquele
# codigo (o idioma da sessao, nao o que estava gravado), e rotulo gravado que nao resolve para
# aquele codigo aparece NOMEADO, pelo mesmo mecanismo que o campo de contagem gravado. Isso vale
# para o passo 5 inteiro, quando codigo valido com rotulo em outro idioma passa a ser o caso normal.

# Rotulo que nenhuma tabela, viva ou congelada, conhece.
ROTULO_FORA_DO_MAPA = "Texto Que Nenhuma Tabela Conhece"

# E, para o segundo eixo, rotulo que resolve para um codigo DIFERENTE do gravado: o caso mais
# incomodo, porque o texto gravado e um rotulo legitimo -- so nao e o daquele codigo.
ROTULO_DE_OUTRO_CODIGO = {"situacao": "Apta", "codigo_esperado": "nao_apta"}


def test_o_auxiliar_de_fixture_monta_a_cena_de_codigo_valido_com_rotulo_estranho():
    """A cena que ficou inatingivel por tres rodadas tem de ser montavel, e isto o cobra.

    Motivo esperado, se falhar: o auxiliar voltou a apagar o codigo junto com o plantio do rotulo, e
    a bateria do achado A passa a medir a mesma porta que a bateria antiga -- verde por a cena ter
    deixado de existir, nao por o conserto estar de pe.
    """
    base = {"parecer": {"situacao": "Não apta", "codigo": "nao_apta", "checklist_codigo": {}},
            "aptidao": {"faixa": "Alta", "codigo": "alta"},
            "checklist": [{"status": "Conforme", "codigo": "conforme"}],
            "pontos": [], "criterios_analise": [], "resultados": [],
            "reprodutibilidade": {"paineis": [], "contagem_codigo": {}}}
    cena = _dossie_de_cliente_antigo(base, "situacao", "situacao", ROTULO_FORA_DO_MAPA, apagar_codigo=False)
    assert cena["parecer"]["situacao"] == ROTULO_FORA_DO_MAPA, "o rotulo estranho nao foi plantado"
    assert cena["parecer"]["codigo"] == "nao_apta", (
        "o auxiliar apagou o codigo: a cena 'codigo valido com rotulo desconhecido' voltou a ser "
        "inatingivel, e e ela que o achado A exige medir"
    )
    assert cena["checklist"][0]["codigo"] == "conforme", "o auxiliar apagou codigo de outro item"
    # E a outra ponta continua funcionando: apagando, o codigo some mesmo.
    antiga = _dossie_de_cliente_antigo(base, "situacao", "situacao", ROTULO_FORA_DO_MAPA)
    assert "codigo" not in antiga["parecer"], "a ponta 'codigo ausente' deixou de ser montavel"


def _plantar_rotulo_com_codigo_valido(service, analise: str, enum: str, rotulo: str) -> dict:
    """Grava no cofre o dossie com o rotulo trocado e TODOS os codigos preservados."""
    gravado = service.vault.read_json(f"auditorias/{analise}")
    antigo = _dossie_de_cliente_antigo(gravado, enum, CAMPO_DO_ENUM[enum], rotulo, apagar_codigo=False)
    service.vault.write_json(f"auditorias/{analise}", antigo)
    return gravado


@pytest.mark.parametrize("enum,sitio", EIXOS_DO_DOCUMENTO, ids=[e for e, _ in EIXOS_DO_DOCUMENTO])
def test_o_documento_imprime_o_rotulo_do_codigo_e_nao_o_gravado(dossie_gerado, tmp_path, enum, sitio):
    """Um caso por enum: codigo valido e rotulo fora do mapa -- o documento imprime o do MAPA.

    Motivo esperado, se falhar: o documento imprimiu o rotulo gravado como se tivesse entendido,
    porque a identidade olhou so o campo de codigo -- o dano do achado A, naquele eixo. Ou a
    discordancia entre o rotulo gravado e o codigo nao foi nomeada em lugar nenhum do documento.
    """
    service, analise, _ = dossie_gerado
    gravado = _plantar_rotulo_com_codigo_valido(service, analise, enum, ROTULO_FORA_DO_MAPA)
    revisao_antes = service.vault.read_json(f"revisoes/{analise}")
    if enum == "decisao":
        # Revisao com o par discordante: codigo valido ao lado de um rotulo que ninguem conhece.
        service.vault.write_json(f"revisoes/{analise}", {
            "revisor": "Auditor", "decisao": ROTULO_FORA_DO_MAPA, "decisao_codigo": "aprovado",
            "comentario": "", "dossie_sha256": gravado["sha256"],
            "registrado_em": "2026-01-01T00:00:00+00:00"})
    try:
        lido = service.get_dossier(analise)
        alvo = lido["revisao"] if enum == "decisao" else _alvo_do_enum_com_rotulo(lido, enum, ROTULO_FORA_DO_MAPA)
        _, campo_do_codigo = CAMPO_GRAVADO[enum]
        codigo = codigo_de(alvo, enum, campo_do_codigo)
        assert codigo != CODIGO_NAO_RECONHECIDO, (
            f"{enum}: o codigo foi apagado junto com o plantio; este caso mediria a porta antiga"
        )
        # 1. A identidade apresenta o rotulo do mapa DE HOJE, e nao o texto gravado.
        assert para_documento(alvo, enum) == ENUMS[enum][codigo], (
            f"{enum} ({sitio}): a apresentacao veio do rotulo gravado "
            f"({para_documento(alvo, enum)!r}) e nao do codigo {codigo!r}"
        )
        # 2. A discordancia esta NOMEADA, com o endereco do campo no dossie.
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or []) if d["gravado"] == ROTULO_FORA_DO_MAPA]
        assert len(divergencias) == 1, (
            f"{enum} ({sitio}): o rotulo gravado discorda do codigo e a divergencia nao foi nomeada: "
            f"{lido.get(CAMPO_DE_DIVERGENCIA)}"
        )
        assert divergencias[0]["derivado"] == codigo

        # 3. E O DOCUMENTO ENTREGUE. O rotulo gravado aparece UMA vez -- na linha da divergencia --
        #    e nenhuma no sitio do enum, que e onde ele saia limpo.
        destino = tmp_path / "entrega"
        destino.mkdir()
        service.export_dossier(analise, "pdf", str(destino), "dossie")
        service.export_dossier(analise, "docx", str(destino), "dossie")
        for formato, texto in (("pdf", _texto_do_pdf(destino / "dossie.pdf")),
                               ("docx", _texto_do_docx(destino / "dossie.docx"))):
            comprimido = _sem_espaco(texto)
            assert _sem_espaco(divergencias[0]["campo"]) in comprimido, (
                f"{enum} ({sitio}): o {formato} nao nomeia a divergencia do campo "
                f"{divergencias[0]['campo']}; o rotulo gravado discorda do codigo e o documento cala"
            )
            quantas = comprimido.count(_sem_espaco(ROTULO_FORA_DO_MAPA))
            assert quantas == 1, (
                f"{enum} ({sitio}): o rotulo fora do mapa aparece {quantas} vez(es) no {formato} e "
                "deveria aparecer exatamente 1 (na linha da divergencia). Mais de uma significa que "
                "o sitio do enum continua imprimindo o texto gravado como se o tivesse entendido."
            )
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)
        if revisao_antes is None:
            service.vault.delete(f"revisoes/{analise}")
        else:
            service.vault.write_json(f"revisoes/{analise}", revisao_antes)


def test_rotulo_gravado_que_resolve_para_outro_codigo_e_nomeado_e_nao_impresso(dossie_gerado, tmp_path):
    """O caso mais incomodo: o rotulo gravado e legitimo -- so nao e o daquele codigo.

    Motivo esperado, se falhar: o documento imprimiu "Apta" para um dossie cujo codigo diz
    `nao_apta`. Aqui nao ha texto estranho nenhum para levantar suspeita: o veredito simplesmente
    troca de sinal, e e o pior formato possivel deste defeito.
    """
    service, analise, _ = dossie_gerado
    gravado = _plantar_rotulo_com_codigo_valido(service, analise, "situacao", ROTULO_DE_OUTRO_CODIGO["situacao"])
    try:
        lido = service.get_dossier(analise)
        assert lido["parecer"]["codigo"] == ROTULO_DE_OUTRO_CODIGO["codigo_esperado"]
        # O veredito impresso vem do codigo, nao do rotulo gravado.
        vereditos = [bloco[1] for bloco in blocks_do_documento(lido) if bloco[0] == "verdict"]
        assert vereditos == [ENUMS["situacao"][ROTULO_DE_OUTRO_CODIGO["codigo_esperado"]]], (
            f"o veredito impresso foi {vereditos}, e o codigo gravado diz "
            f"{ROTULO_DE_OUTRO_CODIGO['codigo_esperado']!r}"
        )
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or []) if d["campo"] == "parecer.situacao"]
        assert len(divergencias) == 1 and divergencias[0]["gravado"] == ROTULO_DE_OUTRO_CODIGO["situacao"], (
            f"rotulo de outro codigo nao foi nomeado: {lido.get(CAMPO_DE_DIVERGENCIA)}"
        )
        destino = tmp_path / "entrega"
        destino.mkdir()
        service.export_dossier(analise, "docx", str(destino), "dossie")
        texto = _sem_espaco(_texto_do_docx(destino / "dossie.docx"))
        assert _sem_espaco("parecer.situacao") in texto, "o documento nao nomeia a discordancia do par"
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)


def _alvo_do_enum_com_rotulo(dossie: dict, enum: str, rotulo: str) -> dict:
    """O item que carrega o rotulo plantado daquele enum."""
    if enum == "situacao":
        return dossie["parecer"]
    if enum == "faixa":
        return dossie["aptidao"]
    if enum == "reproducao":
        return next(p for p in dossie["reprodutibilidade"]["paineis"] if p["status"] == rotulo)
    return {"checklist": dossie["checklist"], "severidade": dossie["pontos"],
            "avaliacao": dossie["criterios_analise"], "relevancia": dossie["resultados"]}[enum][0]


def blocks_do_documento(dossie: dict):
    from safe_analytics.audit_report import blocks
    return blocks(dossie)


# =============================================================================================
# RODADA 3, NONO SITIO: um caso por sitio NOVO que o alcance derivado passou a cobrir
# =============================================================================================


def test_a_trilha_leva_o_codigo_e_o_documento_imprime_o_rotulo_do_mapa(dossie_gerado, tmp_path):
    """Sitio novo 1: `audit._describe` -> secao 11 do documento entregue.

    Medido antes: `self.audit.append("dossie_gerado", ..., situacao=dossier["parecer"]["situacao"])`
    gravava o ROTULO, `_describe` o colava no detalhe com `str()` e a secao 11 imprimia
    `dados v1, Não apta` no PDF do cliente -- rotulo congelado no instante do evento, nunca mais
    conferido nem traduzido.

    Motivo esperado, se falhar: a trilha voltou a gravar rotulo, ou o detalhe deixou de passar pela
    identidade e codigo estranho na trilha sai sem aviso.
    """
    from safe_analytics.identidade import texto_da_trilha

    service, analise, _ = dossie_gerado
    gravado = service.vault.read_json(f"auditorias/{analise}")
    trilha_antes = Path(service.audit.path).read_bytes()
    try:
        # O que o produto grava hoje: o CODIGO. Mais um evento com codigo que ninguem conhece.
        service.audit.append("dossie_gerado", analise=analise, sha256="x" * 64,
                             situacao_codigo="codigo_que_ninguem_conhece", versao_dados=1)
        eventos = service.audit.events_for(analise)
        # `build_dossier` guarda exatamente isto em `trilha.eventos`; plantar o resultado de
        # `events_for` reproduz aquela atribuicao sem pagar outra geracao de dossie.
        plantado = json.loads(json.dumps(gravado))
        plantado["trilha"]["eventos"] = eventos
        service.vault.write_json(f"auditorias/{analise}", plantado)

        # 1. Nenhum detalhe da trilha carrega rotulo de enum colado por `str()`.
        detalhes = [evento["detalhe"] for evento in eventos]
        assert any(AVISO_NAO_RECONHECIDO in detalhe for detalhe in detalhes), (
            f"o codigo estranho da trilha saiu sem aviso: {detalhes}"
        )
        gerados = [d for d in detalhes if ENUMS["situacao"]["nao_apta"] in d]
        assert gerados, f"o evento de geracao perdeu a situacao: {detalhes}"

        # 2. E o DOCUMENTO entregue imprime os dois, pela identidade.
        destino = tmp_path / "trilha"
        destino.mkdir()
        service.export_dossier(analise, "pdf", str(destino), "dossie")
        service.export_dossier(analise, "docx", str(destino), "dossie")
        for formato, texto in (("pdf", _texto_do_pdf(destino / "dossie.pdf")),
                               ("docx", _texto_do_docx(destino / "dossie.docx"))):
            comprimido = _sem_espaco(texto)
            assert _sem_espaco(ENUMS["situacao"]["nao_apta"]) in comprimido, (
                f"a secao 11 do {formato} nao traz o rotulo do codigo gravado na trilha; a leitura "
                "do documento pode estar cega"
            )
            assert _sem_espaco(AVISO_NAO_RECONHECIDO) in comprimido, (
                f"a secao 11 do {formato} imprimiu identidade de trilha SEM o aviso: codigo que "
                "nenhuma tabela conhece saindo limpo no documento do cliente"
            )
        # 3. E o evento gravado no cofre nao tem rotulo nenhum dentro.
        bruto = Path(service.audit.path).read_text(encoding="utf-8")
        for rotulo in ENUMS["situacao"].values():
            assert f'"{rotulo}"' not in bruto, (
                f"a trilha gravou o rotulo {rotulo!r}: rotulo congelado na trilha e o nono sitio de volta"
            )
        assert texto_da_trilha({"situacao_codigo": "nao_apta"}) == ENUMS["situacao"]["nao_apta"]
    finally:
        service.vault.write_json(f"auditorias/{analise}", gravado)
        Path(service.audit.path).write_bytes(trilha_antes)


def test_a_evidencia_e_o_criterio_de_aptidao_saem_pelo_mapa_e_nao_pelo_rotulo_gravado(dossie_gerado):
    """Sitios novos 2 e 3: os dois textos que CONGELAVAM o rotulo da faixa dentro do dossie.

    `evidence._relevance_of_analysis` escrevia `criterios_analise[].resultado` com `fit['faixa']`, e
    `audit_checks.build_checklist` escrevia `checklist[].evidencia` com o mesmo campo. Os dois textos
    sao gravados no cofre e impressos verbatim pelo documento (secoes 3 e 2), entao rotulo colado
    aqui chega ao cliente sem passar por guarda nenhuma -- o mesmo sitio que a trilha era.

    Motivo esperado, se falhar: um dos dois voltou a colar o rotulo gravado, e o texto gravado no
    dossie passa a discordar do mapa de hoje.
    """
    from safe_analytics.audit_checks import build_checklist
    from safe_analytics.evidence import _relevance_of_analysis

    service, analise, _ = dossie_gerado
    lido = service.get_dossier(analise)
    faixa_hostil = {"nota": 42.0, "faixa": ROTULO_FORA_DO_MAPA, "codigo": "baixa", "dimensoes": []}

    # Sitio 2: o criterio de aptidao.
    criterios = _relevance_of_analysis(
        {"linhas": 3000}, {"meses": 12}, faixa_hostil,
        [{"escolhido": True, "codigo": "alta"}],
        {"contagem_codigo": {"reproduzido": 1, "divergente": 0}, "total": 1}, [])
    resultado = next(c["resultado"] for c in criterios if c["criterio"] == "Aptidão dos dados")
    assert ENUMS["faixa"]["baixa"] in resultado, (
        f"o criterio de aptidao nao traz o rotulo do codigo gravado: {resultado!r}"
    )
    assert ROTULO_FORA_DO_MAPA not in resultado, (
        f"o criterio de aptidao colou o rotulo GRAVADO no texto do dossie: {resultado!r}. Esse texto "
        "e impresso verbatim na secao 3 do documento entregue."
    )

    # Sitio 3: a evidencia do item de qualidade do checklist.
    dossie = json.loads(json.dumps(lido))
    dossie["aptidao"] = faixa_hostil
    evidencias = [item["evidencia"] for item in build_checklist(dossie)
                  if item["pergunta"].startswith("A aptidão dos dados")]
    assert evidencias, "o item de qualidade do checklist mudou de pergunta; o caso mediria vazio"
    assert ENUMS["faixa"]["baixa"] in evidencias[0], f"a evidencia perdeu o rotulo do codigo: {evidencias[0]!r}"
    assert ROTULO_FORA_DO_MAPA not in evidencias[0], (
        f"a evidencia do checklist colou o rotulo GRAVADO: {evidencias[0]!r}. Esse texto e impresso "
        "verbatim na secao 2 do documento entregue."
    )

    # E o controle: faixa sem codigo valido sai COM o aviso nos dois textos.
    sem_codigo = {"nota": 42.0, "faixa": ROTULO_FORA_DO_MAPA, "codigo": "nao_existe", "dimensoes": []}
    criterios = _relevance_of_analysis(
        {"linhas": 3000}, {"meses": 12}, sem_codigo,
        [{"escolhido": True, "codigo": "alta"}],
        {"contagem_codigo": {"reproduzido": 1, "divergente": 0}, "total": 1}, [])
    resultado = next(c["resultado"] for c in criterios if c["criterio"] == "Aptidão dos dados")
    assert AVISO_NAO_RECONHECIDO in resultado, f"codigo estranho saiu sem aviso no criterio: {resultado!r}"
    dossie["aptidao"] = sem_codigo
    evidencias = [item["evidencia"] for item in build_checklist(dossie)
                  if item["pergunta"].startswith("A aptidão dos dados")]
    assert AVISO_NAO_RECONHECIDO in evidencias[0], f"codigo estranho saiu sem aviso na evidencia: {evidencias[0]!r}"


# =============================================================================================
# RODADA 3, ACHADO D: o que a divergencia imprime tem forma e tamanho decididos por NOS
# =============================================================================================
#
# A linha da divergencia interpolava `str()` do dicionario lido do cofre, verbatim e em *repr* de
# Python. Medido, com `parecer.checklist_codigo` plantado:
#
#   Gravado: {'ACHADO AUTORAL DO ANALISTA <b>marcado</b> & cliente ACME-12345': 99, 'conforme': 1}
#
# O escape de XML fecha injecao, entao nao e segredo cruzando fronteira. O que sobra e o
# alargamento: forma e TAMANHO do que chega ao entregavel decididos pelo conteudo do cofre, num
# campo que antes nunca era impresso. Agora a frase e montada campo por campo, com teto, e o corte
# e NOMEADO -- texto cortado em silencio e um valor que o leitor acredita estar inteiro.

CENAS_DO_COFRE_HOSTIL = (
    ("chave hostil", {"ACHADO AUTORAL DO ANALISTA <b>marcado</b> & cliente ACME-12345": 99, "conforme": 1}),
    ("chave longa", {"C" * 400: 1, "conforme": 2}),
    ("dicionario grande", {f"chave_{i}": i for i in range(200)}),
)


@pytest.mark.parametrize("cena,gravado", CENAS_DO_COFRE_HOSTIL, ids=[c for c, _ in CENAS_DO_COFRE_HOSTIL])
def test_a_frase_da_divergencia_tem_teto_e_nomeia_o_corte(dossie_gerado, tmp_path, cena, gravado):
    """Tres cenas: o documento sai legivel e truncado NOMEANDO o truncamento, nas tres.

    Motivo esperado, se falhar: o documento voltou a imprimir conteudo do cofre com forma e tamanho
    decididos pelo conteudo -- `repr` de dicionario, sem teto --, ou cortou sem dizer.
    """
    from safe_analytics.identidade import AVISO_DE_CORTE, TETO_DE_ITENS, TETO_DO_VALOR, texto_do_cofre

    service, analise, _ = dossie_gerado
    original = service.vault.read_json(f"auditorias/{analise}")
    plantado = json.loads(json.dumps(original))
    plantado["parecer"]["checklist_codigo"] = gravado
    service.vault.write_json(f"auditorias/{analise}", plantado)
    try:
        lido = service.get_dossier(analise)
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or []) if d["campo"] == "parecer.checklist_codigo"]
        assert len(divergencias) == 1, f"{cena}: a divergencia do campo gravado nao foi nomeada"
        frase = frase_de_divergencia(divergencias[0])

        # 1. Forma decidida por nos: nunca o `repr` do dicionario.
        assert "{'" not in frase and '{"' not in frase, (
            f"{cena}: a frase voltou a imprimir repr de dicionario do cofre: {frase[:200]!r}"
        )
        assert "parecer.checklist_codigo" in frase, f"{cena}: a frase perdeu o nome do campo"
        # 2. Tamanho decidido por nos, e O LIMITE VEM DO QUE GOVERNA ESTE SEGMENTO.
        #
        # O limite anterior -- `(TETO_DO_VALOR * 2 + 4) * TETO_DE_ITENS + 40`, 784 caracteres --
        # NAO PRENDIA NADA, e isso esta medido desligando teto por teto no fonte do produto e
        # rodando a suite inteira em cada rodada:
        #   - o segmento medido fica entre 92 e 98 caracteres contra 784: folga de quase oito vezes;
        #   - com o teto POR VALOR desligado, quem acusa -- e so na cena "chave hostil" -- e o aviso
        #     de corte do item 3 abaixo, nunca esta linha;
        #   - com o teto POR ITEM desligado, as tres cenas ficam VERDES: o dicionario de 200 itens
        #     sai com os 200 e nada aqui percebe;
        #   - com o TETO DA FRASE desligado, que e justamente quem governa, as tres cenas tambem
        #     ficam verdes. O limite era cego ao unico teto que o prende.
        #
        # QUEM GOVERNA: o segmento e parte de uma frase presa em `TETO_DA_FRASE`, e quem o corta e
        # `corte = max(folga // 2, TETO_DO_VALOR)` -- o corte efetivo, COM O PISO QUE ELE TEM. Esse
        # corte vale 221 caracteres, e e um teto que o segmento ALCANCA: basta o conteudo do cofre
        # crescer. Por isso ele prende, e 784 nao prendia.
        #
        # O LIMITE E PEDIDO AO PRODUTO, e nao recalculado aqui. A sonda e A MESMA divergencia --
        # mesmo campo e mesmo `tipo_inesperado`, logo exatamente o mesmo orcamento de folga -- com
        # um gravado que estoura o teto da frase com certeza; o limite e o tamanho do segmento que o
        # produto devolve cortado. Copiar a expressao do corte para ca faria este limite medir a si
        # mesmo, que e a classe de defeito que esta serie ja pagou.
        #
        # E A SONDA TEM DE TER SIDO CORTADA PELA FRASE, conferido contra o texto do cofre sem esse
        # teto. A marca de corte sozinha NAO serve de prova: o teto por valor e o teto por item
        # tambem marcam corte, e as chaves da sonda estouram o teto por valor de todo jeito. Com o
        # teto da frase desligado no fonte, os dois tamanhos empatam e esta conferencia reprova --
        # e e assim que esta linha morre quando o que governa deixa de governar.
        gravado_da_sonda = {f"{'K' * 70}-{i}": "V" * 70 for i in range(TETO_DE_ITENS + 2)}
        sonda = dict(divergencias[0], gravado=gravado_da_sonda)
        limite = len(frase_de_divergencia(sonda).split("Gravado: ")[1].split(". Recalculado")[0])
        assert limite < len(texto_do_cofre(gravado_da_sonda)), (
            f"{cena}: a sonda do limite saiu com {limite} caracteres, o mesmo tamanho que o texto "
            f"do cofre sem o teto da frase: o teto da frase nao cortou, entao o limite abaixo nao e "
            f"o corte efetivo e nao mede nada"
        )
        teto = len(frase.split("Gravado: ")[1].split(". Recalculado")[0])
        assert teto <= limite, (
            f"{cena}: o trecho do valor gravado tem {teto} caracteres, acima do corte efetivo da "
            f"frase ({limite}): o teto da frase deixou de governar o tamanho deste segmento"
        )
        # 3. E o corte e NOMEADO sempre que houve corte.
        cortou = len(gravado) > TETO_DE_ITENS or any(len(str(c)) > TETO_DO_VALOR for c in gravado)
        assert cortou, f"{cena}: a cena nao estoura teto nenhum; ela mediria vazio"
        assert AVISO_DE_CORTE in frase, f"{cena}: a frase cortou e nao disse: {frase[:300]!r}"

        # 4. E o DOCUMENTO entregue sai, legivel e com a mesma frase.
        destino = tmp_path / "hostil"
        destino.mkdir()
        service.export_dossier(analise, "docx", str(destino), "dossie")
        texto = _texto_do_docx(destino / "dossie.docx")
        assert "parecer.checklist_codigo" in texto, f"{cena}: o documento nao nomeia a divergencia"
        assert AVISO_DE_CORTE in texto, f"{cena}: o documento cortou e nao disse"
        assert "{'" not in texto, f"{cena}: repr de dicionario do cofre no documento entregue"
    finally:
        service.vault.write_json(f"auditorias/{analise}", original)


def test_o_teto_da_frase_nao_corta_o_que_cabe():
    """Controle: teto que corta sempre nao e teto, e aviso que aparece sempre nao avisa nada."""
    from safe_analytics.identidade import AVISO_DE_CORTE

    frase = frase_de_divergencia({"campo": "parecer.checklist_codigo",
                                  "gravado": {"conforme": 3},
                                  "derivado": {"conforme": 1, "atencao": 0}})
    assert AVISO_DE_CORTE not in frase, f"a frase disse que cortou sem ter cortado: {frase!r}"
    assert "conforme: 3" in frase and "atencao: 0" in frase, f"a frase perdeu campo que cabia: {frase!r}"


def test_os_dois_mapas_congelados_da_trilha_sao_disjuntos():
    """A leitura de entrada antiga da trilha resolve o rotulo contra os dois enums que ela registra.

    Se um rename fizesse os dois mapas congelados compartilharem um rotulo, a leitura passaria a
    escolher um dos dois em silencio -- e a secao 11 diria "Aprovado" para uma situacao, ou o
    contrario. A disjuncao e o que torna aquela leitura nao-ambigua, entao ela e cobrada aqui.
    """
    from safe_analytics.identidade import ENUM_DA_TRILHA
    from safe_analytics.rotulos_auditoria import GRAVADOS_0_22

    enums = sorted(set(ENUM_DA_TRILHA.values()))
    assert len(enums) == 2, f"a trilha passou a registrar {enums}; revise esta guarda"
    primeiro, segundo = (set(GRAVADOS_0_22[enum]) for enum in enums)
    comuns = sorted(primeiro & segundo)
    assert not comuns, (
        f"os mapas congelados de {enums} compartilham {comuns}: a leitura de entrada antiga da "
        "trilha fica ambigua e escolhe um dos dois em silencio"
    )
    for campo, enum in ENUM_DA_TRILHA.items():
        assert enum in ENUMS, f"{campo}: enum {enum!r} nao existe no mapa"
        assert campo.endswith("_codigo"), f"{campo}: campo de codigo da trilha sem o sufixo declarado"


# =============================================================================================
# RODADA 5, ACHADO D (2a e ultima rodada): nenhuma PROFUNDIDADE do cofre chega como `repr`
# =============================================================================================
#
# A rodada anterior fechou o primeiro nivel e deixou o resto aberto: `texto_do_cofre` desmontava o
# dicionario de fora e imprimia cada valor com `str()`, entao valor ANINHADO voltava a sair como
# `repr` de Python -- e SEM o aviso de corte, porque o `repr` cabia nos 60 caracteres. Medido no PDF
# e no DOCX entregues:
#
#   Gravado: divergente: {'ACHADO AUTORAL <b>x</b>': 1, 'cliente': 'ACME-12345'}.
#
# As tres cenas da bateria ficavam verdes porque NENHUMA ANINHAVA: a asercao "a frase nao tem repr de
# dicionario" era verdadeira exatamente no formato que o teste construia. Promessa medida so onde
# vale -- a classe que esta serie ja pagou quatro vezes.
#
# Agora a desmontagem e recursiva e sem fundo, o teto vale para a FRASE INTEIRA, e o corte e nomeado
# no nivel em que acontece. As tres cenas ganham versao ANINHADA, e entram o aninhamento fundo e o
# valor que nao e dicionario nem lista.

# Marcas de `repr` de recipiente de Python. Se alguma aparecer no documento, a forma do que o cliente
# le voltou a ser escolhida pelo conteudo do cofre.
MARCAS_DE_REPR = ("{'", '{"', "['", '["', "', '", '", "', "{}", "[]")

# As cenas hostis, agora com a PROFUNDIDADE de cada uma declarada. `nivel` e o que a falha nomeia.
CENAS_ANINHADAS = (
    ("chave hostil aninhada", 2,
     {"divergente": {"ACHADO AUTORAL DO ANALISTA <b>marcado</b> & cliente ACME-12345": 1}, "conforme": 1}),
    ("chave longa aninhada", 2,
     {"divergente": {"C" * 400: 1}, "conforme": 2}),
    ("dicionario grande aninhado", 2,
     {"divergente": {f"chave_{i}": i for i in range(200)}, "conforme": 1}),
    ("lista aninhada", 2,
     {"divergente": ["ACHADO AUTORAL DO ANALISTA", "cliente ACME-12345"], "conforme": 1}),
    ("aninhamento fundo", 6,
     {"a": {"b": {"c": {"d": {"e": {"f": "ACME-12345"}}}}}}),
    # Esta cena existe pelo TETO DA FRASE: oito chaves cujos valores sao dicionarios de oito chaves
    # passam de mil caracteres com teto so por valor, e viravam um paragrafo no documento do cliente.
    ("dicionario de dicionarios", 2,
     {f"k{i}": {f"j{j}": j for j in range(8)} for i in range(8)}),
    ("valor que nao e dicionario nem lista", 1, {"divergente": 3.14159, "conforme": True}),
)


@pytest.mark.parametrize("cena,nivel,gravado", CENAS_ANINHADAS, ids=[c for c, _, _ in CENAS_ANINHADAS])
def test_nenhuma_profundidade_do_cofre_chega_ao_documento_como_repr(dossie_gerado, tmp_path, cena, nivel, gravado):
    """Um caso por cena aninhada: o documento entregue nao tem `repr` em NIVEL nenhum.

    Motivo esperado, se falhar: a desmontagem voltou a ter fundo e, abaixo dele, a forma do que o
    cliente le e escolhida pelo conteudo do cofre outra vez -- o achado D por uma porta que as cenas
    planas nao abrem.
    """
    from safe_analytics.identidade import TETO_DA_FRASE

    service, analise, _ = dossie_gerado
    original = service.vault.read_json(f"auditorias/{analise}")
    plantado = json.loads(json.dumps(original))
    plantado["reprodutibilidade"]["contagem_codigo"] = gravado
    service.vault.write_json(f"auditorias/{analise}", plantado)
    try:
        lido = service.get_dossier(analise)
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or [])
                        if d["campo"] == "reprodutibilidade.contagem_codigo"]
        assert len(divergencias) == 1, f"{cena} (nivel {nivel}): a divergencia nao foi nomeada"
        frase = frase_de_divergencia(divergencias[0])

        # 1. Forma decidida por nos, em QUALQUER nivel.
        presentes = [marca for marca in MARCAS_DE_REPR if marca in frase]
        assert not presentes, (
            f"{cena}: `repr` de recipiente de Python na frase, no NIVEL {nivel} do valor gravado "
            f"({presentes}). A desmontagem tem de ser recursiva: um nivel abaixo do fundo, a forma "
            f"do que o cliente le volta a ser escolhida pelo conteudo do cofre.\n  frase: {frase[:300]!r}"
        )
        # 2. Tamanho decidido por nos, na FRASE INTEIRA.
        assert len(frase) <= TETO_DA_FRASE, (
            f"{cena} (nivel {nivel}): a frase tem {len(frase)} caracteres e o teto da frase inteira "
            f"e {TETO_DA_FRASE}. Teto por valor nao segura dicionario de dicionarios."
        )
        # 3. E o DOCUMENTO entregue, nos dois formatos.
        destino = tmp_path / "aninhado"
        destino.mkdir()
        service.export_dossier(analise, "pdf", str(destino), "dossie")
        service.export_dossier(analise, "docx", str(destino), "dossie")
        for formato, texto in (("pdf", _texto_do_pdf(destino / "dossie.pdf")),
                               ("docx", _texto_do_docx(destino / "dossie.docx"))):
            assert _sem_espaco("reprodutibilidade.contagem_codigo") in _sem_espaco(texto), (
                f"{cena}: o {formato} nao nomeia a divergencia; a leitura do documento pode estar cega"
            )
            presentes = [marca for marca in MARCAS_DE_REPR if marca in texto]
            assert not presentes, (
                f"{cena}: `repr` de recipiente de Python no {formato} ENTREGUE, no nivel {nivel} "
                f"({presentes}). O conteudo do cofre escolheu a forma do documento do cliente."
            )
    finally:
        service.vault.write_json(f"auditorias/{analise}", original)


def test_o_corte_e_nomeado_no_nivel_em_que_acontece():
    """O aviso de corte no nivel certo: resumo por tipo e tamanho abaixo do teto de niveis.

    Sem este caso, a recursao poderia cortar em silencio no fundo -- e valor cortado sem aviso e um
    valor que o leitor acredita estar inteiro, que e o mesmo dano do `repr`.
    """
    from safe_analytics.identidade import AVISO_DE_CORTE, TETO_DE_ITENS, TETO_DE_NIVEIS, texto_do_cofre

    fundo = texto_do_cofre({"a": {"b": {"c": {"d": {"e": 1}}}}})
    assert AVISO_DE_CORTE in fundo, f"o fundo cortou e nao disse: {fundo!r}"
    assert "dicionario com 1 item(ns)" in fundo, (
        f"abaixo do teto de {TETO_DE_NIVEIS} niveis o recipiente tem de sair resumido por tipo e "
        f"tamanho, que tambem e forma nossa: {fundo!r}"
    )
    # Lista fundo: o mesmo, dito como lista.
    assert "lista com 3 item(ns)" in texto_do_cofre({"a": {"b": {"c": [1, 2, 3]}}})
    # Itens descartados por nivel, nomeando quantos sobraram.
    #
    # TETO DERIVADO, CONFERIDO: aqui o relativo esta na ENTRADA, e e a forma certa. A cena pede
    # `TETO_DE_ITENS + 4` itens, entao ela estoura o teto QUE VALER, e o excedente e sempre 4 --
    # por isso o esperado logo abaixo pode trazer o 4 literal sem acompanhar constante nenhuma.
    # Nao ha commit de ancora de onde ler, e isso foi procurado: este modulo nao le artefato
    # commitado nenhum (nem `tests/golden`, nem `tests/fixtures`, nem blob por `git show`), e os
    # campos que as cenas plantam nem existem no dossie de fixture. A cena nao reproduz o que um
    # commit gravou: ela CONSTROI o estouro.
    # MEDIDO, com o teto trocado no fonte do produto para 2, 3, 9 e 20: o caso segue VERDE nos
    # quatro, que e o que se espera de cena que acompanha o teto -- cena que morresse aqui teria
    # parado de acompanhar.
    # CONDICAO DE SAIDA: so deixa de valer se o excedente parar de ser constante -- se o esperado
    # passar a depender do teto, ou se o aviso deixar de nomear quantos sobraram.
    muitos = texto_do_cofre({"fora": {f"k{i}": i for i in range(TETO_DE_ITENS + 4)}})
    assert f"e mais 4 ({AVISO_DE_CORTE})" in muitos, f"o corte por itens no nivel de dentro nao foi dito: {muitos!r}"
    # E valor que nao e dicionario, lista nem escalar nunca sai por `str()`, que para objeto e `repr`.
    class Estranho:
        pass

    assert texto_do_cofre(Estranho()) == f"valor de tipo Estranho ({AVISO_DE_CORTE})"
    # Controle: o que cabe e plano nao recebe aviso nenhum.
    # Achado de borda da conferencia dos tetos derivados: este controle e o unico ponto do caso que
    # NAO acompanha o teto -- sao dois itens fixos --, entao ele exige `TETO_DE_ITENS >= 2`. Com o
    # teto em 1 e so ele que reprova, e reprovar esta certo: com teto de 1 item nao existe cena
    # plana de dois itens que caiba, e o controle precisa de uma que caiba.
    assert AVISO_DE_CORTE not in texto_do_cofre({"conforme": 3, "atencao": 0})


# =============================================================================================
# RODADA 5, ACHADO 3: "ausente" e "presente de outro tipo" nao sao a mesma coisa
# =============================================================================================
#
# `service._divergencia` abria com `if not isinstance(gravado, dict) or gravado == derivado`, o que
# junta num ramo so duas coisas que o comentario logo acima separa. Medido: `contagem_codigo`
# gravada como TEXTO, LISTA ou NUMERO era descartada em silencio e substituida pelo recalculado --
# campo gravado, preso pelo `sha256` a que a revisao do auditor se prende, desaparecendo sem nome. E
# a classe do achado 4 outra vez, pela porta do tipo.

# Uma forma gravada por caso, com o que se espera de cada uma e o motivo medido.
FORMAS_GRAVADAS = (
    ("texto", "numeros adulterados", True, "str"),
    ("lista", [1, 2, 3], True, "list"),
    ("numero", 7, True, "int"),
    ("booleano", True, True, "bool"),
    ("nulo", None, False, None),
    ("ausente", "<<ausente>>", False, None),
)


@pytest.mark.parametrize("forma,gravado,nomeia,tipo", FORMAS_GRAVADAS, ids=[f for f, _, _, _ in FORMAS_GRAVADAS])
def test_tipo_inesperado_em_campo_gravado_e_nomeado_e_ausencia_continua_ausencia(
        dossie_gerado, tmp_path, forma, gravado, nomeia, tipo):
    """Um caso por forma gravada: tipo inesperado e NOMEADO, com o tipo; ausencia nao inventa aviso.

    Motivo esperado, se falhar: campo gravado presente e de outro tipo voltou a ser descartado em
    silencio (a tela e o documento mostram um numero que nao esta nos bytes assinados), ou a
    ausencia de verdade passou a produzir aviso -- e aviso que aparece sempre nao avisa nada.
    """
    service, analise, _ = dossie_gerado
    original = service.vault.read_json(f"auditorias/{analise}")
    plantado = json.loads(json.dumps(original))
    if gravado == "<<ausente>>":
        plantado["reprodutibilidade"].pop("contagem_codigo", None)
    else:
        plantado["reprodutibilidade"]["contagem_codigo"] = gravado
    service.vault.write_json(f"auditorias/{analise}", plantado)
    try:
        lido = service.get_dossier(analise)
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or [])
                        if d["campo"] == "reprodutibilidade.contagem_codigo"]
        if not nomeia:
            assert not divergencias, (
                f"{forma}: a ausencia de verdade produziu divergencia ({divergencias}). Dossie de "
                "antes do passo 4 simplesmente nao tinha o campo, e derivar e o que o normalizador "
                "existe para fazer."
            )
            return
        assert len(divergencias) == 1, (
            f"{forma}: campo gravado PRESENTE e de outro tipo ({tipo}) foi descartado em silencio e "
            "substituido pelo recalculado. A revisao do auditor esta presa aos bytes gravados, e a "
            "tela e o documento passam a mostrar um numero que nao esta neles."
        )
        assert divergencias[0]["tipo_inesperado"] == tipo, (
            f"{forma}: a divergencia nao diz o tipo gravado: {divergencias[0]}"
        )
        # E a derivacao continua total: a contagem recalculada esta de pe, nao estourou.
        assert sum(lido["reprodutibilidade"]["contagem_codigo"].values()) == len(lido["reprodutibilidade"]["paineis"])

        # E o DOCUMENTO entregue nomeia o campo E o tipo.
        destino = tmp_path / f"tipo_{forma}"
        destino.mkdir()
        service.export_dossier(analise, "docx", str(destino), "dossie")
        texto = _texto_do_docx(destino / "dossie.docx")
        assert "reprodutibilidade.contagem_codigo" in texto, f"{forma}: o documento nao nomeia o campo"
        assert f"tipo inesperado: {tipo}" in texto, (
            f"{forma}: o documento nao diz que o tipo gravado e inesperado; o leitor nao distingue "
            f"'veio vazio' de 'veio errado' olhando o valor. Texto: {texto[:200]!r}"
        )
    finally:
        service.vault.write_json(f"auditorias/{analise}", original)


# =============================================================================================
# RODADA 6: o teto nao pode MENTIR sobre o corte, nem COMER o que o documento tem de afirmar
# =============================================================================================
#
# Dois defeitos nascidos da INTERACAO entre os dois consertos da rodada anterior -- o teto da frase e
# o sufixo de tipo --, os dois medidos no PDF e no DOCX entregues, nenhum coberto por testemunha
# nenhuma da bateria que entrou com eles.
#
#   1. o teto acrescentava `(texto cortado)` as DUAS metades sem perguntar, entao o documento dizia
#      que o numero RECALCULADO foi cortado com ele inteiro: 1043 de 6000 frases sorteadas. O
#      paragrafo existe para o auditor comparar gravado contra recalculado, e era sobre o recalculado
#      que ele mentia. Espelho exato da regra escrita em `identidade.py`: texto cortado em silencio e
#      um valor que o leitor acredita estar inteiro -- e aviso falso e um valor inteiro que o leitor
#      acredita estar cortado.
#   2. o corte acontecia DEPOIS de montar `(tipo inesperado: X)`, entao o sufixo era a primeira coisa
#      a cair: 926 de 3734 frases com tipo inesperado perdiam o tipo no documento. A garantia do
#      achado 3, entregue na mesma rodada, morria no artefato.
#
# As 7 cenas de `CENAS_ANINHADAS` ficavam verdes nos dois casos: elas afirmam ausencia de `repr`,
# `len(frase) <= TETO_DA_FRASE` e o campo nomeado -- nenhuma afirma que o aviso de corte seja
# VERDADEIRO, e as formas de `FORMAS_GRAVADAS` eram todas curtas, abaixo do teto. Promessa medida
# exatamente onde vale, pela porta do tamanho.

# Um lado da frase que estoura o teto, e um que nao. O curto tem a FORMA do recalculado de verdade
# (`contar_por_codigo`: quatro codigos, uns 70 caracteres) e um numero diferente, para o dossie de
# fato divergir -- gravado igual ao recalculado nao e divergencia nenhuma.
LADO_LONGO = {f"chave_longa_numero_{i}": "V" * 120 for i in range(8)}
LADO_CURTO = {"reproduzido": 99, "divergente": 1, "fonte_alterada": 0, "com_erro": 0}

# As quatro combinacoes: so o gravado cortado, so o recalculado cortado, os dois, nenhum.
COMBINACOES_DE_CORTE = (
    ("so o gravado cortado", LADO_LONGO, LADO_CURTO, True, False),
    ("so o recalculado cortado", LADO_CURTO, LADO_LONGO, False, True),
    ("os dois cortados", LADO_LONGO, LADO_LONGO, True, True),
    ("nenhum cortado", LADO_CURTO, LADO_CURTO, False, False),
)


def _lados_da_frase(frase: str) -> tuple[str, str]:
    """O trecho do gravado e o do recalculado, separados como o leitor os le."""
    depois = frase.split("Gravado: ", 1)[1]
    gravado, resto = depois.split(". Recalculado: ", 1)
    return gravado, resto.split(". A revisão", 1)[0]


@pytest.mark.parametrize("cena,gravado,derivado,corta_g,corta_d", COMBINACOES_DE_CORTE,
                         ids=[c for c, _, _, _, _ in COMBINACOES_DE_CORTE])
def test_a_marca_de_corte_aparece_so_no_lado_que_foi_cortado(cena, gravado, derivado, corta_g, corta_d):
    """Uma combinacao por caso: o aviso de corte tem de ser VERDADEIRO, lado por lado.

    Motivo esperado, se falhar: a frase afirma um corte que nao houve (ou cala um que houve) numa das
    duas metades. O auditor compara gravado contra recalculado nesse paragrafo; aviso falso no
    recalculado diz a ele que o NOSSO proprio numero esta incompleto.

    As quatro combinacoes exatamente porque o defeito era assimetrico: a versao anterior marcava as
    duas metades sempre, e so a do gravado costuma de fato ser cortada -- entao tres das quatro
    combinacoes ficavam erradas e a bateria antiga nao tinha nenhuma delas.
    """
    from safe_analytics.identidade import AVISO_DE_CORTE, texto_do_cofre

    frase = frase_de_divergencia({"campo": "reprodutibilidade.contagem_codigo",
                                  "gravado": gravado, "derivado": derivado})
    lado_gravado, lado_derivado = _lados_da_frase(frase)
    for nome, lado, bruto, deveria in (("gravado", lado_gravado, texto_do_cofre(gravado), corta_g),
                                       ("recalculado", lado_derivado, texto_do_cofre(derivado), corta_d)):
        if deveria:
            assert lado.endswith(f"({AVISO_DE_CORTE})"), (
                f"{cena}: o lado {nome} foi cortado e a frase nao diz. Texto cortado em silencio e um "
                f"valor que o leitor acredita estar inteiro.\n  lado: {lado[-90:]!r}"
            )
        else:
            assert lado == bruto, (
                f"{cena}: o lado {nome} NAO foi cortado e a frase o alterou. O documento afirma um "
                f"corte que nao houve.\n  texto_do_cofre: {bruto[-90:]!r}\n  na frase:       {lado[-90:]!r}"
            )
    # Controle da propria cena: a combinacao tem de de fato acontecer, senao o caso mede vazio.
    assert (AVISO_DE_CORTE in frase) == (corta_g or corta_d), (
        f"{cena}: a cena nao produziu o corte que declara; ela mediria vazio"
    )


def test_o_documento_entregue_nao_afirma_corte_no_numero_recalculado(dossie_gerado, tmp_path):
    """O caminho do produto: o recalculado que NOS escrevemos nunca sai marcado como cortado.

    Motivo esperado, se falhar: o PDF e o DOCX entregues dizem que o numero recalculado foi cortado
    com ele inteiro -- os quatro codigos estao no documento e a soma fecha. Era o caso em 1043 de
    6000 frases sorteadas, e e sobre o nosso proprio numero que o documento mentia.
    """
    from safe_analytics.identidade import AVISO_DE_CORTE

    service, analise, _ = dossie_gerado
    original = service.vault.read_json(f"auditorias/{analise}")
    plantado = json.loads(json.dumps(original))
    plantado["reprodutibilidade"]["contagem_codigo"] = LADO_LONGO
    service.vault.write_json(f"auditorias/{analise}", plantado)
    try:
        lido = service.get_dossier(analise)
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or [])
                        if d["campo"] == "reprodutibilidade.contagem_codigo"]
        assert len(divergencias) == 1, "a divergencia nao foi nomeada; o caso mediria vazio"
        frase = frase_de_divergencia(divergencias[0])
        assert AVISO_DE_CORTE in frase, "a cena nao estourou o teto da frase; ela mediria vazio"
        _, lado_derivado = _lados_da_frase(frase)
        assert AVISO_DE_CORTE not in lado_derivado, f"aviso falso no recalculado: {lado_derivado!r}"

        destino = tmp_path / "corte"
        destino.mkdir()
        service.export_dossier(analise, "pdf", str(destino), "dossie")
        service.export_dossier(analise, "docx", str(destino), "dossie")
        for formato, texto in (("pdf", _texto_do_pdf(destino / "dossie.pdf")),
                               ("docx", _texto_do_docx(destino / "dossie.docx"))):
            comprimido = _sem_espaco(texto)
            assert _sem_espaco("reprodutibilidade.contagem_codigo") in comprimido, (
                f"o {formato} nao nomeia a divergencia; a leitura do documento pode estar cega"
            )
            assert _sem_espaco(f"com_erro: 0 ({AVISO_DE_CORTE})") not in comprimido, (
                f"o {formato} ENTREGUE diz que o numero recalculado foi cortado, e ele esta inteiro"
            )
            # E a sentinela ao contrario: o lado que FOI cortado continua dizendo que foi.
            assert _sem_espaco(AVISO_DE_CORTE) in comprimido, (
                f"o {formato} perdeu o aviso de corte do lado gravado, que de fato foi cortado"
            )
    finally:
        service.vault.write_json(f"auditorias/{analise}", original)


def test_o_orcamento_do_teto_conta_o_sufixo_de_tipo():
    """O sufixo entra no orcamento como parte FIXA, senao a frase estoura o teto por causa dele.

    Motivo esperado, se falhar: `(tipo inesperado: X)` saiu do orcamento e a frase passa do teto em
    exatamente o tamanho do sufixo. Com o sufixo montado depois do corte -- que e o conserto do item
    2 -- ele deixa de ser cortado, e por isso TEM de ser descontado antes de dividir o que sobra.

    ALCANCE, dito: este caso e no nivel da funcao, e nao pelo caminho do produto, porque o estado
    que satura o orcamento e INALCANCAVEL pelo cofre. O `derivado` e sempre o que NOS recalculamos
    (`contar_por_codigo`, uns 70 caracteres), e `tipo_inesperado` so existe quando o gravado NAO e
    dicionario -- entao "os dois lados longos" com sufixo nao sai de `_normalizar_dossie`. A
    aritmetica do orcamento fica medida aqui em vez de ficar sem testemunha nenhuma.
    """
    from safe_analytics.identidade import TETO_DA_FRASE

    longo = {f"chave_longa_numero_{i}": "V" * 120 for i in range(8)}
    frase = frase_de_divergencia({"campo": "reprodutibilidade.contagem_codigo",
                                  "gravado": longo, "derivado": longo, "tipo_inesperado": "list"})
    assert len(frase) <= TETO_DA_FRASE, (
        f"a frase tem {len(frase)} caracteres e o teto e {TETO_DA_FRASE}: o sufixo de tipo nao esta "
        f"no orcamento do corte, e a frase estoura em {len(frase) - TETO_DA_FRASE} caracteres -- o "
        "tamanho do sufixo. Quem cede e o conteudo do cofre, nunca a afirmacao sobre ele."
    )
    assert "(tipo inesperado: list)" in frase, "o sufixo caiu junto com o conteudo"
    # E a cena de fato satura: sem saturar, ela mediria folga e nao o orcamento.
    #
    # TETO DERIVADO, CONFERIDO: relativo e a forma certa aqui, mas pelo motivo que a medida achou,
    # e nao pelo que se supunha. O que e relativo e o LIMIAR; a cena acima e FIXA (oito chaves de
    # cento e poucos caracteres), entao ela nao acompanha o teto -- quem acompanha e este piso. O
    # caso e um canario de saturacao: ele reprova quando a cena deixa de saturar o orcamento, em
    # vez de deixar a cena medir folga em silencio.
    # Nao ha commit de ancora, e isso foi procurado (ver o sitio do corte por itens, acima): este
    # modulo nao le artefato commitado nenhum, entao a cena nao reproduz o que um commit gravou.
    # MEDIDO, com `TETO_DA_FRASE` trocado no fonte do produto: o caso MORRE a partir de 1578,
    # porque a frase bruta tem 1538 caracteres, cabe inteira e para de saturar -- e morrer ali e o
    # CERTO: e exatamente a cena ter deixado de medir o orcamento. Verde em 800 e em 1400 (a frase
    # sai no teto, cravada). Abaixo de 442 quem reprova e o OUTRO lado do caso, a garantia
    # `len(frase) <= TETO_DA_FRASE`, porque `corte` tem piso em `TETO_DO_VALOR` e a frase nao desce
    # mais do que isso -- defeito do mecanismo so se algum dia o teto da frase for apertado ate la.
    # CONDICAO DE SAIDA: a cena vale na janela `442 <= TETO_DA_FRASE <= 1577`. Fora dela, aumente a
    # entrada acima ate a frase bruta voltar a passar do teto; nao mexa neste piso de 40.
    assert len(frase) > TETO_DA_FRASE - 40, (
        f"a cena nao satura o orcamento ({len(frase)} de {TETO_DA_FRASE}); ela mediria folga"
    )


# Uma forma gravada por caso, com conteudo longo, e `estoura` dizendo se aquela forma CONSEGUE
# estourar o teto da frase. Medido, nao suposto: `texto_do_cofre` prende escalar em `TETO_DO_VALOR`
# (60), entao `str`, `int`, `float` e `bool` chegam a frase com ~76 caracteres e o teto nunca dispara
# por causa deles -- um texto de 900 caracteres sai com 76. `float` nem cresce: `9`*300 vira `1e+300`.
#
# `list` e o UNICO tipo inesperado que cresce, e e por isso que era o unico que perdia o aviso de
# tipo. `dict` e o tipo ESPERADO do campo e nao gera sufixo nenhum: cai no ramo da comparacao.
#
# A tabela diz isso em vez de fingir que toda forma chega ao teto, porque e a medida que explica POR
# QUE o defeito aparecia so em lista -- e porque forma que mudasse de lado aqui reprova.
FORMAS_GRAVADAS_LONGAS = (
    ("texto", "V" * 900, "str", False),
    ("numero", int("9" * 400), "int", False),
    ("booleano", True, "bool", False),
    ("lista", ["ACHADO AUTORAL DO ANALISTA " + "X" * 90 for _ in range(8)], "list", True),
    ("lista de dicionarios", [{"chave": "W" * 100, "n": i} for i in range(8)], "list", True),
)


@pytest.mark.parametrize("forma,gravado,tipo,estoura", FORMAS_GRAVADAS_LONGAS,
                         ids=[f for f, _, _, _ in FORMAS_GRAVADAS_LONGAS])
def test_o_teto_nao_come_o_aviso_de_tipo(dossie_gerado, tmp_path, forma, gravado, tipo, estoura):
    """Uma forma por caso: o sufixo de tipo sobrevive ao corte, no texto renderizado.

    Motivo esperado, se falhar: o teto da frase voltou a comer `(tipo inesperado: X)`, e a garantia
    do achado 3 -- campo gravado presente e de outro tipo e NOMEADO com o tipo -- morre no artefato
    entregue justamente nos casos grandes, que sao os que mais pedem explicacao. O que o documento
    precisa AFIRMAR nunca e cortado por caber: corta-se o conteudo do cofre, nunca a afirmacao.

    `estoura` tambem reprova nos dois sentidos: forma declarada como capaz de estourar o teto que
    deixe de estourar passaria a medir o caso curto, que e onde a promessa antiga ja valia.
    """
    from safe_analytics.identidade import AVISO_DE_CORTE, TETO_DA_FRASE, _frase_montada, _escalar, texto_do_cofre

    service, analise, _ = dossie_gerado
    original = service.vault.read_json(f"auditorias/{analise}")
    plantado = json.loads(json.dumps(original))
    plantado["reprodutibilidade"]["contagem_codigo"] = gravado
    service.vault.write_json(f"auditorias/{analise}", plantado)
    try:
        lido = service.get_dossier(analise)
        divergencias = [d for d in (lido.get(CAMPO_DE_DIVERGENCIA) or [])
                        if d["campo"] == "reprodutibilidade.contagem_codigo"]
        assert len(divergencias) == 1 and divergencias[0]["tipo_inesperado"] == tipo, (
            f"{forma}: a divergencia de tipo inesperado nao foi nomeada: {divergencias}"
        )
        divergencia = divergencias[0]
        frase = frase_de_divergencia(divergencia)

        # A medida que a tabela declara: esta forma estoura o teto da frase, ou nao?
        sufixo = f" (tipo inesperado: {_escalar(tipo)})"
        sem_teto = _frase_montada(_escalar(divergencia["campo"]),
                                  texto_do_cofre(divergencia["gravado"]) + sufixo,
                                  texto_do_cofre(divergencia["derivado"]))
        assert (len(sem_teto) > TETO_DA_FRASE) == estoura, (
            f"{forma}: a tabela declara estoura={estoura} e a frase sem teto tem {len(sem_teto)} "
            f"caracteres contra o teto de {TETO_DA_FRASE}. Forma que mudou de lado deixa o caso "
            "medindo outra coisa: escalar e preso em TETO_DO_VALOR antes de chegar aqui."
        )
        if estoura:
            assert AVISO_DE_CORTE in frase, f"{forma}: estourou o teto e nao disse"

        # E a afirmacao sobrevive: no dicionario e NO DOCUMENTO entregue, nos dois formatos.
        assert f"(tipo inesperado: {tipo})" in frase, (
            f"{forma}: o teto comeu o aviso de tipo. Frase: {frase[-160:]!r}"
        )
        destino = tmp_path / f"tipo_{forma.replace(' ', '_')}"
        destino.mkdir()
        service.export_dossier(analise, "pdf", str(destino), "dossie")
        service.export_dossier(analise, "docx", str(destino), "dossie")
        for formato, texto in (("pdf", _texto_do_pdf(destino / "dossie.pdf")),
                               ("docx", _texto_do_docx(destino / "dossie.docx"))):
            comprimido = _sem_espaco(texto)
            assert _sem_espaco("reprodutibilidade.contagem_codigo") in comprimido, (
                f"{forma}: o {formato} nao nomeia a divergencia; a leitura pode estar cega"
            )
            assert _sem_espaco(f"(tipo inesperado: {tipo})") in comprimido, (
                f"{forma}: o {formato} ENTREGUE perdeu o aviso de tipo por causa do teto. O leitor "
                "deixa de saber que o campo veio presente e errado, em vez de so diferente."
            )
    finally:
        service.vault.write_json(f"auditorias/{analise}", original)
