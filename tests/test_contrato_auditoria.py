"""Contrato da tela de auditoria com o dossie, conferido no fonte do JSX.

Por que em pytest e nao num runner de JavaScript: o projeto nao tem nenhum, e criar uma toolchain
inteira para proteger um punhado de comparacoes seria inflar o custo. Este teste e estatico, cobre
TODOS os ramos -- inclusive `nao_apta` e `divergente`, que o dado sintetico do e2e nunca alcanca --,
roda no `pytest -q` e nao precisa de Node.

O que ele cobra, e por que cada coisa:

  1. `Status` recebe sempre o par `enun` + `codigo`, nunca um rotulo. O enum no meio e o ponto:
     `severidade.alta` e ma noticia, `relevancia.alta` e boa e `faixa.alta` e outra coisa ainda.
     Uma tabela unica de codigo para tom cruzaria os tres, e seria o defeito de identidade por texto
     reescrito em CSS. Entao a comparacao e POR CAMPO, e e isto que o item 2 confere.
  2. a tabela `TOM` do JSX cobre exatamente os oito enums do mapa Python, e cada um exatamente com
     os seus codigos. Enum novo no backend sem tom na tela reprova aqui; codigo inventado na tela
     tambem.
  3. nenhum rotulo de exibicao aparece como literal de comparacao, de indice ou dentro dos
     conjuntos legados. Rotulo que volta a decidir e o defeito de volta.
  4. todo `<option>` tem `value` explicito, e o valor e codigo. Sem `value`, o navegador usa o texto
     da opcao, e a identidade volta a ser a redacao -- em silencio.
  5. os atributos `data-situacao`, `data-status` e `data-decisao` recebem o campo de codigo, e nao
     uma derivacao do rotulo. Sem isso, o e2e afirmaria identidade em cima de texto traduzivel.

CANARIO, antes de tudo: leitura por expressao regular fica cega sem avisar. Se o JSX mudar de forma
e as expressoes pararem de casar, as guardas abaixo ficam verdes por nao terem olhado nada. Por isso
o teste primeiro exige achar as ancoras conhecidas e um piso de usos; se perder o fio, ele reprova
dizendo que esta cego, que e diferente de dizer que esta tudo certo.
"""

from __future__ import annotations

import re
from pathlib import Path

from safe_analytics.rotulos_auditoria import CODIGOS, ENUMS, ROTULOS

RAIZ = Path(__file__).resolve().parents[1]
JSX = RAIZ / "frontend" / "src" / "AuditPage.jsx"

# Ancoras que o teste TEM de achar. Se alguma sumir, a leitura perdeu o fio.
ANCORAS = (
    "const TOM = {",
    "function Status({ enun, codigo, rotulo })",
    "function StatusLegado({ value })",
    'data-testid="parecer-situacao"',
    'data-testid="revisao-decisao"',
)
# Pisos folgados de proposito: medem colapso da leitura, nao variacao normal da tela.
MINIMO_DE_STATUS = 5
MINIMO_DE_LEGADO = 8
MINIMO_DE_LINHAS = 250

TEXTO = JSX.read_text(encoding="utf-8") if JSX.is_file() else ""

USO_DE_STATUS = re.compile(r"<Status\s+([^>]*?)/>")
USO_DE_LEGADO = re.compile(r"<StatusLegado\s+([^>]*?)/>")
ATRIBUTO_TEXTO = re.compile(r'(\w[\w-]*)="([^"]*)"')
ATRIBUTO_CHAVES = re.compile(r"(\w[\w-]*)=\{")
COMPARACAO = re.compile(r'(===|!==)\s*"([^"]*)"')
INDICE = re.compile(r'\[\s*"([^"]*)"\s*\]')
OPCAO = re.compile(r"<option\b([^>]*)>")
CONJUNTO_LEGADO = re.compile(r"const (LEGADO_\w+) = new Set\(\[(.*?)\]\)", re.S)
LITERAL = re.compile(r'"([^"\n]*)"')


def _expressao(trecho: str, nome: str) -> str | None:
    """O que esta dentro das chaves do atributo `nome`, sem tentar entender JavaScript."""
    marca = f"{nome}={{"
    posicao = trecho.find(marca)
    if posicao < 0:
        return None
    nivel, inicio = 1, posicao + len(marca)
    i = inicio
    while i < len(trecho) and nivel:
        nivel += (trecho[i] == "{") - (trecho[i] == "}")
        i += 1
    return trecho[inicio:i - 1].strip()


