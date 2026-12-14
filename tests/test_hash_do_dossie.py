"""O selo do dossie reproduz: o `sha256` nao muda com ruido de ponto flutuante de soma paralela.

POR QUE ESTE ARQUIVO EXISTE. O hash do dossie e IMPRESSO no documento entregue ao cliente
(`audit_report.blocks`, "Hash deste dossie:") e a revisao do auditor se PRENDE a ele
(`service.save_review`, campo `dossie_sha256`). Num produto de auditoria esse selo e a afirmacao mais
carregada que o programa faz, e selo que nao se reproduz nao e selo. Ate `8a9a209` o hash cobria
`integridade.vazios[].qui2` em precisao total, que vem de soma paralela e nao da o mesmo bit toda
vez -- MEDIDO em `8a9a209`: 40 geracoes identicas da base `qualidade` do golden, 39 comparacoes, 3
divergencias de hash, com dois valores distintos (a instabilidade e binaria).

O QUE PRENDE A REPRODUTIBILIDADE, em duas camadas, de proposito:

  1. ESTE ARQUIVO afirma o MECANISMO, de forma DETERMINISTICA: um float do dossie perturbado em UM
     ULP -- que e exatamente a forma do ruido medido (`0.2914507772020726` contra
     `0.29145077720207263`, um ULP de distancia) -- nao muda o hash. Deterministico porque a
     divergencia real aparece em 3 de 39 geracoes: um caso que gerasse dois dossies e comparasse os
     hashes ficaria vermelho uma vez a cada treze execucoes e verde nas outras doze. Teste que pega
     a regressao por sorte e teste que, no dia da regressao, provavelmente passa.
  2. O GOLDEN (`tests/test_golden_documentos.py`) compara o hash IMPRESSO nos seis entregaveis de
     dossie, item por item, junto com o resto do texto. Ele e quem pega a regressao de ponta a
     ponta; este arquivo e quem diz por que, e quem fica vermelho com o nome do campo.

A AMOSTRA E FIXA E AFIRMA A PROPRIA PREMISSA. Nada aqui sorteia entrada, e a varredura dos floats e
RECURSIVA sobre a estrutura inteira, nao uma olhada no campo suspeito. Cada premissa de que o caso
depende -- que a base ainda produz `qui2`, que o dossie ainda tem floats em quantidade, que a regra
ainda MUDA algum float deste dossie, que um ULP ainda cabe dentro da mesma celula de arredondamento
-- e afirmada com mensagem propria, no estilo "a amostra fixa envelheceu". Sem isso, o dia em que a
base ou a biblioteca mudar este arquivo fica verde sem medir nada, que e a forma de cegueira que
esta serie ja pagou mais de uma vez.
"""

from __future__ import annotations

import ast
import copy
import json
import math
import random
import re
from datetime import date
from pathlib import Path

import pytest

from safe_analytics.evidence import (DIGITOS_SIGNIFICATIVOS, FORA_DO_HASH, REGRA_DO_HASH, canonico,
                                     hash_do_dossie, valor_canonico)
from safe_analytics.service import Service
from safe_analytics.vault import Vault

RAIZ = Path(__file__).resolve().parents[1]
FONTE = RAIZ / "src" / "safe_analytics"
FRASE = "frase-de-teste-123"

# PISO DE CEGUEIRA da amostra: quantos floats do dossie desta base tem de poder carregar ruido de
# soma paralela, no minimo. MEDIDO nesta base: 103 floats, dos quais 96 carregam ruido e 7 nao --
# os 7 valem exatamente 0.0 (`conciliacao.colunas[].diferenca`,
# `integridade.duplicadas_negocio.taxa`, `sensibilidade[].variacao`, todos zerados quando nada
# diverge), e zero exato nao tem ultimo bit para a soma paralela mexer.
#
# O piso e folgado de proposito (96 medidos contra 40 exigidos): ele mede COLAPSO -- dossie que
# parasse de trazer numero --, e nao variacao. Sem ele, um dossie vazio de numeros passaria por
# "nenhum float quebrou o hash", e concordancia sobre estrutura vazia concorda com tudo.
PISO_DE_FLOATS = 40

# O endereco em que a divergencia foi MEDIDA em `8a9a209`. Exigido por nome porque e ele que liga
# este caso ao defeito de verdade: base que deixasse de produzi-lo tornaria o arquivo inteiro cego.
CAMPO_MEDIDO = "qui2"

