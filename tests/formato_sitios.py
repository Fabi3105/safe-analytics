"""Os sitios que chamam o modulo de formato, DERIVADOS do fonte com `ast`.

POR QUE DERIVADO E NAO ESCRITO A MAO. Esta e a quinta rodada da serie em que lista escrita a mao
apareceu apresentada como enumeracao completa, e e a terceira vez que ela estava errada: a lista do
plano do passo 5 nomeava sete auxiliares e tres linhas de `nivel.py`, e o repositorio tinha mais
quatro modulos formatando numero em linha. Uma lista a mao de "onde o formato e chamado" repetiria o
defeito um nivel acima.

Entao a lista sai do PROPRIO FONTE: `sitios_de_formato()` le `src/safe_analytics/*.py` com `ast`,
acha toda chamada `formato.<funcao>(...)` e devolve o arquivo, a linha, a funcao e a FORMA dos
argumentos de arredondamento (`casas`, `milhar`, `minimo`). O que esta escrito a mao e a TABELA de
formas esperadas, com contagem exata por forma -- e ela e conferida contra o derivado por igualdade,
nos dois sentidos: forma nova reprova, e forma declarada que sumiu reprova tambem.

A FORMA, E NAO A LINHA, E A CHAVE. Linha muda quando alguem escreve um comentario acima; a forma
("este sitio formata com duas casas, sem milhar, sem tirar zero") e o que importa para a pergunta que
o plano levantou -- `perguntas._num` tem padrao de 2 casas e `negocio._num` tem 0, e unificar errado
muda numero no relatorio.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

RAIZ = Path(__file__).resolve().parents[1]
PASTA = RAIZ / "src" / "safe_analytics"
MODULO = "formato"
FUNCOES = ("numero", "inteiro", "percentual", "data", "data_hora", "dialeto_csv")

# Os seis nomes que as duas implementacoes tem de exportar, iguais. Conferido nos dois lados.
#
# ELE E UM PISO, E NAO A SUPERFICIE INTEIRA, e a diferenca foi o achado da auditoria da PR do ano: a
# testemunha que comparava SO este conjunto, e por SUBCONJUNTO, nao alcancava nada fora das seis
# funcoes. Medido por mutacao: tirar `NUNCA` ou `agrupamento` do lado JavaScript deixava os cinco
# modulos que leem `formato.js` VERDES. O nome da testemunha prometia "a mesma API" e o que ela media
# eram seis nomes de uma API que ja tinha treze.
#
# `FUNCOES` continua com SEIS de proposito: ele e tambem o filtro da varredura de SITIO DE FORMATACAO
# por `ast`, e `convencao`/`agrupamento` nao formatam numero nenhum -- inclui-las ali faria a varredura
# contar chamada que nao escreve texto. Entao a superficie completa mora em `SUPERFICIE_COMPARTILHADA`,
# abaixo, e `API` e conferido como SUBCONJUNTO dela: duas listas que discordam deixariam uma das duas
# sem dono.
API = frozenset(FUNCOES)

# ------------------------------------------------------------------------------------------------
# A SUPERFICIE QUE OS DOIS RUNTIMES COMPARTILHAM, nome por nome e COM O TIPO DE CADA UM.
#
# Nao e so nome: `NUNCA` e `MILHAR` sao CONSTANTES, e uma comparacao que so olhasse nomes de funcao
# seria cega a elas -- que e exatamente o furo medido. O tipo entra na tabela para que uma constante
# virando funcao (ou o contrario) num dos lados reprove.
#
# `VALOR` diz se o conteudo tambem e comparado entre os runtimes. Para funcao nao faz sentido; para
# constante faz, e e o que impede `NUNCA` de valer `"nunca"` de um lado e outra coisa do outro.
FUNCAO = "funcao"
CONSTANTE = "constante"

SUPERFICIE_COMPARTILHADA = {
    # As seis de `FUNCOES`, que formatam.
    "numero": FUNCAO, "inteiro": FUNCAO, "percentual": FUNCAO,
    "data": FUNCAO, "data_hora": FUNCAO, "dialeto_csv": FUNCAO,
    # O setimo nome, que nasceu no passo 7 nos dois runtimes.
    "carimbo_utc": FUNCAO,
    # A leitura da convencao, que estoura em idioma desconhecido nos dois lados.
    "convencao": FUNCAO,
    # A PORTA DO AGRUPAMENTO, que nasceu na PR do ano nos dois runtimes.
    "agrupamento": FUNCAO,
    # E as constantes.
    "IDIOMA_PADRAO": CONSTANTE,
    "CONVENCOES": CONSTANTE,
    "NUNCA": CONSTANTE,
    "MILHAR": CONSTANTE,
}

# O QUE EXISTE DE UM LADO SO, declarado com motivo -- a particao de cada runtime e TOTAL contra
# `SUPERFICIE_COMPARTILHADA` mais esta tabela, entao nome novo num dos lados obriga uma decisao em vez
# de entrar calado.
# Os tres estados de `milhar`, escritos AQUI e nao derivados de `formato.MILHAR`: uma tabela derivada
# do proprio valor que ela mede nao mede nada. `tests/test_formato.py` confere os DOIS runtimes contra
# esta lista, e nao um contra o outro.
MILHAR_ESPERADO = [True, False, "nunca"]

SO_NUM_RUNTIME = {
    "Convencao": "a `NamedTuple` da convencao. Do lado JavaScript a convencao e objeto simples, e nao "
                 "ha tipo nominal para exportar; a forma dela e comparada por VALOR em `CONVENCOES`.",
    "DialetoCsv": "a `NamedTuple` do dialeto de CSV, pelo mesmo motivo: do outro lado `dialeto_csv` "
                  "devolve objeto simples.",
    "confere_milhar": "a recusa de `milhar` fora dos tres estados como FONTE SEPARADA. Ela existe em "
                      "Python porque ha um segundo chamador -- a gravacao de especificacao no cofre, "
                      "que recusa antes de gravar e nao tem convencao de idioma na mao. A tela nao "
                      "grava especificacao nenhuma, entao la a recusa mora dentro de `agrupamento`, "
                      "que e o unico caminho que ela tem. Assimetria declarada, nao esquecimento.",
}


class Sitio(NamedTuple):
    """Uma chamada ao modulo de formato, como ela esta escrita no fonte."""

    arquivo: str
    linha: int
    funcao: str
    casas: str      # o argumento de casas como texto, ou "-" quando a funcao nao tem
    milhar: str     # "sim", "nao" ou "-"
    minimo: str     # o valor, ou "-" quando nao foi passado
    dono: str       # a funcao que contem a chamada, ou "-" no corpo do modulo

    @property
    def forma(self) -> tuple[str, str, str, str, str, str]:
        """A chave do sitio: arquivo, funcao que envolve e forma de arredondamento, SEM a linha."""
        return (self.arquivo, self.dono, self.funcao, self.casas, self.milhar, self.minimo)


def _texto_do_argumento(no: ast.AST) -> str:
    """O argumento como texto curto e estavel. Constante vira o valor; o resto vira a expressao."""
    if isinstance(no, ast.Constant):
        return str(no.value)
    return ast.unparse(no)


def _padrao_do_dono(dono: ast.FunctionDef | None, nome: str) -> str | None:
    """O valor padrao do parametro `nome` da funcao que contem a chamada, se houver.

    E ISTO que responde a pergunta do plano. `perguntas._num` e `negocio._num` tem o mesmo corpo e
    repassam `digits` para o formato; o que os diferencia e o PADRAO -- 2 num, 0 no outro --, e
    unificar os dois mudaria numero no relatorio. Com so o nome do argumento, os dois sitios teriam a
    mesma forma e a tabela nao veria a diferenca.
    """
    if dono is None:
        return None
    argumentos = [*dono.args.posonlyargs, *dono.args.args]
    padroes = list(dono.args.defaults)
    sem_padrao = len(argumentos) - len(padroes)
    for posicao, argumento in enumerate(argumentos):
        if argumento.arg == nome and posicao >= sem_padrao:
            return _texto_do_argumento(padroes[posicao - sem_padrao])
    for argumento, padrao in zip(dono.args.kwonlyargs, dono.args.kw_defaults):
        if argumento.arg == nome and padrao is not None:
            return _texto_do_argumento(padrao)
    return None


def _sitio(arquivo: str, chamada: ast.Call, funcao: str, dono: ast.FunctionDef | None) -> Sitio:
    nome_do_dono = dono.name if dono is not None else "-"
    posicionais = chamada.args
    nomeados = {palavra.arg: palavra.value for palavra in chamada.keywords if palavra.arg}
    if funcao in ("numero", "percentual"):
        if len(posicionais) >= 2:
            alvo = posicionais[1]
        elif "casas" in nomeados:
            alvo = nomeados["casas"]
        else:
            alvo = None
        if alvo is None:
            casas = "2" if funcao == "numero" else "1"  # o padrao da assinatura do formato
        elif isinstance(alvo, ast.Name) and (padrao := _padrao_do_dono(dono, alvo.id)) is not None:
            # Argumento repassado: a forma guarda o nome E o padrao de quem repassa.
            casas = f"{alvo.id}={padrao}"
        else:
            casas = _texto_do_argumento(alvo)
        if "milhar" in nomeados:
            milhar = "sim" if getattr(nomeados["milhar"], "value", None) is True else "nao"
        else:
            milhar = "sim"
        minimo = _texto_do_argumento(nomeados["minimo"]) if "minimo" in nomeados else "-"
        return Sitio(arquivo, chamada.lineno, funcao, casas, milhar, minimo, nome_do_dono)
    return Sitio(arquivo, chamada.lineno, funcao, "-", "-", "-", nome_do_dono)


def _donos(arvore: ast.AST) -> dict[int, ast.FunctionDef]:
    """Para cada no, a funcao mais interna que o contem. Uma passada so, pelo pai de cada no.

    A primeira versao disto percorria a arvore inteira por no, para descobrir se o no estava dentro de
    alguma funcao -- quadratico, e travou num modulo de duas mil linhas. Agora e uma passada.
    """
    dono: dict[int, ast.FunctionDef] = {}
    pilha: list[tuple[ast.AST, ast.FunctionDef | None]] = [(arvore, None)]
    while pilha:
        no, atual = pilha.pop()
        if atual is not None:
            dono[id(no)] = atual
        proximo = no if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) else atual
        for filho in ast.iter_child_nodes(no):
            pilha.append((filho, proximo))
    return dono


def sitios_de_formato(pasta: Path = PASTA) -> list[Sitio]:
    """Toda chamada `formato.<funcao>(...)` do pacote, em ordem estavel.

    Le o proprio `formato.py` tambem: la as chamadas sao internas (`percentual` chama `numero`, sem o
    prefixo do modulo, entao nao aparecem), e o teste que confere a tabela separa por arquivo.
    """
    achados: list[Sitio] = []
    for caminho in sorted(pasta.glob("*.py")):
        arquivo = caminho.relative_to(RAIZ).as_posix()
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=str(caminho))
        dono = _donos(arvore)
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call) or not isinstance(no.func, ast.Attribute):
                continue
            if no.func.attr not in FUNCOES:
                continue
            pacote = no.func.value
            if not (isinstance(pacote, ast.Name) and pacote.id == MODULO):
                continue
            achados.append(_sitio(arquivo, no, no.func.attr, dono.get(id(no))))
    return sorted(achados, key=lambda s: (s.arquivo, s.linha, s.funcao))


def formas_medidas(pasta: Path = PASTA) -> dict[tuple[str, str, str, str, str, str], int]:
    """As formas e quantas vezes cada uma aparece. A chave nao tem linha, de proposito."""
    contagem: dict[tuple[str, str, str, str, str, str], int] = {}
    for sitio in sitios_de_formato(pasta):
        contagem[sitio.forma] = contagem.get(sitio.forma, 0) + 1
    return contagem


# ------------------------------------------------------------------------------------------------
# A TABELA DE CASAS DECIMAIS POR SITIO, PINADA.
#
# Derivada acima e DECLARADA aqui, conferida por igualdade nos DOIS sentidos. Sem este pino, a tabela
# era medida e nunca comparada com nada -- e foi exatamente isso que a mutacao do eixo 04 mostrou:
# trocar o padrao de `perguntas._num` de 2 para 0 passava pela suite INTEIRA sem nada ficar vermelho.
# Inventario medido sem igualdade em alguma das suas dimensoes e o defeito que esta serie existe para
# fechar, e ele estava dentro da propria guarda que o fecha.
#
# Mexer no padrao de casas de uma auxiliar muda uma entrada daqui, e quem mexeu tem de vir decidir se
# a mudanca e intencional -- MESMO quando ela nao muda numero nenhum hoje, que e o caso de
# `perguntas._num`: medido, os 82 sitios que o chamam passam `digits` explicito, entao o padrao dele
# esta morto. Padrao morto que muda em silencio e padrao que volta a ficar vivo em silencio depois.
FORMAS_DECLARADAS = {
    ('src/safe_analytics/acompanhamento.py',
     'build_alerts', 'numero', '1', 'nao', '-'): 1,
    ('src/safe_analytics/acompanhamento.py',
     'number_text', 'numero', 'digits', 'sim', '-'): 1,
    ('src/safe_analytics/audit_checks.py',
     'build_checklist', 'numero', '1', 'nao', '-'): 1,
    ('src/safe_analytics/audit_checks.py',
     'robustness', 'numero', '2', 'nao', '-'): 3,
    ('src/safe_analytics/audit_report.py',
     'build_audit_docx', 'data_hora', '-', '-', '-'): 1,
    ('src/safe_analytics/audit_report.py',
     'build_audit_pdf', 'data_hora', '-', '-', '-'): 1,
    ('src/safe_analytics/audit_report.py',
     'num', 'inteiro', '-', '-', '-'): 1,
    ('src/safe_analytics/audit_report.py',
     'num', 'numero', 'digits=2', 'sim', '-'): 1,
    ('src/safe_analytics/capacidade.py',
     '_br', 'numero', '1', 'nao', '-'): 1,
    ('src/safe_analytics/cleaning.py',
     '_csv_query', 'dialeto_csv', '-', '-', '-'): 1,
    ('src/safe_analytics/cleaning.py',
     '_to_csv', 'dialeto_csv', '-', '-', '-'): 1,
    ('src/safe_analytics/cleaning.py',
     'export_clean', 'dialeto_csv', '-', '-', '-'): 1,
    # `evidence.py` SAIU desta tabela na E3a (mecanismo do dossie), e a ausencia e o fato: os sete
    # sitios que estavam aqui -- dois `inteiro` de `_result`, dois de `_relevance_of_analysis` (um
    # `inteiro` e um `numero`), um `percentual` do criterio de cobertura, dois `percentual` de
    # `fitness` e o `_br` do modulo -- escreviam o numero DENTRO da frase gravada no dossie. Todos
    # viraram ESPECIFICACAO (`mensagens.numero`/`mensagens.percentual`), que e outra familia e tem
    # inventario proprio em `tests/test_formato_unico.py`. `_br` saiu junto: ele ficou sem uma
    # chamada, e forma sem consumidor e porta de tras -- ela escreve numero com a convencao de quem
    # chama, que e exatamente o que a especificacao existe para impedir.
    ('src/safe_analytics/exportacao.py',
     '_readme', 'data_hora', '-', '-', '-'): 1,
    # A E2b: a contagem de medidas do LEIA-ME passou a sair por `formato`. Ate `b7b0df1` ela era
    # `f"Medidas incluidas: {len(measures)}."` -- numero escrito pelo `str()` do Python, que nao tem
    # convencao de idioma nenhuma. Em portugues as duas formas escrevem o MESMO texto (o conjunto de
    # medidas e fechado: nove no maximo, e nenhuma convencao agrupa um digito), entao o LEIA-ME sai
    # byte a byte igual; o que muda e que o numero deixou de ser divida -- com `str()` ele entraria no
    # furo de `tests/test_catalogo_do_resumo.py::ARGUMENTOS_VIVOS_COM_STR`, e com `milhar=False` a
    # convencao do idioma fica com a ultima palavra, que e o conserto e nao a divida.
    ('src/safe_analytics/exportacao.py',
     '_readme', 'numero', '0', 'nao', '-'): 1,
    ('src/safe_analytics/exportacao.py',
     'powerbi_package', 'dialeto_csv', '-', '-', '-'): 1,
    ('src/safe_analytics/ficha.py',
     'multiplicity_note', 'numero', '1', 'nao', '-'): 1,
    ('src/safe_analytics/insights.py',
     '_num', 'numero', 'digits=0', 'sim', '-'): 1,
    ('src/safe_analytics/insights.py',
     '_pct', 'percentual', '1', 'sim', '-'): 1,
    ('src/safe_analytics/joins.py',
     'preview_join', 'percentual', '1', 'nao', '-'): 1,
    ('src/safe_analytics/jornada.py',
     'sql_bundle', 'data_hora', '-', '-', '-'): 1,
    # O SITIO NOVO DO PASSO 6, e o unico: o `#` de um ramo de plural do catalogo de mensagens sai por
    # `formato.inteiro`. Ele e a resposta a pergunta "o catalogo formata numero?" -- nao formata: o
    # unico numero que ele escreve por conta propria e a contagem de um plural, e ela sai pelo modulo
    # de formato, como qualquer outra. `{x, number}` e `{x, date}` sao REJEITADOS pelo parser.
    ('src/safe_analytics/mensagens.py',
     '_render', 'inteiro', '-', '-', '-'): 1,
    # OS DOIS SITIOS NOVOS DO PASSO 7, e eles sao a MUDANCA DE CAMADA. Ate `81b789b`, `negocio._num`
    # e `negocio._pct` formatavam o numero NA GRAVACAO, sem idioma, e a string pronta ia para o cofre;
    # agora o cofre guarda a especificacao e quem escreve o numero e `mensagens._render_numero`, NA
    # LEITURA, com o idioma da analise. As duas entradas de `negocio` sairam daqui e estas entraram --
    # a tabela mostra a migracao, em vez de so o resultado dela.
    #
    # A COLUNA `milhar` DIZ `nao` E ISSO E LIMITE DO INSTRUMENTO, nao do sitio: o valor vem da
    # ESPECIFICACAO (`spec.get("milhar", True)`), e `_sitio` so sabe ler literal -- argumento que nao
    # e `True` escrito vira `nao`. O mesmo vale por `minimo`, que aparece como o nome da variavel. O
    # comportamento que a coluna nao consegue descrever tem prova PROPRIA, por valor, em
    # `tests/test_catalogo_do_resumo.py::test_a_especificacao_de_numero_honra_casas_milhar_e_minimo`.
    ('src/safe_analytics/mensagens.py',
     '_render_numero', 'numero', 'casas', 'nao', 'minimo'): 1,
    ('src/safe_analytics/mensagens.py',
     '_render_numero', 'percentual', 'casas', 'nao', 'minimo'): 1,
    # E `negocio._num_texto`, que e a OUTRA METADE da mesma migracao: os dois sitios deste modulo que
    # escrevem TEXTO GRAVADO e nao passam por mensagem nenhuma -- o sufixo do painel de nota (classe
    # (v) do pseudo-idioma) e o aviso de papel (`avisos_papeis`) -- continuam precisando de texto em
    # portugues. Sao duas auxiliares e nao uma com dois comportamentos: uma `_num` que devolvesse
    # texto ou especificacao conforme o chamador seria a porta de tras desta PR. A forma e a mesma que
    # `negocio._num` tinha (`digits=0`, com agrupamento), e o caso de equivalencia foi junto.
    ('src/safe_analytics/negocio.py',
     '_num_texto', 'numero', 'digits=0', 'sim', '-'): 1,
    ('src/safe_analytics/nivel.py',
     'preview_level', 'percentual', '1', 'nao', '-'): 1,
    ('src/safe_analytics/perguntas.py',
     '_num', 'numero', 'digits=2', 'sim', '-'): 1,
    ('src/safe_analytics/report.py',
     '_change_cell', 'numero', '1', 'nao', '-'): 1,
    ('src/safe_analytics/report.py',
     '_compact', 'numero', '1', 'nao', '0'): 1,
    ('src/safe_analytics/report.py',
     '_compact', 'numero', '2', 'nao', '0'): 1,
    ('src/safe_analytics/report.py',
     '_credit_lines', 'data_hora', '-', '-', '-'): 1,
    ('src/safe_analytics/report.py',
     '_evidence_line', 'numero', '3', 'nao', '-'): 2,
    ('src/safe_analytics/report.py',
     '_fmt', 'inteiro', '-', '-', '-'): 1,
    ('src/safe_analytics/report.py',
     '_fmt', 'numero', '2', 'sim', '-'): 1,
    ('src/safe_analytics/report.py',
     '_quality_rows', 'percentual', '1', 'nao', '-'): 1,
    ('src/safe_analytics/report.py',
     'fatia_da_rosca', 'numero', '1', 'nao', '-'): 1,
}


# ------------------------------------------------------------------------------------------------
# OS SITIOS QUE NENHUMA LISTA A MAO NOMEOU, registrados como DADO e nao como prosa.
#
# O plano do passo 5 nomeou sete auxiliares e tres linhas de `nivel.py`. A revisao do plano
# acrescentou quatro modulos. Os sitios abaixo nao estavam em NENHUMA das duas listas: quem os achou
# foi a derivacao por `ast`, e e por isso que o aceite deixou de ser lista.
#
# Ficam aqui, e nao num paragrafo, porque paragrafo nao reprova. O teste
# `test_os_sitios_que_nenhuma_lista_nomeou_continuam_no_inventario` exige que cada um continue
# presente na tabela pinada: se alguem apagar um deles, renomear a funcao que o contem ou mover a
# chamada, o registro fica vermelho em vez de virar nota historica errada.
#
# A lista NAO e a prova de completude -- a prova e a varredura de `tests/test_formato_unico.py` com
# a particao total. Esta lista e a memoria de QUEM achou o que, para a proxima pessoa olhar para a
# asercao de completude antes de olhar para o resto.
ACHADOS_PELA_DERIVACAO = {
    ("src/safe_analytics/joins.py", "preview_join"):
        "aviso de cobertura do cruzamento: formatava o percentual em linha, fora de qualquer auxiliar",
    ("src/safe_analytics/nivel.py", "preview_level"):
        "aviso do campo comum no cruzamento por nivel: mesma forma em linha, no modulo que o plano "
        "citou so pelas tres linhas de `_comma`",
    # As OITO linhas de `report.py` alem do auxiliar `_fmt`, que era o unico que as listas nomearam.
    # Medidas em 27d43df: 144, 180, 181, 539, 598, 614, 698 e 700.
    ("src/safe_analytics/report.py", "_change_cell"): "variacao em p.p. ou %: linha 144 em 27d43df",
    ("src/safe_analytics/report.py", "_compact"): "numero compacto do eixo e do texto: linhas 180 e 181",
    ("src/safe_analytics/report.py", "fatia_da_rosca"): "percentual dentro da fatia da rosca: linha 539",
    ("src/safe_analytics/report.py", "_quality_rows"): "taxa de nulos da tabela de qualidade: linha 598",
    ("src/safe_analytics/report.py", "_credit_lines"): "data de emissao do relatorio: linha 614",
    ("src/safe_analytics/report.py", "_evidence_line"): "valor-p e tamanho de efeito: linhas 698 e 700",
}
