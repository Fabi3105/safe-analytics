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
)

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


def _dossie_de_cliente_antigo(dossie: dict, enum: str, campo: str, valor: str) -> dict:
    """O dossie como um cliente antigo o tem: sem campo derivado nenhum, e com um valor estranho."""
    bruto = json.loads(json.dumps(dossie))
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
    assert len(LEITORES) >= 10, f"o inventario encolheu para {len(LEITORES)} leitores"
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