# A forma com que a regra de arredondamento se escreve em Python: `:.9g` num f-string, `:.{CONST}g`
# com a constante, ou `%.9g` num formato antigo. Procurada por PADRAO, e nao pelo texto exato, porque
# uma copia da regra quase nunca e copiada letra por letra -- e e justamente a copia com outra
# aparencia que escapa de busca por texto.
FORMATO_DE_DIGITOS = re.compile(r"[:%]\.\{?(?:\d+|DIGITOS_SIGNIFICATIVOS)\}?g")


def _base_com_vazios(caminho: Path, linhas: int = 420) -> Path:
    """Base sintetica FIXA, por semente: data, metrica e uma coluna com ~14% de celulas vazias.

    A coluna vazia e o que faz `audit_checks._missing_pattern` ser aplicavel e produzir
    `integridade.vazios[].qui2` -- o campo em que a divergencia foi medida, calculado por
    `scipy.stats.chi2_contingency` sobre uma tabela montada por agregacao do DuckDB. Sem ela, este
    arquivo ficaria verde sem tocar o caminho que diverge.

    A forma da base e a mesma de `golden_documentos.base_qualidade`, com menos linhas: e dela que a
    medicao de `8a9a209` saiu, entao copiar a forma e o que faz o insumo daqui ser o mesmo insumo
    que divergia la. Dados sinteticos, escritos em pasta temporaria pelo proprio teste.
    """
    rng = random.Random(23)
    saida = ["id;regiao;receita;desconto;entrega;dia"]
    for i in range(1, linhas + 1):
        receita = rng.gauss(500, 80)
        desconto = "" if i % 7 == 0 else f"{receita * 0.08 + rng.gauss(0, 2):.2f}"
        mes = i % 18
        saida.append(f"{i};{('Norte', 'Sul', 'Leste')[i % 3]};{receita:.2f};{desconto};"
                     f"{rng.randint(1, 40)};{date(2024 + mes // 12, mes % 12 + 1, rng.randint(1, 28))}")
    caminho.write_text("\n".join(saida), encoding="utf-8")
    return caminho