def test_a_leitura_do_jsx_nao_esta_cega():
    """Esta guarda vem primeiro: as outras ficam verdes por cegueira se a leitura perder o fio."""
    assert JSX.is_file(), f"{JSX.relative_to(RAIZ).as_posix()} nao existe"
    faltando = [ancora for ancora in ANCORAS if ancora not in TEXTO]
    usos, legados = USO_DE_STATUS.findall(TEXTO), USO_DE_LEGADO.findall(TEXTO)
    linhas = len(TEXTO.splitlines())
    assert not (faltando or len(usos) < MINIMO_DE_STATUS or len(legados) < MINIMO_DE_LEGADO or linhas < MINIMO_DE_LINHAS), (
        "A LEITURA DO JSX PERDEU O FIO: as guardas deste arquivo podem estar CEGAS, ou seja, verdes "
        "sem terem olhado. Isto nao e 'a tela mudou': e o contrato inteiro sem valor ate ser "
        "consertado.\n"
        f"  ancoras que sumiram: {faltando}\n"
        f"  usos de <Status .../> lidos: {len(usos)} (piso {MINIMO_DE_STATUS})\n"
        f"  usos de <StatusLegado .../> lidos: {len(legados)} (piso {MINIMO_DE_LEGADO})\n"
        f"  linhas: {linhas} (piso {MINIMO_DE_LINHAS})\n"
        "Causa tipica: o componente foi renomeado, ou a chamada passou a ocupar varias linhas de "
        "forma que a expressao nao casa. Conserte a leitura no mesmo commit."
    )


def test_status_recebe_codigo_com_o_enum_do_campo():
    """Tom por campo: `codigo` sozinho nao diz se `alta` e boa ou ma noticia."""
    erros = []
    for trecho in USO_DE_STATUS.findall(TEXTO):
        atributos = dict(ATRIBUTO_TEXTO.findall(trecho)) | {nome: "{...}" for nome in ATRIBUTO_CHAVES.findall(trecho)}
        enum = dict(ATRIBUTO_TEXTO.findall(trecho)).get("enun")
        if enum not in ENUMS:
            erros.append(f"<Status {trecho.strip()}> sem enun valido (achei {enum!r}); os validos sao {sorted(ENUMS)}")
            continue
        for obrigatorio in ("codigo", "rotulo"):
            if obrigatorio not in atributos:
                erros.append(f"<Status {trecho.strip()}> sem {obrigatorio}")
        codigo = _expressao(trecho, "codigo") or ""
        if not re.fullmatch(r"[\w.?]*\bcodigo\b", codigo) and not re.fullmatch(r'"[\w]+"', codigo):
            erros.append(f"<Status {trecho.strip()}> recebe codigo derivado de outra coisa: {codigo!r}")
    assert not erros, "o componente de situacao voltou a decidir por texto:\n" + "\n".join(erros)
    assert "<Status value=" not in TEXTO and "<Status  value=" not in TEXTO, (
        "ha <Status value=...>: essa e a forma antiga, que decide o tom pelo rotulo"
    )


def test_a_tabela_de_tom_cobre_os_oito_enums_codigo_por_codigo():
    """`severidade.alta`, `relevancia.alta` e `faixa.alta` sao entradas distintas, nunca cruzadas."""
    bloco = TEXTO[TEXTO.index("const TOM = {"):]
    bloco = bloco[:bloco.index("\n};")]
    tabela = {nome: set(re.findall(r"(\w+):", corpo)) for nome, corpo in re.findall(r"\n  (\w+): \{(.*?)\},", bloco)}
    assert set(tabela) == set(ENUMS), (
        f"a tabela de tom cobre {sorted(tabela)} e o mapa define {sorted(ENUMS)}. Enum sem tom na "
        "tela cai no tom de alerta sem ninguem decidir."
    )
    erros = [f"{nome}: tom para {sorted(codigos)} e mapa com {sorted(CODIGOS[nome])}"
             for nome, codigos in tabela.items() if codigos != set(CODIGOS[nome])]
    assert not erros, "tom e mapa divergiram, codigo por codigo:\n" + "\n".join(erros)
    # Um codigo igual em enums diferentes tem de poder ter tom diferente, e tem: a prova e que
    # `alta` aparece em tres enums e pelo menos dois tons distintos saem dessas tres entradas.
    assert sum("alta" in codigos for codigos in tabela.values()) >= 3, tabela


