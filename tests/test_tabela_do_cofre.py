"""A tabela que le o cofre, conferida por dupla entrada e por PROCEDENCIA.

`src/safe_analytics/rotulos_auditoria.GRAVADOS_0_22` traduz o texto gravado num dossie antigo para o
codigo por onde o programa decide. E o artefato mais perigoso desta parte do produto: errar uma
chave ali nao estoura nada, so faz o veredito gravado deixar de ser reconhecido -- e um achado NAO
SUSTENTADO, o pior da escala, passa a aparecer na tela como alerta brando.

Antes deste arquivo, o unico teste da tabela conferia tres coisas -- os nomes dos oito enums, o
conjunto de codigos apontados e a quantidade de entradas -- e **nenhuma das tres amarra rotulo certo
a codigo certo**. Medido: dos 23 rotulos, 8 nao tinham guarda nenhuma (`Apta`,
`Apta com ressalvas`, `Moderada`, `Baixa`, `Limitação`, `Não sustentada`, `Adequada`, `Baixa` de
faixa), e uma permutacao de dois codigos entre si passava inteira, porque as tres asercoes sao
invariantes a permutacao.

TRES TESTEMUNHAS, e cada uma responde uma pergunta diferente:

  1. **dupla entrada** (`tests/rotulos_gravados_0_22.py`): a tabela e comparada chave por chave,
     enum por enum, contra uma lista escrita a mao que NUNCA SE MOVE. O cabecalho daquele arquivo
     explica por que ela nao pode ser fundida com `tests/rotulos_0_22.py`, que se move a cada rename
     declarado -- fundir as duas reabre o defeito do commit 4 pela porta do teste.
  2. **procedencia** (`ast`): a atribuicao de `GRAVADOS_0_22` tem de ser um literal de dicionario de
     literais, em todos os niveis. Compreensao, chamada ou referencia ao mapa vivo reprova. Isto
     fecha a regressao que a comparacao de valores nao ve: trocar a tabela pela derivacao
     `{nome: {rotulo: codigo for codigo, rotulo in enum.items()} ...}` deixava tudo verde, e sobre
     essa derivacao um rename DECLARADO -- forma ja aceita como valida -- reabria o defeito inteiro,
     com a contagem de painel divergente caindo de 1 para 0 e o documento estourando.
  3. **dado de verdade** (`tests/fixtures/dossie_0_22_0.json`): todo valor de enum que existe na
     fixture congelada tem de resolver para codigo. Cobre o que a tabela realmente encontra num
     arquivo escrito pela 0.22, em vez de so o que alguem lembrou de listar.

`ast` e nao expressao regular, de proposito: esta serie ja tem duas varreduras lexicas escritas a
mao, e cada uma custou uma rodada de auditoria. Para "esta atribuicao e um literal?" o `ast` da a
resposta exata de graca.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from safe_analytics import service as servico_mod
from safe_analytics.rotulos_auditoria import ENUMS, GRAVADOS_0_22
from rotulos_gravados_0_22 import GRAVADOS_NO_DISCO_0_22

RAIZ = Path(__file__).resolve().parents[1]
MAPA = RAIZ / "src" / "safe_analytics" / "rotulos_auditoria.py"
FIXTURE = RAIZ / "tests" / "fixtures" / "dossie_0_22_0.json"

# Onde cada valor de enum aparece na fixture congelada, para a terceira testemunha ler dado e nao
# lista. Caminho descrito como (enum, funcao que extrai os textos do dossie).
CAMPOS_DA_FIXTURE = {
    "situacao": lambda d: [d["parecer"]["situacao"]],
    "checklist": lambda d: [item["status"] for item in d["checklist"]],
    "reproducao": lambda d: [p["status"] for p in d["reprodutibilidade"]["paineis"]],
    "severidade": lambda d: [p["severidade"] for p in d["pontos"]],
    "avaliacao": lambda d: [c["avaliacao"] for c in d["criterios_analise"]],
    "relevancia": lambda d: [r["relevancia"] for r in d["resultados"]],
    "faixa": lambda d: [d["aptidao"]["faixa"]],
}


def _atribuicao_de(nome: str) -> ast.AST:
    """O no da atribuicao de `nome` no texto-fonte do modulo do mapa."""
    arvore = ast.parse(MAPA.read_text(encoding="utf-8"))
    achados = [no.value for no in ast.walk(arvore)
               if isinstance(no, ast.Assign) and any(isinstance(alvo, ast.Name) and alvo.id == nome for alvo in no.targets)]
    assert len(achados) == 1, f"esperava uma atribuicao de {nome} em {MAPA.name}, achei {len(achados)}"
    return achados[0]


def _nos_nao_literais(no: ast.AST) -> list[str]:
    """Todo no da arvore que nao e literal de dicionario nem constante, com linha e tipo."""
    if isinstance(no, ast.Constant):
        return []
    if isinstance(no, ast.Dict):
        fora = []
        for chave, valor in zip(no.keys, no.values):
            if chave is None:  # `**outro` dentro do literal: nao e par chave-valor
                fora.append(f"{type(no).__name__} com desempacotamento na linha {no.lineno}")
                continue
            fora += _nos_nao_literais(chave) + _nos_nao_literais(valor)
        return fora
    return [f"{type(no).__name__} na linha {getattr(no, 'lineno', '?')}"]


def test_a_tabela_do_cofre_confere_chave_por_chave_com_a_testemunha_que_nao_se_move():
    """Dupla entrada: a tabela do produto contra a lista escrita a mao que nunca acompanha rename.

    Compara os PARES, e nao o conjunto de valores nem a quantidade: permutacao de dois codigos entre
    si tem o mesmo conjunto e o mesmo tamanho, e era por ali que passava.
    """
    assert set(GRAVADOS_0_22) == set(GRAVADOS_NO_DISCO_0_22), (
        f"a tabela do cofre cobre os enums {sorted(GRAVADOS_0_22)} e a testemunha cobre "
        f"{sorted(GRAVADOS_NO_DISCO_0_22)}"
    )
    erros = []
    for enum, testemunha in GRAVADOS_NO_DISCO_0_22.items():
        tabela = GRAVADOS_0_22[enum]
        for rotulo, codigo in testemunha.items():
            if rotulo not in tabela:
                erros.append(f"{enum}: a tabela do cofre nao tem o rotulo gravado {rotulo!r} (deveria dar {codigo!r})")
            elif tabela[rotulo] != codigo:
                erros.append(f"{enum}: o rotulo gravado {rotulo!r} aponta para {tabela[rotulo]!r} e deveria apontar para {codigo!r}")
        for rotulo in tabela:
            if rotulo not in testemunha:
                erros.append(f"{enum}: a tabela do cofre tem o rotulo {rotulo!r}, que a 0.22 nunca gravou")
    assert not erros, (
        "a tabela que le o cofre divergiu da testemunha escrita a mao:\n" + "\n".join(erros)
        + "\n\nSe o conserto que te ocorreu foi editar tests/rotulos_gravados_0_22.py, leia o "
          "cabecalho dele antes: aquela lista testemunha o que esta GRAVADO NO DISCO de clientes e "
          "nao se move por rename. O conserto quase sempre e na tabela do produto."
    )


def test_a_tabela_do_cofre_e_literal_escrita_a_mao_e_isso_e_procedencia():
    """Procedencia, nao valor: a atribuicao tem de ser um literal de dicionario de literais.

    Comparar dois dicionarios no import nao ve a regressao de verdade. A derivacao
    `{nome: {rotulo: codigo for codigo, rotulo in enum.items()} for nome, enum in ENUMS.items()}`
    produz, no momento do import, exatamente os mesmos pares -- e passa por qualquer comparacao de
    valores. O que a denuncia e a FORMA da atribuicao, e e isso que este teste le.
    """
    no = _atribuicao_de("GRAVADOS_0_22")
    assert isinstance(no, ast.Dict), (
        f"GRAVADOS_0_22 deixou de ser um literal de dicionario: virou {type(no).__name__} na linha {no.lineno}. "
        "A tabela que le o cofre e escrita a mao de proposito; derivada do mapa vivo, ela acompanha "
        "rename e para de reconhecer o texto que esta gravado no cofre do cliente."
    )
    fora = _nos_nao_literais(no)
    assert not fora, (
        "GRAVADOS_0_22 tem no que nao e literal dentro da atribuicao: " + "; ".join(fora)
        + ". Compreensao, chamada, inversao ou referencia a nome do mapa vivo nao valem: a tabela "
          "tem de ser texto escrito a mao, par por par, porque ela descreve arquivo ja escrito."
    )
    # E nada do mapa vivo pode ser mencionado ali dentro, mesmo em forma que o teste acima aceite.
    nomes = sorted({n.id for n in ast.walk(no) if isinstance(n, ast.Name)})
    assert not nomes, f"GRAVADOS_0_22 referencia nome(s) {nomes} dentro da atribuicao; ela tem de ser literal pura"


@pytest.mark.parametrize("enum", sorted(CAMPOS_DA_FIXTURE))
def test_todo_valor_de_enum_da_fixture_congelada_resolve_para_codigo(enum):
    """Terceira testemunha, ancorada em dado: o que a 0.22 escreveu de verdade tem de ser entendido."""
    dossie = json.loads(FIXTURE.read_text(encoding="utf-8"))
    textos = CAMPOS_DA_FIXTURE[enum](dossie)
    assert textos, f"{enum}: a fixture nao tem nenhum valor deste enum e o caso mediria vazio"
    nao_resolvem = sorted({t for t in textos if servico_mod._codigo_de_rotulo(enum, t) is None})
    assert not nao_resolvem, (
        f"{enum}: valores gravados na fixture congelada que a tabela do cofre nao reconhece: {nao_resolvem}"
    )


def test_a_fixture_congelada_nao_cobre_tudo_e_e_por_isso_que_a_dupla_entrada_existe():
    """Mede o alcance da terceira testemunha, para ninguem contar com o que ela nao cobre.

    A fixture e dado de verdade e vale por isso, mas ela e UM dossie: so tem os valores que aquela
    analise produziu. Este teste mede quantos rotulos ficam de fora, para que o numero apareca em
    vez de a fixture parecer cobertura completa.
    """
    dossie = json.loads(FIXTURE.read_text(encoding="utf-8"))
    na_fixture = {(enum, texto) for enum, extrai in CAMPOS_DA_FIXTURE.items() for texto in extrai(dossie)}
    todos = {(enum, rotulo) for enum, tabela in GRAVADOS_NO_DISCO_0_22.items() for rotulo in tabela}
    de_fora = todos - na_fixture
    assert len(na_fixture) < len(todos), "a fixture passou a cobrir tudo; refaca a conta deste teste"
    # O numero exato nao e o ponto; o ponto e que ele nao e zero, e que a dupla entrada cobre o resto.
    assert de_fora, "sem rotulo de fora, este teste nao mede nada"
    for enum, rotulo in sorted(de_fora):
        assert rotulo in GRAVADOS_0_22[enum], f"{enum}/{rotulo!r} nao esta na fixture nem na tabela"


# ---------------------------------------------------------------------------------------------
# Bateria da tabela do cofre, e a mutacao DAS GUARDAS
# ---------------------------------------------------------------------------------------------
#
# As duas guardas acima sao escritas a mao, entao elas valem pelo que REPROVAM. As cenas abaixo
# alimentam as MESMAS funcoes que os testes dos arquivos de verdade usam, com texto de modulo
# sintetico, e o resultado esperado e o MOTIVO: qual asercao pega a cena.
#
# A forma da linha 1 e a regressao de verdade: com ela no lugar da tabela escrita a mao, 72 testes
# ficavam verdes, e sobre essa derivacao um rename DECLARADO -- forma ja aceita como valida --
# reabria o defeito do commit 4 inteiro.

PROCEDENCIA = "literal escrita a mao"
DERIVADA = "derivada, nao literal"

BATERIA_DE_PROCEDENCIA = (
    (
        "a derivacao programatica que invertia o mapa vivo",
        "GRAVADOS_0_22 = {nome: {rotulo: codigo for codigo, rotulo in enum.items()} for nome, enum in ENUMS.items()}",
        DERIVADA,
    ),
    (
        "derivacao de um enum so, com o resto escrito a mao",
        'GRAVADOS_0_22 = {"situacao": {"Apta": "apta"}, "reproducao": {r: c for c, r in REPRODUCAO.items()}}',
        DERIVADA,
    ),
    (
        "tabela montada por chamada de funcao",
        "GRAVADOS_0_22 = inverter(ENUMS)",
        DERIVADA,
    ),
    (
        "tabela montada por dict() em vez de literal",
        'GRAVADOS_0_22 = dict(situacao={"Apta": "apta"})',
        DERIVADA,
    ),
    (
        "literal com desempacotamento de outra tabela dentro",
        'GRAVADOS_0_22 = {"situacao": {"Apta": "apta"}, **outra_tabela}',
        DERIVADA,
    ),
    (
        "valor vindo de nome em vez de texto",
        'GRAVADOS_0_22 = {"situacao": {"Apta": CODIGO_APTA}}',
        DERIVADA,
    ),
    (
        "referencia simples a outro nome",
        "GRAVADOS_0_22 = OUTRA_TABELA",
        DERIVADA,
    ),
    (
        "a forma certa: literal de dicionario de literais, em dois niveis",
        'GRAVADOS_0_22 = {"situacao": {"Apta": "apta", "Não apta": "nao_apta"}}',
        PROCEDENCIA,
    ),
)


def _procedencia_de(texto: str) -> str:
    """A MESMA leitura que o teste dos arquivos de verdade faz, sobre o texto dado."""
    arvore = ast.parse(texto)
    achados = [no.value for no in ast.walk(arvore)
               if isinstance(no, ast.Assign) and any(isinstance(a, ast.Name) and a.id == "GRAVADOS_0_22" for a in no.targets)]
    assert len(achados) == 1
    no = achados[0]
    if not isinstance(no, ast.Dict):
        return DERIVADA
    if _nos_nao_literais(no):
        return DERIVADA
    if [n.id for n in ast.walk(no) if isinstance(n, ast.Name)]:
        return DERIVADA
    return PROCEDENCIA


def test_bateria_de_procedencia_da_tabela_do_cofre():
    """Cada forma de derivacao tem de ser reprovada, e a forma escrita a mao tem de passar."""
    erros = []
    for nome, fonte, esperado in BATERIA_DE_PROCEDENCIA:
        medido = _procedencia_de(fonte)
        if medido != esperado:
            erros.append(f"{nome}: esperado {esperado!r}, veio {medido!r} | fonte={fonte}")
    assert not erros, (
        "a bateria mede a PROCEDENCIA, nao o valor: duas tabelas com os mesmos pares podem ter "
        "procedencias diferentes, e e a procedencia que impede a regressao.\n" + "\n".join(erros)
    )
    medidas = {esperado for _, _, esperado in BATERIA_DE_PROCEDENCIA}
    assert medidas == {PROCEDENCIA, DERIVADA}, f"a bateria deixou de exercitar um dos dois resultados: {medidas}"
    assert len(BATERIA_DE_PROCEDENCIA) >= 8, f"a bateria encolheu para {len(BATERIA_DE_PROCEDENCIA)} casos"


def test_mutacao_da_guarda_de_procedencia():
    """Mutacao DA GUARDA: desligada a asercao de procedencia, a derivacao volta a passar.

    Sem isto, "a guarda pega a derivacao" seria uma frase. A mutacao e a propria leitura reduzida ao
    que a versao anterior fazia -- comparar dois dicionarios de valores --, e a prova e que a
    derivacao passa por ela e NAO passa pela leitura de procedencia.
    """
    derivada = BATERIA_DE_PROCEDENCIA[0][1]
    assert _procedencia_de(derivada) == DERIVADA, "a guarda de procedencia parou de pegar a derivacao"

    # A guarda ANTIGA: comparar os pares que a derivacao produz com os do mapa vivo. Ela passa,
    # porque no momento do import os pares sao exatamente os mesmos -- e e por isso que medir valor
    # nunca ia pegar esta cena.
    como_antes = {nome: {rotulo: codigo for codigo, rotulo in enum.items()} for nome, enum in ENUMS.items()}
    assert set(como_antes) == set(ENUMS)
    assert all(set(t.values()) == set(ENUMS[n]) for n, t in como_antes.items())
    assert all(len(t) == len(ENUMS[n]) for n, t in como_antes.items())
    # As tres asercoes da guarda antiga: todas verdes sobre a derivacao. A nova nao.


def test_mutacao_da_guarda_de_dupla_entrada():
    """Mutacao DA GUARDA: a testemunha derivada em vez de escrita a mao para de testemunhar.

    Se alguem "simplificar" `tests/rotulos_gravados_0_22.py` para uma derivacao de `ENUMS` ou de
    `GRAVADOS_0_22`, a dupla entrada passa a concordar com qualquer coisa. Este teste mostra as duas
    formas de simplificacao e o que cada uma deixa de pegar.
    """
    permutada = {nome: dict(tabela) for nome, tabela in GRAVADOS_NO_DISCO_0_22.items()}
    rot = list(permutada["reproducao"])
    permutada["reproducao"][rot[1]], permutada["reproducao"][rot[3]] = (
        permutada["reproducao"][rot[3]], permutada["reproducao"][rot[1]])

    def confere(tabela, testemunha) -> list[str]:
        return [f"{enum}:{rotulo}" for enum, t in testemunha.items() for rotulo, codigo in t.items()
                if tabela[enum].get(rotulo) != codigo]

    # Com a testemunha escrita a mao, a permutacao e pega e NOMEADA.
    achados = confere(permutada, GRAVADOS_NO_DISCO_0_22)
    assert achados, "a dupla entrada parou de pegar permutacao de codigos"
    assert all(a.startswith("reproducao:") for a in achados), achados

    # Com a testemunha derivada da propria tabela, ela concorda com a permutacao: nao testemunha.
    derivada_da_tabela = {nome: dict(t) for nome, t in permutada.items()}
    assert not confere(permutada, derivada_da_tabela), (
        "testemunha derivada da tabela deveria concordar com qualquer coisa; se nao concorda, este "
        "teste deixou de medir a simplificacao que ele existe para proibir"
    )

    # E com a testemunha derivada do mapa VIVO, ela e a armadilha do cabecalho: um rename declarado
    # a faria exigir que as chaves do cofre fossem renomeadas junto.
    derivada_do_mapa = {nome: {rotulo: codigo for codigo, rotulo in enum.items()} for nome, enum in ENUMS.items()}
    assert not confere(GRAVADOS_0_22, derivada_do_mapa), "hoje os dois coincidem, como esperado"
    renomeado = {nome: dict(enum) for nome, enum in ENUMS.items()}
    renomeado["reproducao"]["divergente"] = "Painel que nao bateu"
    derivada_apos_rename = {nome: {rotulo: codigo for codigo, rotulo in enum.items()} for nome, enum in renomeado.items()}
    assert confere(GRAVADOS_0_22, derivada_apos_rename), (
        "testemunha derivada do mapa vivo deveria ficar vermelha depois de um rename DECLARADO, "
        "empurrando quem conserta a renomear as chaves do cofre -- que e o defeito de volta"
    )


TESTEMUNHA = RAIZ / "tests" / "rotulos_gravados_0_22.py"


def test_a_testemunha_da_dupla_entrada_tambem_e_literal_escrita_a_mao():
    """Buraco achado mutando a propria guarda: testemunha derivada concorda com qualquer coisa.

    A dupla entrada so vale se as duas entradas forem independentes. Nada impedia que
    `tests/rotulos_gravados_0_22.py` fosse reescrito como `{n: dict(v) for n, v in GRAVADOS_0_22}`:
    a comparacao chave por chave continuava verde, e a testemunha deixava de testemunhar. Medido --
    a mutacao passava.

    A mesma leitura de procedencia que vale para a tabela do produto vale para a testemunha, e mais
    uma condicao: o arquivo da testemunha nao pode importar NADA do produto. Testemunha que le o
    reu nao e testemunha.
    """
    fonte = TESTEMUNHA.read_text(encoding="utf-8")
    arvore = ast.parse(fonte)
    achados = [no.value for no in ast.walk(arvore)
               if isinstance(no, ast.Assign) and any(isinstance(a, ast.Name) and a.id == "GRAVADOS_NO_DISCO_0_22" for a in no.targets)]
    assert len(achados) == 1, f"esperava uma atribuicao de GRAVADOS_NO_DISCO_0_22, achei {len(achados)}"
    no = achados[0]
    assert isinstance(no, ast.Dict), (
        f"a testemunha deixou de ser literal: virou {type(no).__name__} na linha {no.lineno}"
    )
    fora = _nos_nao_literais(no)
    assert not fora, f"a testemunha tem no que nao e literal: {'; '.join(fora)}"
    nomes = sorted({n.id for n in ast.walk(no) if isinstance(n, ast.Name)})
    assert not nomes, f"a testemunha referencia nome(s) {nomes}: ela tem de ser texto escrito a mao"

    # E nada de importar o produto: nem o mapa, nem a tabela, nem o outro congelado.
    importados = []
    for no_import in ast.walk(arvore):
        if isinstance(no_import, ast.ImportFrom) and no_import.module not in (None, "__future__"):
            importados.append(no_import.module)
        elif isinstance(no_import, ast.Import):
            importados += [a.name for a in no_import.names]
    proibidos = sorted(m for m in importados if "safe_analytics" in m or "rotulos" in m)
    assert not proibidos, (
        f"a testemunha importa {proibidos}. Ela existe para discordar da tabela do produto quando a "
        "tabela estiver errada; lendo o produto, ela concorda com o que estiver escrito la."
    )