@pytest.fixture(scope="module")
def gravado(tmp_path_factory) -> dict:
    """O dossie COMO FOI GRAVADO no cofre, gerado uma vez. Caro: analise completa com estatistica.

    Lido de volta do cofre de proposito, e nao usado o que `generate_dossier` devolve:
    `_normalizar_dossie` acrescenta campos EM MEMORIA (`revisao`, `divergencias_do_cofre`), e o hash
    e sobre os bytes gravados. Medir o objeto normalizado mediria outra coisa.
    """
    pasta = tmp_path_factory.mktemp("hash-do-dossie")
    service = Service(pasta / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    fonte = _base_com_vazios(pasta / "base.csv")
    doc = service.create("Reproducao", {"tipo": "arquivo", "caminho": str(fonte)}, {})
    if doc.get("focos"):
        service.choose_focus(doc["id"], [doc["focos"][0]["id"]])
    service.generate_dossier(doc["id"])
    return service.vault.read_json(f"auditorias/{doc['id']}")


def floats_por_endereco(valor, prefixo: str = "") -> dict[str, float]:
    """Todo float da estrutura, por endereco (`integridade.vazios[0].qui2`).

    RECURSIVA sobre o dossie inteiro: um float em qualquer profundidade entra no hash, entao uma
    varredura que olhasse so o campo suspeito nao teria denominador para dizer "nada alem dele".
    """
    saida: dict[str, float] = {}
    if isinstance(valor, dict):
        for chave, item in valor.items():
            saida.update(floats_por_endereco(item, f"{prefixo}.{chave}" if prefixo else str(chave)))
    elif isinstance(valor, (list, tuple)):
        for i, item in enumerate(valor):
            saida.update(floats_por_endereco(item, f"{prefixo}[{i}]"))
    elif isinstance(valor, float) and not isinstance(valor, bool):
        saida[prefixo] = valor
    return saida


def _trocar(estrutura: dict, endereco: str, novo: float) -> dict:
    """Uma copia da estrutura com UM endereco trocado. O endereco vem de `floats_por_endereco`."""
    partes: list = []
    for pedaco in endereco.replace("[", ".[").split("."):
        partes.append(int(pedaco[1:-1]) if pedaco.startswith("[") else pedaco)
    copia = copy.deepcopy(estrutura)
    alvo = copia
    for parte in partes[:-1]:
        alvo = alvo[parte]
    alvo[partes[-1]] = novo
    return copia


# ------------------------------------------------------------------------------------------------
# AS PREMISSAS DA AMOSTRA. Elas vem primeiro porque um caso verde com premissa morta nao e rede.
# ------------------------------------------------------------------------------------------------

def test_a_amostra_fixa_ainda_toca_o_caminho_que_divergia(gravado):
    """O insumo deste arquivo e o mesmo que divergia em `8a9a209`, e ele continua la.

    Motivo esperado, se falhar: a base sintetica deixou de produzir o campo de qui-quadrado (porque
    a regra de aplicabilidade de `_missing_pattern` mudou, ou porque a coluna com vazios deixou de
    ser candidata), e ai todo caso abaixo passaria sem tocar o caminho que o defeito usava.
    """
    floats = floats_por_endereco(gravado)
    assert len(floats) >= PISO_DE_FLOATS, (
        f"a amostra fixa envelheceu: o dossie tem {len(floats)} float(s) e o piso e "
        f"{PISO_DE_FLOATS}. Dossie sem numero concorda com tudo, e a varredura abaixo mediria vazio."
    )
    # E a razao de cada campo EXCLUIDO continua sendo "zero exato". Campo excluido por cair na BORDA
    # da celula de nove digitos seria noticia: nao e defeito, mas quer dizer que a amostra fixa
    # andou, e quem olhar depois precisa saber disso em vez de descobrir sozinho.
    _com_ruido, sem_ruido = _ruido_de_soma_paralela(floats)
    na_borda = [item for item in sem_ruido if "borda" in item]
    assert not na_borda, (
        f"a amostra fixa envelheceu: {len(na_borda)} campo(s) caiu(ram) na borda da celula de nove "
        f"digitos: {na_borda[:5]}. Isto NAO e defeito do produto -- e um valor desta base sintetica "
        "que passou a ficar a menos de um ULP da borda do arredondamento. Confira e atualize a nota "
        "do piso, que ate aqui media 103 floats, 96 com ruido e 7 zerados."
    )
    medidos = [endereco for endereco in floats if endereco.endswith(CAMPO_MEDIDO)]
    assert medidos, (
        f"a amostra fixa envelheceu: nenhum campo {CAMPO_MEDIDO!r} no dossie. Era nele que a "
        "divergencia foi medida em 8a9a209 (`integridade.vazios[].qui2`, de soma paralela). Sem "
        "ele, este arquivo fica verde sem exercitar o caminho que o defeito usava -- e verde sem o "
        "caminho exercitado nao e rede. Ajuste `_base_com_vazios` para voltar a produzi-lo."
    )


def test_a_regra_de_canonicalizacao_mexe_mesmo_nesta_amostra(gravado):
    """Se a regra nao mudasse nenhum float deste dossie, a invariancia abaixo seria trivial.

    E a premissa que separa "o hash e invariante porque a canonicalizacao funciona" de "o hash e
    invariante porque nao havia nada para canonicalizar". A segunda passaria verde com a correcao
    inteira revertida.
    """
    floats = floats_por_endereco(gravado)
    afetados = {endereco: valor for endereco, valor in floats.items() if valor_canonico(valor) != valor}
    assert afetados, (
        "a amostra fixa envelheceu: a regra de canonicalizacao nao muda NENHUM float deste dossie, "
        f"entao a invariancia do hash nao prova nada. Floats varridos: {len(floats)}."
    )
    # E o dossie GRAVADO continua em precisao total: a canonicalizacao e so do que entra no hash.
    assert any(len(repr(valor).lstrip("-0.").replace(".", "")) > DIGITOS_SIGNIFICATIVOS
               for valor in afetados.values()), (
        "o dossie gravado deixou de guardar numero em precisao total. A regra tem de valer so para o "
        "hash: quem recalcula fora do programa confere o valor cheio."
    )


# ------------------------------------------------------------------------------------------------
# O CASO PRINCIPAL: ruido de um ULP nao muda o selo.
# ------------------------------------------------------------------------------------------------

def _um_ulp_adiante(valor: float) -> float:
    return math.nextafter(valor, math.inf)


def _mesma_celula(a: float, b: float) -> bool:
    """Dois floats caem na MESMA celula de nove digitos significativos?

    ORACULO INDEPENDENTE, de proposito: a conta esta escrita aqui, no teste, e nao vem de
    `evidence.valor_canonico`. Guarda que pergunta ao proprio codigo sob teste qual deveria ser a
    resposta concorda com ele ate quando ele esta errado -- foi medido: com a regra do produto
    ANULADA por mutacao, um oraculo tirado dela classificava TODO campo como "fora da celula", a
    varredura pulava todos, e o caso reprovava pelo piso de cegueira em vez de pela asercao do hash.
    Vermelho certo pelo motivo errado. Com a conta escrita aqui, a mutacao cai onde deve.

    Isto nao e a segunda regra de canonicalizacao que o produto nao pode ter: o produto continua com
    uma so (`tests/test_hash_do_dossie.py::test_a_regra_de_canonicalizacao_nao_tem_copia_no_fonte`
    varre `src/` e cobra isso). Esta aqui e a REFERENCIA contra a qual a do produto e medida.
    """
    return f"{a:.{DIGITOS_SIGNIFICATIVOS}g}" == f"{b:.{DIGITOS_SIGNIFICATIVOS}g}"


def _ruido_de_soma_paralela(floats: dict[str, float]) -> tuple[dict[str, float], list[str]]:
    """Os campos que PODEM carregar ruido de soma paralela, e os que nao podem, com o motivo.

    Soma paralela mexe nos ultimos bits de uma magnitude; ela nao transforma zero exato em outra
    coisa. Entao campo que vale 0.0 nao tem ruido para modelar -- `math.nextafter(0.0, inf)` e
    5e-324, que nao e "o mesmo numero com outro ultimo bit", e sim outro numero. MEDIDO nesta
    amostra: 7 de 103 campos sao desse tipo (`conciliacao.colunas[].diferenca`,
    `integridade.duplicadas_negocio.taxa`, `sensibilidade[].variacao` -- todos zerados quando nada
    diverge). Perturba-los mediria uma coisa que o produto nunca produz.
    """
    com_ruido, sem_ruido = {}, []
    for endereco, valor in sorted(floats.items()):
        vizinho = _um_ulp_adiante(valor)
        if valor == 0.0 or not math.isfinite(vizinho) or vizinho == valor:
            sem_ruido.append(f"{endereco}={valor!r} (sem ultimo bit para mexer)")
        elif not _mesma_celula(valor, vizinho):
            sem_ruido.append(f"{endereco}={valor!r} (na borda da celula de nove digitos)")
        else:
            com_ruido[endereco] = vizinho
    return com_ruido, sem_ruido


def test_ruido_de_soma_paralela_em_qualquer_float_nao_muda_o_hash_do_dossie(gravado):
    """O hash do dossie e invariante ao ruido de soma paralela, no dossie INTEIRO e campo a campo.

    Varre TODOS os floats, e nao so o `qui2`: a causa medida foi uma soma paralela, e o produto soma
    em paralelo em mais de um lugar (media, desvio, quantil, qui-quadrado). Guarda que cobrisse so o
    campo conhecido deixaria o proximo campo instavel passar.

    A ASERCAO PRINCIPAL VEM PRIMEIRO, e sobre o dossie inteiro de uma vez; a varredura por campo vem
    depois, so para NOMEAR o culpado. A ordem foi medida por mutacao: com a varredura por campo na
    frente, a regra quebrada fazia todo campo cair no ramo "fora da celula" e o caso reprovava pelo
    piso de cegueira, mandando quem lesse olhar a base sintetica em vez da regra.

    Motivo esperado, se falhar: a canonicalizacao do hash (`evidence.hash_do_dossie`) parou de ser
    aplicada, ou passou a ser aplicada so a uma parte da estrutura.
    """
    esperado = hash_do_dossie(gravado)
    floats = floats_por_endereco(gravado)
    com_ruido, sem_ruido = _ruido_de_soma_paralela(floats)

    assert len(com_ruido) >= PISO_DE_FLOATS, (
        f"a amostra fixa envelheceu: so {len(com_ruido)} de {len(floats)} float(s) podem carregar "
        f"ruido de soma paralela (piso {PISO_DE_FLOATS}). Fora: {sem_ruido[:6]}. Com poucos campos, "
        "este caso deixou de ser varredura."
    )

    # 1. O dossie INTEIRO, com ruido em cada campo que pode carrega-lo. Nenhum ramo, nenhum pulo.
    tudo = copy.deepcopy(gravado)
    for endereco, vizinho in com_ruido.items():
        tudo = _trocar(tudo, endereco, vizinho)
    assert hash_do_dossie(tudo) == esperado, (
        f"ruido de um ULP em {len(com_ruido)} float(s) do dossie mudou o hash. O selo voltou a "
        "depender do ultimo bit de float de soma paralela: o mesmo dossie, calculado de novo, da "
        "hash diferente, e a revisao do auditor presa ao hash antigo e desligada."
    )

    # 2. Campo a campo, para a mensagem nomear QUAL campo quebrou no dia em que algum quebrar.
    for endereco, vizinho in com_ruido.items():
        assert hash_do_dossie(_trocar(gravado, endereco, vizinho)) == esperado, (
            f"ruido de um ULP em {endereco} mudou o hash do dossie "
            f"({floats[endereco]!r} -> {vizinho!r})."
        )


def test_a_perturbacao_de_um_ulp_muda_mesmo_os_bytes_do_dossie(gravado):
    """CONTROLE POSITIVO do caso acima: a perturbacao tem de ser real, e nao um nao-evento.

    Se um ULP nao mudasse nada no dossie, a invariancia do hash seria tautologia -- o caso ficaria
    verde com a canonicalizacao arrancada. Aqui se afirma que o JSON em precisao total MUDA, e que
    so o passo canonico e que o faz voltar a ser igual.
    """
    floats = floats_por_endereco(gravado)
    com_ruido, _sem = _ruido_de_soma_paralela(floats)
    endereco = next(e for e in sorted(com_ruido) if e.endswith(CAMPO_MEDIDO))
    vizinho = com_ruido[endereco]
    perturbado = _trocar(gravado, endereco, vizinho)
    cru = lambda d: json.dumps(d, ensure_ascii=False, sort_keys=True, default=str)  # noqa: E731
    assert cru(perturbado) != cru(gravado), (
        f"a amostra fixa envelheceu: um ULP em {endereco} nao mudou o JSON do dossie, entao a "
        "invariancia do hash nao esta provando nada."
    )
    assert cru(canonico(perturbado)) == cru(canonico(gravado)), (
        "a forma canonica nao absorveu o ULP; a regra deixou de alcancar este campo."
    )


# ------------------------------------------------------------------------------------------------
# A REGRA E UMA SO, e nenhum caminho de codigo recomputa hash guardado.
# ------------------------------------------------------------------------------------------------

def _modulos_do_produto() -> list[Path]:
    return sorted(FONTE.glob("*.py"))


def test_a_regra_de_canonicalizacao_nao_tem_copia_no_fonte():
    """Uma regra, nao duas. Derivado do fonte por varredura, e nao prometido em comentario.

    Duas regras de canonicalizacao -- ainda que iguais no dia em que sao escritas -- e como o
    produto volta a divergir daqui a tres meses: uma e corrigida, a outra nao, e os dois lugares que
    deviam concordar passam a discordar em silencio. Foi assim que `_canonical` e `_rows_changed`
    carregaram a mesma expressao escrita duas vezes ate esta PR.
    """
    ocorrencias = [(caminho.name, achado.group(0))
                   for caminho in _modulos_do_produto()
                   for achado in FORMATO_DE_DIGITOS.finditer(caminho.read_text(encoding="utf-8"))]
    assert len(ocorrencias) == 1 and ocorrencias[0][0] == "evidence.py", (
        f"a regra de arredondamento aparece em {ocorrencias}. Ela tem de existir uma vez so, em "
        "`evidence.valor_canonico`; quem precisar dela importa a funcao."
    )
    # E a unica ocorrencia e a PARAMETRIZADA pela constante, nao um numero solto: numero solto num
    # segundo lugar continuaria concordando com este no dia em que foi escrito e divergindo depois.
    assert ocorrencias[0][1] == ":.{DIGITOS_SIGNIFICATIVOS}g", ocorrencias


def _chamadas_por_funcao(caminho: Path, nome: str) -> list[str]:
    """As funcoes de um modulo que chamam `nome`, derivado por `ast` e nao por busca de texto."""
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    achados = []
    for no in ast.walk(arvore):
        if not isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for dentro in ast.walk(no):
            if isinstance(dentro, ast.Call):
                alvo = dentro.func
                if (isinstance(alvo, ast.Name) and alvo.id == nome) or (isinstance(alvo, ast.Attribute) and alvo.attr == nome):
                    achados.append(no.name)
                    break
    return sorted(set(achados))


def test_so_a_geracao_do_dossie_calcula_o_selo():
    """Quem calcula o hash do dossie e derivado do fonte por `ast`, e pinado por igualdade.

    Importa porque o hash so e reproduzivel se tiver UM produtor: um segundo lugar que recalculasse
    o selo (na leitura, na exportacao, na tela) voltaria a abrir a porta para dois valores para o
    mesmo dossie. Chamador novo muda esta linha de proposito, e ai quem mexeu diz por que.
    """
    chamadores = {caminho.name: _chamadas_por_funcao(caminho, "hash_do_dossie")
                  for caminho in _modulos_do_produto()}
    assert {nome: fs for nome, fs in chamadores.items() if fs} == {"service.py": ["generate_dossier"]}, (
        f"os chamadores do selo mudaram: {({nome: fs for nome, fs in chamadores.items() if fs})}. "
        "O selo tem um produtor so, `service.generate_dossier`, que o calcula sobre o dossie recem "
        "construido -- nunca sobre conteudo guardado."
    )


def test_nenhum_caminho_de_codigo_recomputa_e_compara_um_hash_guardado():
    """O FURO DECLARADO, prendido: `get_dossier` NAO confere o conteudo guardado contra o `sha256`.

    Isto nao e descuido desta PR -- esta na lista de furos conhecidos e nao se fecha aqui. O que
    este caso faz e garantir que ela nao PIORE: enquanto nenhum caminho recomputa o hash de um
    dossie guardado, mudar a regra do selo nao invalida retroativamente nenhum dossie ja emitido. No
    dia em que alguem fechar o furo, este caso fica vermelho -- e ai a conferencia tem de vir junto
    com a leitura da era (`regra_do_hash`), senao todo dossie de antes passa a acusar adulteracao.
    """
    servico = next(c for c in _modulos_do_produto() if c.name == "service.py")
    arvore = ast.parse(servico.read_text(encoding="utf-8"))
    leitura = next(no for no in ast.walk(arvore)
                   if isinstance(no, ast.FunctionDef) and no.name == "get_dossier")
    chamadas = []
    for dentro in ast.walk(leitura):
        if isinstance(dentro, ast.Call):
            alvo = dentro.func
            nome = alvo.attr if isinstance(alvo, ast.Attribute) else getattr(alvo, "id", "")
            if nome in {"hash_do_dossie", "sha256", "file_sha256"}:
                chamadas.append(nome)
    assert not chamadas, (
        f"`get_dossier` passou a calcular hash ({chamadas}). Se ele agora CONFERE o conteudo "
        "guardado contra o `sha256` gravado, todo dossie emitido antes desta versao passa a acusar "
        "divergencia, porque o selo deles saiu da regra de precisao total. A conferencia so pode "
        "entrar junto com a leitura de `regra_do_hash`."
    )


def test_o_campo_de_era_fica_fora_do_payload_que_o_selo_cobre(gravado):
    """O registro da regra nao pode ser coberto pelo proprio selo, nem mudar o selo ao entrar.

    Campo que dissesse, DENTRO do payload selado, como o selo e calculado morderia o proprio rabo. E
    ele tambem nao pode mudar o valor do hash: dossie com e sem o campo tem de selar igual, senao a
    era nao seria declaracao e sim parte da conta.
    """
    assert gravado["regra_do_hash"] == REGRA_DO_HASH
    assert "regra_do_hash" in FORA_DO_HASH and "sha256" in FORA_DO_HASH
    sem_campo = {chave: valor for chave, valor in gravado.items() if chave != "regra_do_hash"}
    assert hash_do_dossie(sem_campo) == hash_do_dossie(gravado) == gravado["sha256"], (
        "o campo de era entrou na conta do selo. Ele tem de ficar fora do payload coberto."
    )
    outra = dict(gravado, regra_do_hash="regra-inventada")
    assert hash_do_dossie(outra) == gravado["sha256"], (
        "trocar o valor do campo de era mudou o selo; ele deixou de estar fora do payload coberto."
    )