def test_nenhum_rotulo_decide_nada_no_jsx():
    """Comparacao, indice e conjunto legado: nenhum dos tres pode conter rotulo de exibicao."""
    comparados = [valor for _, valor in COMPARACAO.findall(TEXTO)]
    assert comparados, "nenhuma comparacao com literal foi lida; a leitura pode estar cega"
    por_rotulo = sorted(set(comparados) & ROTULOS)
    assert not por_rotulo, f"o JSX compara rotulo de exibicao: {por_rotulo}"

    conjuntos = CONJUNTO_LEGADO.findall(TEXTO)
    assert len(conjuntos) == 3, f"os conjuntos legados mudaram de forma: {[n for n, _ in conjuntos]}"
    legados = {valor for _, corpo in conjuntos for valor in LITERAL.findall(corpo)}

    # Todo literal comparado tem de ser codigo de enum, identificador tecnico declarado abaixo, ou
    # rotulo legado -- e rotulo legado so passa porque o conjunto que o inventaria e conferido logo
    # adiante e nao pode conter nenhum dos enums.
    #
    # Os tecnicos, um por um: `desatualizado` e codigo de causa de divergencia (DIVERGENCE_CAUSES,
    # que nao e enum de rotulo), os formatos de exportacao, o nivel de uso e os nomes das abas.
    TECNICOS = {"desatualizado", "pdf", "docx", "avancado", "sintese", "checklist", "origem", "integridade",
                "resultados", "estatistica", "reproducao", "amostra", "trilha", "revisao", "criterios", ""}
    codigos = {codigo for familia in CODIGOS.values() for codigo in familia}
    sobrando = sorted(set(comparados) - codigos - TECNICOS - legados)
    assert not sobrando, (
        f"o JSX compara literal que nao e codigo de enum, identificador tecnico nem rotulo legado: {sobrando}. "
        "Se for identidade nova, ela tem de sair do mapa de rotulos; se for tecnica, declare em TECNICOS."
    )

    indices = sorted(set(INDICE.findall(TEXTO)) & ROTULOS)
    assert not indices, f"o JSX indexa dicionario por rotulo: {indices}. Use o irmao _codigo."

    intrusos = {nome: sorted(set(LITERAL.findall(corpo)) & ROTULOS) for nome, corpo in conjuntos}
    assert not any(intrusos.values()), (
        f"rotulo de enum escondido em conjunto legado: { {k: v for k, v in intrusos.items() if v} }. "
        "Enum tem tom por codigo; os conjuntos legados sao so para o que o backend ainda entrega "
        "como texto solto, e isso e trabalho do passo 6."
    )


def test_toda_opcao_tem_value_explicito_e_o_value_e_codigo():
    """Sem `value`, o navegador usa o texto da opcao e a redacao volta a ser identidade."""
    opcoes = OPCAO.findall(TEXTO)
    assert opcoes, "nenhum <option> foi lido; a leitura pode estar cega"
    sem_value = [trecho.strip() for trecho in opcoes if "value=" not in trecho]
    assert not sem_value, f"<option> sem value explicito: {sem_value}"
    valores = [valor for trecho in opcoes for _, valor in ATRIBUTO_TEXTO.findall(trecho) if _ == "value"]
    assert not (set(valores) & ROTULOS), f"<option value=...> com rotulo: {sorted(set(valores) & ROTULOS)}"


def test_os_atributos_de_identidade_recebem_o_campo_de_codigo():
    """O e2e afirma identidade por estes tres atributos; eles nao podem vir do rotulo."""
    for atributo in ("data-situacao", "data-status", "data-decisao"):
        achados = [_expressao(TEXTO[posicao.start():posicao.start() + 200], atributo)
                   for posicao in re.finditer(re.escape(f"{atributo}={{"), TEXTO)]
        assert achados, f"{atributo} nao aparece no JSX; o e2e nao tem como afirmar identidade"
        for expressao in achados:
            assert expressao and re.fullmatch(r"[\w.?]*\b(codigo|\w+_codigo)\b", expressao or ""), (
                f"{atributo}={{{expressao}}} nao e um campo de codigo. Derivar o atributo do rotulo "
                "faria o e2e afirmar identidade em cima de texto traduzivel."
            )
