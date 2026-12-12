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
    CODIGO_NAO_RECONHECIDO,
    PIOR_CASO,
    codigo_de,
    conta_como,
    contar_por_codigo,
    nao_reconhecido,
)
from safe_analytics.rotulos_auditoria import ENUMS
from safe_analytics.service import _normalizar_dossie
from test_cofre_dossie import congelado
from test_dossie import criar, servico  # noqa: F401  (fixture)

RAIZ = Path(__file__).resolve().parents[1]

# Os campos de identidade que o passo 4 acrescentou ao dossie.
CAMPOS_DE_IDENTIDADE = ("codigo", "decisao_codigo")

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
