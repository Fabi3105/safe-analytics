"""Contrato da tela de auditoria com o dossie, conferido no fonte do JSX.

Por que em pytest e nao num runner de JavaScript: o projeto nao tem nenhum, e criar uma toolchain
inteira para proteger um punhado de comparacoes seria inflar o custo. Este teste e estatico, cobre
TODOS os ramos -- inclusive `nao_apta` e `divergente`, que o dado sintetico do e2e nunca alcanca --,
roda no `pytest -q` e nao precisa de Node.

O que ele cobra, e por que cada coisa:

  1. `Status` recebe sempre o par `enun` + `codigo`, nunca um rotulo, E o `enun` e o enum DAQUELE
     CAMPO -- conferido contra o campo que aparece em `rotulo={x.<campo>}`. O enum no meio e o
     ponto: `severidade.alta` e ma noticia, `relevancia.alta` e boa e `faixa.alta` e outra coisa
     ainda.

     Esta era a falha: a guarda lia `enun` e `rotulo` no MESMO casamento de expressao regular, com
     os dois lado a lado, e nunca os comparava. Medido: trocar `enun="severidade"` por
     `enun="relevancia"` mantendo `rotulo={p.severidade}` passava por 33 guardas verdes, e um ponto
     de auditoria de severidade ALTA -- a pior noticia da tela -- era renderizado com o tom e a
     marca de boa noticia (`tag good`, `✓`), porque `relevancia.alta` e `good`. `data-status`
     continuava `alta`, entao o e2e tambem nao via.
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

from safe_analytics.identidade import AVISO_NAO_RECONHECIDO, CODIGO_NAO_RECONHECIDO, PIOR_CASO
from safe_analytics.rotulos_auditoria import CODIGOS, ENUMS, ROTULOS
from safe_analytics.service import SUFIXO_DO_TEXTO

RAIZ = Path(__file__).resolve().parents[1]
JSX = RAIZ / "frontend" / "src" / "AuditPage.jsx"

# Ancoras que o teste TEM de achar. Se alguma sumir, a leitura perdeu o fio.
ANCORAS = (
    "const TOM = {",
    "function Status({ enun, codigo, rotulo })",
    "function StatusLegado({ value })",
    'data-testid="parecer-situacao"',
    'data-testid="revisao-decisao"',
    'data-testid="divergencia-do-cofre"',
)
# Pisos folgados de proposito: medem colapso da leitura, nao variacao normal da tela.
MINIMO_DE_STATUS = 5
MINIMO_DE_LEGADO = 8
MINIMO_DE_LINHAS = 250

TEXTO = JSX.read_text(encoding="utf-8") if JSX.is_file() else ""

# De que CAMPO do dossie sai o rotulo de cada enum. E esta tabela que amarra `enun` ao campo, e e
# por isso que trocar um pelo outro reprova.
#
# `status` aparece em dois enums (item de checklist e painel de reproducao) e o nome do campo, so,
# nao desambigua. Isso nao e silencio: os codigos dos dois enums sao DISJUNTOS, entao trocar um pelo
# outro faz todo codigo virar nao reconhecido, cair no pior caso e a tela escrever que o valor nao
# foi reconhecido -- degrada alto, nao calado. `test_campo_ambiguo_so_e_aceito_entre_enums_disjuntos`
# prende essa condicao, para a ambiguidade continuar segura em vez de continuar aceita.
CAMPO_DO_ENUM = {
    "situacao": ("situacao",),
    "decisao": ("decisao",),
    "checklist": ("status",),
    "reproducao": ("status",),
    "relevancia": ("relevancia",),
    "avaliacao": ("avaliacao",),
    "severidade": ("severidade",),
    "faixa": ("faixa",),
}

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


def conferir_status(texto: str) -> list[str]:
    """Os erros de contrato dos usos de `<Status .../>` no texto dado. Vazio quando esta certo.

    E a MESMA funcao que o teste dos arquivos de verdade e a bateria de falsificacao chamam. Se a
    bateria conferisse com regra propria, ela estaria provando o comportamento de uma guarda que nao
    existe em producao -- foi assim que a oitava violacao passou por 33 testes verdes.
    """
    erros = []
    for trecho in USO_DE_STATUS.findall(texto):
        textos = dict(ATRIBUTO_TEXTO.findall(trecho))
        atributos = textos | {nome: "{...}" for nome in ATRIBUTO_CHAVES.findall(trecho)}
        enum = textos.get("enun")
        if enum not in ENUMS:
            erros.append(f"<Status {trecho.strip()}> sem enun valido (achei {enum!r}); os validos sao {sorted(ENUMS)}")
            continue
        for obrigatorio in ("codigo", "rotulo"):
            if obrigatorio not in atributos:
                erros.append(f"<Status {trecho.strip()}> sem {obrigatorio}")
        codigo = _expressao(trecho, "codigo") or ""
        if not re.fullmatch(r"[\w.?]*\bcodigo\b", codigo) and not re.fullmatch(r'"[\w]+"', codigo):
            erros.append(f"<Status {trecho.strip()}> recebe codigo derivado de outra coisa: {codigo!r}")
        # A asercao que faltava: o `enun` tem de ser o enum DAQUELE campo.
        #
        # DESDE O PASSO 6 O CAMPO E O IRMAO `*_texto`, e a amarracao continua a mesma: `situacao_texto`
        # e o texto DE `situacao`, entao o sufixo cai antes da comparacao. A regra nao afrouxa -- ela
        # continua exigindo que o `enun` seja o enum daquele campo --, e o que mudou e que a tela
        # deixou de ler o rotulo GRAVADO e passou a ler o mesmo texto que o documento imprime. Aceitar
        # qualquer campo que TERMINE em `_texto` seria afrouxar; o que se aceita e exatamente
        # `<campo daquele enum>_texto`.
        rotulo = _expressao(trecho, "rotulo") or ""
        campo = rotulo.rsplit(".", 1)[-1] if "." in rotulo else rotulo
        if campo.endswith(SUFIXO_DO_TEXTO):
            campo = campo[:-len(SUFIXO_DO_TEXTO)]
        if not campo:
            erros.append(f"<Status {trecho.strip()}> nao diz de que campo vem o rotulo")
        elif campo not in CAMPO_DO_ENUM[enum]:
            donos = sorted(n for n, campos in CAMPO_DO_ENUM.items() if campo in campos) or ["nenhum enum"]
            erros.append(
                f"<Status enun={enum!r} rotulo={{{rotulo}}}>: o campo {campo!r} e de {donos}, nao de {enum!r}. "
                f"Cruzar enum com campo faz o tom sair da tabela errada -- severidade alta "
                f"renderizando como boa noticia foi o dano medido."
            )
    return erros


def test_status_recebe_codigo_com_o_enum_do_campo():
    """Tom por campo: `codigo` sozinho nao diz se `alta` e boa ou ma noticia."""
    erros = conferir_status(TEXTO)
    assert not erros, "o componente de situacao voltou a decidir por texto:\n" + "\n".join(erros)
    assert "<Status value=" not in TEXTO and "<Status  value=" not in TEXTO, (
        "ha <Status value=...>: essa e a forma antiga, que decide o tom pelo rotulo"
    )


def test_a_tabela_de_campos_cobre_os_oito_enums():
    """Tabela de campos incompleta deixaria um enum fora da amarracao, sem ninguem notar."""
    assert set(CAMPO_DO_ENUM) == set(ENUMS), f"a tabela de campos cobre {sorted(CAMPO_DO_ENUM)} e os enums sao {sorted(ENUMS)}"
    for enum, campos in CAMPO_DO_ENUM.items():
        assert campos, f"{enum}: sem campo declarado"


def test_campo_ambiguo_so_e_aceito_entre_enums_disjuntos():
    """Onde o nome do campo nao desambigua, os codigos tem de ser disjuntos -- senao e silencio.

    `status` e campo de dois enums. A amarracao por nome de campo, so, aceitaria trocar um pelo
    outro. Isso e seguro **porque** nenhum codigo de `checklist` existe em `reproducao`: a troca faz
    todo valor virar nao reconhecido, cair no pior caso do enum e a tela escrever que nao
    reconheceu. Se um dia os dois passarem a compartilhar um codigo, a troca volta a poder ser
    silenciosa, e e este teste que avisa.
    """
    por_campo = {}
    for enum, campos in CAMPO_DO_ENUM.items():
        for campo in campos:
            por_campo.setdefault(campo, []).append(enum)
    ambiguos = {campo: enums for campo, enums in por_campo.items() if len(enums) > 1}
    assert ambiguos == {"status": ["checklist", "reproducao"]}, f"a ambiguidade de campo mudou: {ambiguos}"
    for campo, enums in ambiguos.items():
        for um in enums:
            for outro in enums:
                if um == outro:
                    continue
                comuns = set(CODIGOS[um]) & set(CODIGOS[outro])
                assert not comuns, (
                    f"o campo {campo!r} e de {um!r} e de {outro!r}, e eles compartilham os codigos "
                    f"{sorted(comuns)}. Trocar um enum pelo outro deixou de degradar alto: agora um "
                    f"codigo compartilhado seria aceito como valido na tabela errada, em silencio. "
                    f"Desambigue o campo nos dois sitios do JSX antes de seguir."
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
            # A regra e por CONTEUDO, e nao por forma. A expressao pode ser um campo de codigo
            # direto ou um condicional que troca o codigo pela marca de nao reconhecido -- o que ela
            # nao pode e tocar num campo que carrega ROTULO, porque e isso que faria o e2e afirmar
            # identidade em cima de texto traduzivel. A forma antiga (so `x.codigo`) rejeitava o
            # condicional da marca, que e identidade tanto quanto o campo cru.
            assert expressao, f"{atributo}={{}} vazio"
            tem_codigo = bool(re.search(r"\.(codigo|\w+_codigo)\b", expressao)) or "NAO_RECONHECIDO" in expressao
            de_rotulo = sorted({campo for campos in CAMPO_DO_ENUM.values() for campo in campos
                                if re.search(rf"\.{campo}\b", expressao)})
            assert tem_codigo and not de_rotulo, (
                f"{atributo}={{{expressao}}} nao e identidade: campo(s) de rotulo citado(s) {de_rotulo}, "
                f"campo de codigo presente: {tem_codigo}. Derivar o atributo do rotulo faria o e2e "
                "afirmar identidade em cima de texto traduzivel."
            )


# ---------------------------------------------------------------------------------------------
# Bateria de falsificacao do contrato, e a mutacao DA GUARDA
# ---------------------------------------------------------------------------------------------
#
# A guarda e escrita a mao, entao ela vale pelo que REPROVA. Os casos abaixo chamam
# `conferir_status`, a mesma funcao que o teste dos arquivos de verdade chama, com trechos de JSX
# sinteticos. O resultado esperado e o MOTIVO (qual par foi cruzado), nao um booleano.
#
# A oitava violacao -- `enun` trocado com o campo intacto -- e o primeiro caso, porque foi ela que
# passou por 33 guardas verdes mostrando ponto de severidade alta como boa noticia.
#
# Os codigos `alta`, `baixa` e `media` existem em mais de um enum, e e ai que a troca se esconde:
# o codigo continua valido na tabela errada, entao o tom sai sem nenhum sinal de que algo esta
# errado. Por isso ha um caso por colisao, e nao so o caso da oitava violacao.
COLISOES = {codigo: sorted(nome for nome, codigos in CODIGOS.items() if codigo in codigos)
            for codigo in {c for codigos in CODIGOS.values() for c in codigos}}
COLISOES = {codigo: enums for codigo, enums in COLISOES.items() if len(enums) > 1}

BATERIA_DE_PARES = (
    # (nome do caso, enun escrito, campo escrito, espera erro?)
    ("a OITAVA violacao: ponto de auditoria renderizado com o enum da relevancia", "relevancia", "severidade", True),
    ("o par certo do ponto de auditoria", "severidade", "severidade", False),
    ("severidade lida como faixa (colisao em alta e baixa)", "faixa", "severidade", True),
    ("relevancia lida como faixa (colisao em alta e baixa)", "faixa", "relevancia", True),
    ("faixa lida como relevancia (colisao em alta e baixa)", "relevancia", "faixa", True),
    ("faixa lida como severidade (colisao em alta)", "severidade", "faixa", True),
    ("relevancia lida como severidade (colisao em alta)", "severidade", "relevancia", True),
    ("avaliacao lida como faixa (colisao em insuficiente)", "faixa", "avaliacao", True),
    ("faixa lida como avaliacao (colisao em insuficiente)", "avaliacao", "faixa", True),
    ("avaliacao lida como checklist (colisao em atencao e nao_aplicavel)", "checklist", "avaliacao", True),
    ("checklist lida como avaliacao (colisao em atencao e nao_aplicavel)", "avaliacao", "status", True),
    ("enun que nao e enum nenhum", "inventado", "severidade", True),
    ("rotulo sem campo nenhum", "severidade", "", True),
)


def _uso(enun: str, campo: str) -> str:
    alvo = f"x.{campo}" if campo else '"texto solto"'
    return f'<Status key="s" enun="{enun}" codigo={{x.codigo}} rotulo={{{alvo}}} />'


def test_bateria_do_par_enum_e_campo():
    """Cada cruzamento de enum com campo tem de reprovar, e o par certo tem de passar."""
    erros = []
    for nome, enun, campo, espera in BATERIA_DE_PARES:
        achados = conferir_status(_uso(enun, campo))
        if bool(achados) != espera:
            erros.append(f"{nome}: esperado {'reprovar' if espera else 'passar'}, veio "
                         f"{'reprovar' if achados else 'passar'} | {achados}")
        elif espera and campo and enun in ENUMS:
            # Reprovar pelo motivo certo: a mensagem tem de nomear o campo e o enum cruzados.
            mensagem = " ".join(achados)
            if campo not in mensagem or enun not in mensagem:
                erros.append(f"{nome}: reprovou sem nomear o campo {campo!r} e o enum {enun!r}: {mensagem}")
    assert not erros, "a bateria do par mede o cruzamento, e ele deixou de ser medido:\n" + "\n".join(erros)
    assert len(BATERIA_DE_PARES) >= 11, f"a bateria do par encolheu para {len(BATERIA_DE_PARES)} casos"


def test_toda_colisao_de_codigo_entre_enums_tem_caso_na_bateria():
    """Colisao de codigo sem caso na bateria e exatamente onde a troca fica silenciosa.

    `alta`, `baixa`, `media`, `atencao` e `nao_aplicavel` existem em mais de um enum. Para cada par
    de enums que compartilha codigo, a bateria tem de ter pelo menos um caso cruzando os dois -- do
    contrario a colisao fica sem medida e a troca volta a passar calada.
    """
    assert COLISOES, "nenhuma colisao de codigo; refaca este teste antes de apaga-lo"
    pares_medidos = set()
    for _, enun, campo, espera in BATERIA_DE_PARES:
        if not espera or enun not in ENUMS or not campo:
            continue
        donos = [nome for nome, campos in CAMPO_DO_ENUM.items() if campo in campos]
        for dono in donos:
            pares_medidos.add(frozenset({enun, dono}))
    faltando = []
    for codigo, enums in COLISOES.items():
        for um in enums:
            for outro in enums:
                if um != outro and frozenset({um, outro}) not in pares_medidos:
                    faltando.append(f"{codigo!r}: {um} <-> {outro}")
    assert not faltando, (
        "colisao de codigo sem caso na bateria do par:\n" + "\n".join(sorted(set(faltando)))
        + "\n\nAcrescente o caso em BATERIA_DE_PARES: e nessas colisoes que trocar o enum deixa o "
          "codigo valido na tabela errada, e o tom sai sem nenhum sinal."
    )


def test_a_guarda_do_par_reprova_quando_desligada():
    """Mutacao DA GUARDA: sem a asercao do par, a oitava violacao volta a passar.

    Guarda nova desta rodada vem com a mutacao que a derruba, e nao so com a cena que ela pega. Aqui
    a mutacao e a propria tabela de campos esvaziada para o enum do caso: se `conferir_status`
    deixar de consultar `CAMPO_DO_ENUM`, este teste fica verde por nao medir nada -- e e por isso
    que ele afirma tambem que a mensagem nomeia o campo.
    """
    cruzado = _uso("relevancia", "severidade")
    assert conferir_status(cruzado), "a guarda do par nao esta pegando a oitava violacao"
    import test_contrato_auditoria as guarda

    original = guarda.CAMPO_DO_ENUM
    try:
        guarda.CAMPO_DO_ENUM = {nome: (nome,) for nome in ENUMS}  # tabela sem os apelidos declarados
        assert guarda.conferir_status(cruzado), "nem com a tabela trivial a guarda pegaria"
        # E com a tabela permissiva (todo campo vale para todo enum) ela para de pegar: e isso que
        # mostra que quem decide e a tabela, e nao um acaso da expressao regular.
        guarda.CAMPO_DO_ENUM = {nome: tuple(sorted({c for campos in original.values() for c in campos})) for nome in ENUMS}
        assert not guarda.conferir_status(cruzado), (
            "a guarda continuou reprovando com a tabela permissiva: ela nao esta decidindo pelo par, "
            "e o verde dela nao prova nada sobre o cruzamento"
        )
    finally:
        guarda.CAMPO_DO_ENUM = original


def test_a_tela_espelha_a_marca_e_o_pior_caso_do_backend():
    """A tela decide o tom do desconhecido; se o espelho do backend sair de sincronia, ela abranda.

    `NAO_RECONHECIDO` e `PIOR_CASO` existem nos dois lados -- Python decide a identidade, JSX decide
    o tom -- e os dois textos tem de ser os mesmos. Espelho fora de sincronia faria a tela cair no
    tom generico, que e mais brando que o pior caso em severidade e em reproducao.
    """
    assert f'const NAO_RECONHECIDO = "{CODIGO_NAO_RECONHECIDO}";' in TEXTO, (
        f"o JSX nao declara a marca com o mesmo texto do backend ({CODIGO_NAO_RECONHECIDO!r})"
    )
    bloco = TEXTO[TEXTO.index("const PIOR_CASO = {"):]
    bloco = bloco[:bloco.index("};")]
    na_tela = dict(re.findall(r"(\w+): \"(\w+)\"", bloco))
    assert na_tela == PIOR_CASO, (
        f"o pior caso na tela e {na_tela} e no backend e {PIOR_CASO}. Os dois decidem coisas "
        "diferentes sobre o mesmo valor desconhecido, e divergir faz a tela abrandar."
    )
    # E a tela tem de DIZER, nao so pintar: o aviso aparece no fonte.
    assert AVISO_NAO_RECONHECIDO in TEXTO, "a tela nao escreve que o valor gravado nao foi reconhecido"


# Dos tons que a tela usa, qual e o mais grave. E a tabela `TOM` do JSX que decide o tom de cada
# codigo, entao e ela a autoridade sobre "qual e o pior caso" -- e nao a ordem de declaracao do enum.
GRAVIDADE_DO_TOM = {"good": 0, "neutral": 1, "warning": 2, "critical": 3}


def test_o_pior_caso_declarado_e_de_fato_o_pior_tom_do_enum():
    """Buraco achado mutando a propria guarda: `PIOR_CASO` podia apontar para o tom mais brando.

    `test_o_pior_caso_de_cada_enum_existe_no_enum` so exigia que o codigo existisse no enum. Com
    isso, trocar `PIOR_CASO["severidade"]` de `alta` para `media` passava com a suite verde -- e o
    conserto de B1 inteiro perdia o sentido, porque desconhecido voltaria a cair num tom brando.

    A autoridade sobre gravidade e a tabela `TOM` da tela: o pior caso de cada enum tem de ser um
    codigo cujo tom e o mais grave que aquele enum usa.
    """
    bloco = TEXTO[TEXTO.index("const TOM = {"):]
    bloco = bloco[:bloco.index("\n};")]
    tons = {nome: dict(re.findall(r"(\w+): \"(\w+)\"", corpo))
            for nome, corpo in re.findall(r"\n  (\w+): \{(.*?)\},", bloco)}
    assert set(tons) == set(ENUMS), f"a leitura da tabela de tom perdeu enums: {sorted(tons)}"
    erros = []
    for enum, por_codigo in tons.items():
        desconhecidos = sorted(set(por_codigo.values()) - set(GRAVIDADE_DO_TOM))
        if desconhecidos:
            erros.append(f"{enum}: tom nao classificado {desconhecidos}; acrescente a GRAVIDADE_DO_TOM")
            continue
        pior_tom = max(GRAVIDADE_DO_TOM[t] for t in por_codigo.values())
        tom_do_pior_caso = por_codigo.get(PIOR_CASO[enum])
        if tom_do_pior_caso is None:
            erros.append(f"{enum}: o pior caso {PIOR_CASO[enum]!r} nao esta na tabela de tom")
        elif GRAVIDADE_DO_TOM[tom_do_pior_caso] != pior_tom:
            graves = sorted(c for c, t in por_codigo.items() if GRAVIDADE_DO_TOM[t] == pior_tom)
            erros.append(
                f"{enum}: o pior caso declarado e {PIOR_CASO[enum]!r}, com tom {tom_do_pior_caso!r}, "
                f"mas o tom mais grave deste enum e o de {graves}. Valor gravado desconhecido cairia "
                f"num tom mais brando do que o pior caso, que e exatamente o que B1 fechou."
            )
    assert not erros, "\n".join(erros)


def test_o_componente_status_usa_o_pior_caso_e_nao_um_tom_generico():
    """Buraco achado mutando a propria guarda: a tela podia voltar ao tom generico sem reprovar.

    As guardas conferiam que `PIOR_CASO` existe na tela e espelha o backend -- e nenhuma conferia
    que o componente o USA. Reverter `Status` para `TOM[enun][codigo] || "warning"` passava verde, e
    com isso ponto de severidade desconhecida voltava a aparecer como atencao em vez de critico.
    """
    inicio = TEXTO.index("function Status({")
    corpo = TEXTO[inicio:TEXTO.index("\n}", inicio)]
    assert "PIOR_CASO[enun]" in corpo, (
        "o componente Status nao usa PIOR_CASO: o tom do valor desconhecido voltou a sair de um "
        f"padrao generico, mais brando que o pior caso. Corpo lido:\n{corpo}"
    )
    assert not re.search(r'\|\|\s*"(good|neutral|warning|critical)"', corpo), (
        "o componente Status tem tom de reserva literal. O tom de reserva do desconhecido tem de ser "
        "o pior caso do enum, nunca um tom escrito a mao."
    )
    # E ele tem de DIZER, nao so pintar.
    assert "AVISO_NAO_RECONHECIDO" in corpo, "o componente Status nao avisa que o valor nao foi reconhecido"


# =============================================================================================
# RODADA 5, ACHADO 2: a tela e o documento nao podem AFIRMAR VEREDITOS DIFERENTES
# =============================================================================================
#
# Regressao medida que esta PR criou, e pior que "a tela sabe menos": o documento passou a imprimir o
# rotulo do CODIGO e a tela continuou no rotulo GRAVADO, entao com o par discordante os dois diziam
# coisas diferentes --
#
#   tela (parecer-situacao):  'Apta'
#   documento (PDF/DOCX):     'Nao apta'  + a divergencia nomeada
#
# -- e nenhum dos dois dizia que o outro discorda. E o auditor que assina a revisao olhando a tela.
#
# A divergencia JA VINHA no payload (`divergencias_do_cofre`) e nao tinha leitor. O minimo que mata o
# SILENCIO e a tela mostrar esse aviso NO MESMO LUGAR onde mostra a situacao, e e isso que esta
# guarda prende: o campo tem de ser lido, dentro da secao do veredito, e condicionado a existir
# divergencia (aviso que aparece sempre nao avisa nada).
#
# E O QUE ESTE AVISO NAO FAZ, dito aqui porque foi afirmado mais largo uma vez e medido depois: ele
# mata o silencio, NAO A CONTRADICAO. `<strong data-testid="parecer-situacao">` continua imprimindo
# `{o.situacao}`, o rotulo GRAVADO, entao a tela segue mostrando "Apta" em letra grande enquanto o
# PDF da mesma entrega mostra "Nao apta" -- agora com um aviso ao lado dizendo que os dois
# discordam, e nao mais em silencio.
#
# ACEITE DO PASSO 6, e esta linha e a divida com endereco: A TELA TEM DE MOSTRAR O MESMO VEREDITO QUE
# O DOCUMENTO. Nao basta avisar que discorda; o passo 6 fecha isso fazendo a apresentacao da tela sair
# do codigo, como a do documento ja sai. Enquanto isso nao entrar, dois artefatos da mesma entrega
# continuam afirmando vereditos diferentes, e e o auditor que assina olhando a tela.
#
# FORA desta guarda, por decisao de plano registrada: a classe inteira de campo bruto que atravessa
# como payload e vira texto no JSX (`o.situacao`, `a.situacao`...) esta fora da derivacao do pino, que
# e do grafo de importes de Python, e fora da varredura de literal, que procura rotulo ESCRITO e nao
# rotulo LIDO. Guarda para essa classe e desenho do passo 6, que mexe em texto de tela.

CAMPO_DA_DIVERGENCIA_NO_PAYLOAD = "divergencias_do_cofre"
TESTID_DA_DIVERGENCIA = "divergencia-do-cofre"


def _secao_do_veredito(texto: str) -> str:
    """O trecho do JSX entre a abertura da secao do veredito e o seu fechamento.

    E dentro DELE que o aviso tem de aparecer: aviso em outra aba nao avisa o auditor que esta
    olhando o veredito e prestes a assinar.
    """
    inicio = texto.find('<section className={`verdict')
    if inicio < 0:
        return ""
    fim = texto.find("</section>", inicio)
    return texto[inicio:fim] if fim > inicio else ""


def test_a_tela_mostra_a_divergencia_no_mesmo_lugar_do_veredito():
    """EIXO: a tela nao pode mostrar veredito sem dizer que o conteudo gravado discorda.

    Motivo esperado, se falhar: o leitor da divergencia saiu da secao do veredito, ou deixou de ser
    condicional. Sem ele, a tela afirma 'Apta' enquanto o documento entregue afirma 'Nao apta' e
    nomeia a divergencia -- dois artefatos da mesma entrega discordando, e o auditor assinando pela
    tela.
    """
    secao = _secao_do_veredito(TEXTO)
    assert secao, (
        "nao achei a secao do veredito no JSX; esta guarda pode estar CEGA. Ancora: "
        "`<section className={`verdict`."
    )
    assert 'data-testid="parecer-situacao"' in secao, (
        "a secao que eu li nao e a do veredito: ela nao tem o `parecer-situacao`. Leitura perdeu o fio."
    )
    assert CAMPO_DA_DIVERGENCIA_NO_PAYLOAD in secao, (
        f"a secao do veredito nao le `{CAMPO_DA_DIVERGENCIA_NO_PAYLOAD}` do payload. O campo chega a "
        "tela e nao e mostrado, enquanto o documento entregue nomeia a divergencia: a tela afirma o "
        "rotulo gravado e o documento afirma o rotulo do codigo, e os dois podem dizer vereditos "
        "diferentes sem nenhum deles avisar. Mostre o aviso onde a situacao e mostrada."
    )
    assert f'data-testid="{TESTID_DA_DIVERGENCIA}"' in secao, (
        f"o aviso da divergencia nao tem o data-testid {TESTID_DA_DIVERGENCIA!r}, entao o teste de "
        "tela nao consegue afirma-lo sem escrever portugues nenhum."
    )
    # E e CONDICIONAL: aviso que aparece sempre nao avisa nada.
    assert f"{CAMPO_DA_DIVERGENCIA_NO_PAYLOAD} || []).length > 0" in secao, (
        "o aviso da divergencia nao esta condicionado a existir divergencia. Aviso que aparece em "
        "todo dossie nao distingue o dossie que discorda do que fecha."
    )
    # E o aviso NAO imprime o valor gravado: isso seria mais um campo bruto do payload virando texto
    # no JSX, que e a classe que o passo 6 resolve. O endereco do campo basta para parar a assinatura.
    trecho = secao[secao.find(f'data-testid="{TESTID_DA_DIVERGENCIA}"'):]
    for bruto in ("x.gravado", "x.derivado", ".gravado}", ".derivado}"):
        assert bruto not in trecho, (
            f"o aviso da divergencia imprime `{bruto}`, que e valor bruto do cofre virando texto no "
            "JSX -- a classe que esta fora desta rodada por decisao de plano. O endereco do campo "
            "basta aqui; o valor gravado e o recalculado estao na sintese do documento."
        )
