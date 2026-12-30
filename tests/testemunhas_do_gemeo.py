"""AS TESTEMUNHAS QUE MANTEM OS DOIS LADOS IGUAIS, descobertas por VARREDURA da propria suite.

POR QUE ESTE MODULO EXISTE. A gaveta CATALOGO do inventario aceita tres entradas: o literal E chave,
o literal COINCIDE com um valor, ou ele comeca por um prefixo de chave citada. A segunda e a que
mente por conta propria -- um literal ESCRITO A MAO, que nao le o catalogo em lugar nenhum, entra na
gaveta so porque o seu valor coincide com um texto que o catalogo tambem tem, e sair da gaveta FORA
ABSOLVE a divida de traducao da superficie onde ele vive. Medido em `26cc72a`, sao 674 literais, e
569 deles em arquivo COM pino de superficie.

MAS ESTREITAR A REGRA SERIA ERRADO, e isso tambem esta medido: ha gemeo DELIBERADAMENTE congelado no
produto. `rotulos_auditoria.py` tem 60 literais na gaveta por coincidencia de valor, e ali a
coincidencia E a classificacao certa, porque
`test_catalogo_do_resumo.py::test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria`
existe para manter os dois lados iguais DE PROPOSITO. Estreitar transformaria 60 acertos em 60 falsos
positivos. Entao o que muda nao e o criterio de ENTRADA na gaveta: e a gaveta passar a DIZER de que
lado cada literal esta.

E O LADO SE DESCOBRE POR VARREDURA, NUNCA POR LISTA. "Lista a mao apresentada como enumeracao
completa" e a classe de defeito mais repetida desta serie -- a tabela do cofre, `CAMPOS_DE_IDENTIDADE`,
`SUFIXOS_LIDOS`, `FURO_DECLARADO` e, no passo 7, o alcance do oraculo. Uma lista de "arquivos cujo
gemeo e congelado" escrita aqui seria a sexta. Entao este modulo LE A SUITE com `ast`, acha as
testemunhas e, DELAS, deriva os sitios. Arquivo de teste novo entra sozinho; testemunha que some leva
junto os sitios dela, e a particao reprova nomeando o arquivo e o literal que ficaram sem lado.

AS DUAS FORMAS DE TESTEMUNHA, e as duas foram MEDIDAS nesta arvore -- nenhuma foi prevista:

  IGUALDADE COM O CATALOGO. A testemunha compara um lado que vem do catalogo com um lado que vem de um
  objeto nomeado de um modulo do produto. E a forma de
  `test_os_rotulos_de_enum_do_catalogo_sao_exatamente_os_de_rotulos_auditoria` (`enum.*` contra
  `rotulos_auditoria.ENUMS`), de `test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo`
  (`rotulos.PHRASES` e `rotulos.PORTUGUESE`) e de
  `test_cada_legenda_de_painel_congelada_bate_com_a_chave_do_catalogo`, que percorre uma TABELA de
  pares `(modulo, constante, chave)` e chega ao objeto por `getattr`. A tabela e por onde o par chega,
  e por isso a varredura segue o par por LINHA da tabela: sem isso, cinco modulos e dez constantes
  dariam cinquenta sitios, dos quais quarenta nao existem.

  IGUALDADE COM O LADO ANTIGO ANCORADO. A testemunha compara o que o pacote da ANCORA produz com o que
  a arvore de hoje produz, sobre a mesma cena sintetica. O lado antigo e o literal ESCRITO A MAO
  naquele commit; o lado de hoje sai RENDERIZADO do catalogo. Igualdade entre os dois e, literalmente,
  "os dois lados iguais" -- e e a forma de
  `test_frases_do_dossie.py::test_os_nomes_de_evento_da_trilha_saem_identicos_a_ancora`, que prende os
  31 nomes de evento de `audit.EVENT_NAMES` contra `d5180c8`. Sem esta segunda forma, 37 literais
  ficariam sem lado -- e eles sao gemeo congelado com testemunha, nao homonimo.

O QUE ESTE MODULO NAO AFIRMA: que a testemunha que ele acha seja a UNICA, nem que ela seja a melhor.
Ele acha testemunha, nomeia uma delas por sitio (em ordem, para o nome nao depender da ordem do disco)
e deixa o resto para quem ler o pino. O que ele garante e o que a particao precisa: sitio com
testemunha tem lado `gemeo congelado`; sitio sem testemunha e sem leitura de catalogo tem lado
`homonimo`, que CONTINUA CONTADO COMO DIVIDA; e sitio que nao cai em nenhum dos dois REPROVA nomeando
o arquivo e o literal, nunca escolhendo um lado por omissao.
"""

from __future__ import annotations

import ast
import importlib
from functools import lru_cache
from pathlib import Path
from types import FunctionType

PASTA_DOS_TESTES = Path(__file__).resolve().parent
RAIZ = PASTA_DOS_TESTES.parent
PACOTE = RAIZ / "src" / "safe_analytics"

# As marcas que a varredura propaga. Elas sao prefixo de string de proposito: a marca viaja em
# conjunto, e um `NamedTuple` aqui so trocaria legibilidade por cerimonia.
CATALOGO = "@catalogo"
ANCORA = "@ancora"
MOD = "mod:"        # o objeto-modulo de um modulo do produto
SITIO = "sitio:"    # um objeto NOMEADO de um modulo do produto: `sitio:<arquivo>|<nome>`
STEM = "stem:"      # um TEXTO que nomeia um modulo do produto
NOME = "nome:"      # um TEXTO que pode nomear um objeto de modulo

# De onde o catalogo entra num modulo de teste. `mensagens` e o LEITOR do catalogo do produto, e nao
# um modulo com texto proprio: quem o importa esta pegando o catalogo, nao prosa.
MODULO_DO_CATALOGO = "mensagens"

# De onde o LADO ANTIGO entra. O pacote da ancora e montado dos blobs do sha de nascimento por
# `tests/ancora_do_dossie.py` -- veja a docstring dele.
MODULOS_DE_ANCORA = ("ancora_do_dossie",)

# As chamadas que devolvem um modulo a partir do NOME dele, em texto.
CHAMADAS_DE_IMPORT = ("import_module", "__import__")

PREFIXO_DE_TESTE = "test"


def _fila(marca: str) -> str:
    """A LINHA da tabela de onde a marca veio, ou vazio. E ela que impede o produto cartesiano."""
    return "#" + marca.rsplit("#", 1)[1] if "#" in marca else ""


def _sem_fila(marca: str) -> str:
    return marca.rsplit("#", 1)[0] if "#" in marca else marca


@lru_cache(maxsize=1)
def modulos_do_produto() -> frozenset[str]:
    """Os modulos do pacote, DERIVADOS do disco -- a mesma derivacao do inventario, e nenhuma lista."""
    return frozenset(p.relative_to(PACOTE).as_posix() for p in PACOTE.rglob("*.py"))


@lru_cache(maxsize=1)
def _por_nome_curto() -> dict[str, str]:
    """`negocio` -> `negocio.py`, so para os modulos que estao na raiz do pacote."""
    return {nome[:-3]: nome for nome in modulos_do_produto() if "/" not in nome}


def _marcas_de_texto(valor: str, fila: str) -> set[str]:
    """O que um TEXTO pode nomear: um modulo do produto, e sempre um objeto de modulo."""
    marcas = {f"{NOME}{valor}{fila}"}
    curto = valor.rsplit(".", 1)[-1] if valor.startswith("safe_analytics") else valor
    arquivo = _por_nome_curto().get(curto)
    if arquivo is not None:
        marcas.add(f"{STEM}{arquivo}{fila}")
    return marcas


class Varredura:
    """A leitura de UM modulo de teste: o que cada nome dele carrega.

    NAO E INTERPRETADOR, e a diferenca importa para quem for conferir: ela nao executa nada e nao
    resolve condicional nem ordem. Ela propaga MARCA por atribuicao, por laco e por compreensao, e e
    deliberadamente conservadora -- marca a mais vira sitio a mais, e sitio a mais que nao existe no
    modulo do produto cai fora na hora de resolver o objeto.
    """

    def __init__(self, arvore: ast.Module) -> None:
        self.env: dict[str, set[str]] = {}
        self.tabelas: dict[str, list[set[str]]] = {}
        self.retornos: dict[str, ast.expr] = {}
        self._importacoes(arvore)
        self._tabelas(arvore)
        self._retornos(arvore)

    # -- o que entra pelos imports -------------------------------------------------------------
    def _importacoes(self, arvore: ast.Module) -> None:
        for no in ast.walk(arvore):
            if isinstance(no, ast.ImportFrom) and (no.module or "").split(".")[0] == "safe_analytics":
                partes = (no.module or "").split(".")
                for alias in no.names:
                    alvo = alias.asname or alias.name
                    if len(partes) == 1:
                        if alias.name == MODULO_DO_CATALOGO:
                            self.env[alvo] = {CATALOGO}
                        elif f"{alias.name}.py" in modulos_do_produto():
                            self.env[alvo] = {f"{MOD}{alias.name}.py"}
                    elif partes[1] == MODULO_DO_CATALOGO:
                        self.env[alvo] = {CATALOGO}
                    elif f"{partes[1]}.py" in modulos_do_produto():
                        self.env[alvo] = {f"{SITIO}{partes[1]}.py|{alias.name}"}
            elif isinstance(no, ast.Import):
                for alias in no.names:
                    alvo = alias.asname or alias.name
                    if alias.name.startswith("safe_analytics."):
                        curto = alias.name.split(".", 1)[1]
                        if f"{curto}.py" in modulos_do_produto():
                            self.env[alvo] = {f"{MOD}{curto}.py"}
                    elif alias.name in MODULOS_DE_ANCORA:
                        self.env[alvo] = {ANCORA}
            if isinstance(no, ast.ImportFrom) and (no.module or "") in MODULOS_DE_ANCORA:
                for alias in no.names:
                    self.env[alias.asname or alias.name] = {ANCORA}

    # -- as tabelas de modulo, por POSICAO e por LINHA -----------------------------------------
    def _tabelas(self, arvore: ast.Module) -> None:
        """Tabela de tuplas de mesma largura -> marcas por coluna, com a LINHA presa na marca.

        E a linha que faz `("carteira", "ABC_CAPTION", ...)` chegar junta ao `getattr`: sem ela, cinco
        modulos vezes dez constantes dariam cinquenta sitios e quarenta nao existiriam.
        """
        for no in arvore.body:
            if not (isinstance(no, ast.Assign) and len(no.targets) == 1
                    and isinstance(no.targets[0], ast.Name)
                    and isinstance(no.value, (ast.Tuple, ast.List))):
                continue
            linhas = [e for e in no.value.elts if isinstance(e, (ast.Tuple, ast.List))]
            if not linhas or len({len(e.elts) for e in linhas}) != 1:
                continue
            colunas: list[set[str]] = [set() for _ in range(len(linhas[0].elts))]
            for ordem, linha in enumerate(linhas):
                for coluna, celula in enumerate(linha.elts):
                    if isinstance(celula, ast.Constant) and isinstance(celula.value, str):
                        colunas[coluna] |= _marcas_de_texto(celula.value, f"#{ordem}")
            if any(colunas):
                self.tabelas[no.targets[0].id] = colunas

    # -- os ajudantes do proprio modulo de teste -----------------------------------------------
    def _retornos(self, arvore: ast.Module) -> None:
        """Funcao do modulo de teste -> as expressoes que ela devolve.

        POR QUE ISTO E PRECISO: a grade do dossie chega ao modulo do produto por um ajudante
        (`_modulos(lado)`), que devolve UMA TUPLA de tres modulos -- os de hoje num ramo e os do
        pacote da ANCORA no outro --, e sem seguir o retorno dele o sitio de `audit.EVENT_NAMES` nao
        aparece em teste nenhum.

        OS DOIS RAMOS CONTAM, e a POSICAO na tupla e preservada: `_modulos(lado)[2]` tem de dar o
        TERCEIRO modulo, e nao os tres. Sem a posicao, `velho.EVENT_NAMES` marcaria tambem
        `evidence.py|EVENT_NAMES` e `audit_checks.py|EVENT_NAMES` -- dois sitios que nao existem. Eles
        cairiam na hora de resolver o objeto, mas o nome que existisse nos dois modulos passaria.

        Nao desce um nivel abaixo: ajudante que chama ajudante nao e resolvido, e o sitio que depender
        disso cai no lado que REPROVA, que e onde ele tem de cair.
        """
        for no in ast.walk(arvore):
            if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
                devolvidos = [sub.value for sub in ast.walk(no)
                              if isinstance(sub, ast.Return) and sub.value is not None]
                if devolvidos:
                    self.retornos[no.name] = devolvidos

    def _posicao_do_ajudante(self, no: ast.Subscript, fundo: int) -> set[str] | None:
        """`<ajudante>(...)[i]` -> as marcas da POSICAO `i` das tuplas que ele devolve."""
        if not (isinstance(no.slice, ast.Constant) and isinstance(no.slice.value, int)
                and isinstance(no.value, ast.Call) and isinstance(no.value.func, ast.Name)):
            return None
        devolvidos = self.retornos.get(no.value.func.id)
        if not devolvidos or not all(isinstance(d, ast.Tuple) for d in devolvidos):
            return None
        larguras = {len(d.elts) for d in devolvidos}
        if len(larguras) != 1 or no.slice.value >= larguras.pop():
            return None
        return set().union(*(self.ver(d.elts[no.slice.value], fundo + 1) for d in devolvidos))

    # -- a leitura de uma expressao -------------------------------------------------------------
    def ver(self, no: ast.AST | None, fundo: int = 0) -> set[str]:
        if no is None or fundo > 24:
            return set()
        if isinstance(no, ast.Constant):
            return _marcas_de_texto(no.value, "") if isinstance(no.value, str) else set()
        if isinstance(no, ast.Name):
            return set(self.env.get(no.id, ()))
        if isinstance(no, ast.Attribute):
            achadas: set[str] = set()
            for marca in self.ver(no.value, fundo + 1):
                if marca.startswith(MOD):
                    alvo = _sem_fila(marca)[len(MOD):]
                    achadas.add(f"{SITIO}{alvo}|{no.attr}{_fila(marca)}")
                elif marca in (CATALOGO, ANCORA) or marca.startswith(SITIO):
                    achadas.add(marca)
            return achadas
        if isinstance(no, ast.Subscript):
            posicao = self._posicao_do_ajudante(no, fundo)
            if posicao is not None:
                return posicao
            return {m for m in self.ver(no.value, fundo + 1)
                    if m in (CATALOGO, ANCORA) or m.startswith((SITIO, MOD))}
        if isinstance(no, ast.Call):
            return self._ver_chamada(no, fundo)
        if isinstance(no, (ast.Tuple, ast.List, ast.Set)):
            return set().union(*(self.ver(e, fundo + 1) for e in no.elts)) if no.elts else set()
        if isinstance(no, ast.Dict):
            partes = [self.ver(x, fundo + 1) for x in (*no.keys, *no.values) if x is not None]
            return set().union(*partes) if partes else set()
        if isinstance(no, (ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp)):
            for gerador in no.generators:
                self.ligar(gerador.target, gerador.iter, fundo + 1)
            alvos = [no.key, no.value] if isinstance(no, ast.DictComp) else [no.elt]
            return set().union(*(self.ver(a, fundo + 1) for a in alvos))
        filhos = [self.ver(f, fundo + 1) for f in ast.iter_child_nodes(no) if isinstance(f, ast.expr)]
        return set().union(*filhos) if filhos else set()

    def _ver_chamada(self, no: ast.Call, fundo: int) -> set[str]:
        nome = no.func.id if isinstance(no.func, ast.Name) else getattr(no.func, "attr", "")
        if nome == "getattr" and len(no.args) >= 2:
            modulos = {m for m in self.ver(no.args[0], fundo + 1) if m.startswith(MOD)}
            nomes = {m for m in self.ver(no.args[1], fundo + 1) if m.startswith(NOME)}
            achadas = set()
            for modulo in modulos:
                for alvo in nomes:
                    if not _fila(modulo) or not _fila(alvo) or _fila(modulo) == _fila(alvo):
                        achadas.add(f"{SITIO}{_sem_fila(modulo)[len(MOD):]}"
                                    f"|{_sem_fila(alvo)[len(NOME):]}")
            return achadas
        if nome in CHAMADAS_DE_IMPORT:
            primeiro = no.args[0] if no.args else None
            return {f"{MOD}{_sem_fila(m)[len(STEM):]}{_fila(m)}"
                    for m in self.ver(primeiro, fundo + 1) if m.startswith(STEM)}
        if isinstance(no.func, ast.Name) and no.func.id in self.retornos:
            return set().union(*(self.ver(d, fundo + 1) for d in self.retornos[no.func.id]))
        # O QUE SAI DE UMA CHAMADA QUALQUER vem de DOIS lugares, e os dois contam. De quem e chamado
        # (`mensagens.t(...)` devolve catalogo porque `mensagens` e o catalogo) e do que foi passado
        # (`set(velho.EVENT_NAMES)` devolve o sitio porque o sitio entrou como argumento). Com so o
        # primeiro, `sorted`, `set` e `len` em volta de um lado APAGAM o lado -- medido: era o que
        # escondia a testemunha dos 31 nomes de evento da trilha.
        partes = [self.ver(no.func, fundo + 1)]
        partes += [self.ver(a, fundo + 1) for a in no.args]
        partes += [self.ver(k.value, fundo + 1) for k in no.keywords]
        return {m for m in set().union(*partes)
                if m in (CATALOGO, ANCORA) or m.startswith((SITIO, MOD))}

    # -- as ligacoes ----------------------------------------------------------------------------
    def ligar(self, alvo: ast.AST, valor: ast.expr, fundo: int = 0) -> None:
        if isinstance(alvo, ast.Tuple) and isinstance(valor, ast.Name) and valor.id in self.tabelas:
            colunas = self.tabelas[valor.id]
            if len(colunas) == len(alvo.elts):
                for sub, coluna in zip(alvo.elts, colunas):
                    if isinstance(sub, ast.Name):
                        self.env.setdefault(sub.id, set()).update(coluna)
                return
        # POR POSICAO quando os dois lados sao tupla escrita: `velho, novo = <ancora>, <hoje>` tem de
        # ligar cada nome ao SEU lado. Juntando os dois, `velho` ganharia a marca de hoje e `novo` a da
        # ancora, e a comparacao entre eles pareceria testemunha sendo o mesmo lado duas vezes.
        if isinstance(alvo, ast.Tuple) and isinstance(valor, (ast.Tuple, ast.List)) \
                and len(alvo.elts) == len(valor.elts):
            for sub, parte in zip(alvo.elts, valor.elts):
                if isinstance(sub, ast.Name):
                    self.env.setdefault(sub.id, set()).update(self.ver(parte, fundo))
            return
        marcas = self.ver(valor, fundo)
        alvos = alvo.elts if isinstance(alvo, (ast.Tuple, ast.List)) else [alvo]
        for sub in alvos:
            if isinstance(sub, ast.Name):
                self.env.setdefault(sub.id, set()).update(marcas)

    def correr(self, corpo: list[ast.stmt], entrar: bool = False) -> None:
        """Propaga as ligacoes de um corpo. `entrar=False` NAO desce em funcao aninhada.

        O `entrar=False` do corpo do MODULO e conserto de um furo medido no proprio prototipo desta
        PR: descendo nas funcoes, as variaveis locais de TODO caso vazavam para o ambiente do modulo,
        e cada caso passava a "alcancar" os sitios de todos os outros -- 42 sitios falsos num caso so.
        """
        for no in corpo:
            if not entrar and isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                continue
            for sub in ast.walk(no):
                if isinstance(sub, ast.Assign):
                    for alvo in sub.targets:
                        self.ligar(alvo, sub.value)
                elif isinstance(sub, (ast.For, ast.AsyncFor)):
                    self.ligar(sub.target, sub.iter)
                elif isinstance(sub, ast.withitem) and sub.optional_vars is not None:
                    self.ligar(sub.optional_vars, sub.context_expr)


# ================================================================================================
# A VARREDURA DA SUITE
# ================================================================================================

def _arquivos_de_teste() -> tuple[Path, ...]:
    """Os modulos da suite, DERIVADOS do disco. Arquivo de teste novo entra sozinho."""
    return tuple(sorted(PASTA_DOS_TESTES.glob("*.py")))


@lru_cache(maxsize=1)
def testemunhas() -> dict[str, tuple[str, ...]]:
    """`<arquivo>::<caso>` -> os sitios `(<modulo do produto>, <nome>)` que o caso mantem iguais.

    Um caso entra quando ele COMPARA por igualdade (ou por desigualdade: a forma
    `if a != b: divergentes.append(...)` e tao testemunha quanto `assert a == b`) um lado que vem do
    catalogo -- ou do pacote da ANCORA -- com um lado que vem de um objeto nomeado do produto.
    """
    achados: dict[str, set[str]] = {}
    for caminho in _arquivos_de_teste():
        arvore = ast.parse(caminho.read_text(encoding="utf-8"), filename=caminho.name)
        do_modulo = Varredura(arvore)
        fontes = set().union(*do_modulo.env.values()) if do_modulo.env else set()
        if not fontes & {CATALOGO, ANCORA}:
            continue
        do_modulo.correr(arvore.body)
        for caso in ast.walk(arvore):
            if not (isinstance(caso, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and caso.name.startswith(PREFIXO_DE_TESTE)):
                continue
            local = Varredura.__new__(Varredura)
            local.env = {nome: set(marcas) for nome, marcas in do_modulo.env.items()}
            local.tabelas = do_modulo.tabelas
            local.retornos = do_modulo.retornos
            # DUAS PASSADAS: a segunda alcanca o nome que foi usado antes de ser ligado na primeira.
            for _ in range(2):
                local.correr(caso.body, entrar=True)
            sitios: set[str] = set()
            for sub in ast.walk(caso):
                if not (isinstance(sub, ast.Compare)
                        and any(isinstance(op, (ast.Eq, ast.NotEq)) for op in sub.ops)):
                    continue
                lados = [local.ver(no) for no in (sub.left, *sub.comparators)]
                if not any(lado & {CATALOGO, ANCORA} for lado in lados):
                    continue
                for lado in lados:
                    sitios |= {_sem_fila(m)[len(SITIO):] for m in lado if m.startswith(SITIO)}
            if sitios:
                achados[f"{caminho.name}::{caso.name}"] = sitios
    return {caso: tuple(sorted(sitios)) for caso, sitios in sorted(achados.items())}


def _textos(objeto, fundo: int = 0):
    """Todo texto que um objeto do produto CARREGA, chave e valor, ate oito niveis."""
    if fundo > 8:
        return
    if isinstance(objeto, str):
        yield objeto
    elif isinstance(objeto, dict):
        for chave, valor in objeto.items():
            yield from _textos(chave, fundo + 1)
            yield from _textos(valor, fundo + 1)
    elif isinstance(objeto, (list, tuple, set, frozenset)):
        for item in objeto:
            yield from _textos(item, fundo + 1)


@lru_cache(maxsize=1)
def _literais_por_sitio() -> dict[str, dict[str, frozenset[str]]]:
    """`<arquivo>` -> `<dono>` -> os textos que aquele sitio ESCREVE, pela medida do INVENTARIO.

    A MESMA nocao de sitio das gavetas declaradas por sitio (`SITIOS_DE_DADO`,
    `SITIOS_DE_CODIGO_GERADO`): `(arquivo, dono)`, com o dono saindo do inventario e nao de uma
    releitura propria -- duas leituras do mesmo fonte divergiriam em silencio.

    SO O LADO PYTHON, e a restricao e consequencia e nao recorte: um sitio so chega aqui depois de ser
    RESOLVIDO por `importlib.import_module("safe_analytics....")`, entao todo sitio desta tabela e de
    um modulo do pacote. Ler tambem a tela faria este modulo -- e, por ele, a declaracao de lado --
    depender de `node` e do parser de JavaScript, sem nenhum sitio a mais para mostrar.
    """
    import inventario_de_texto as inv

    achados: dict[str, dict[str, set[str]]] = {}
    for literal in inv.literais_do_produto():
        achados.setdefault(literal.arquivo, {}).setdefault(literal.dono, set()).add(literal.texto)
    return {arquivo: {dono: frozenset(textos) for dono, textos in donos.items()}
            for arquivo, donos in achados.items()}


@lru_cache(maxsize=1)
def textos_mantidos_iguais() -> dict[str, dict[str, tuple[str, ...]]]:
    """`<arquivo do produto>` -> `<texto>` -> os casos que o mantem igual ao catalogo.

    O OBJETO E RESOLVIDO DE VERDADE, e nao relido do fonte: `rotulos_auditoria.ENUMS` e montado a
    partir de nove tabelas do proprio modulo, e os literais do sitio `ENUMS` sao nove NOMES -- os 60
    rotulos moram nas nove tabelas, cada uma com dono proprio. So o objeto sabe que textos ele carrega.
    Resolver o objeto e tambem o que descarta o sitio que a varredura marcou a mais: nome que nao
    existe no modulo some aqui.

    SITIO QUE RESOLVE PARA FUNCAO da os literais DAQUELA funcao, e so eles. A testemunha de
    `correlacao.strength` compara `mensagens.render(negocio._forca(palavra))` com a palavra que
    `strength` DEVOLVE, parametrizada em `rho`: ela prende as quatro palavras escritas dentro daquela
    funcao, uma a uma, e nenhuma outra. Os literais vem da medida do INVENTARIO, pelo mesmo
    `(arquivo, dono)` das outras gavetas declaradas por sitio -- nunca de uma releitura propria do
    fonte, que divergiria em silencio.

    SITIO QUE RESOLVE PARA CLASSE NAO ABSOLVE NADA, e esta e a escolha mais importante deste modulo.
    Uma testemunha sobre `service.Service` compara o COMPORTAMENTO de uma CLASSE INTEIRA, e
    comportamento igual nao diz qual literal daquele corpo esta preso ao catalogo. Tomar os literais
    de uma classe como "mantidos iguais" absolveria o sitio no atacado, que e exatamente o defeito que
    esta PR conserta: medido no proprio prototipo desta PR, eram 7 literais de `service.py` absolvidos
    assim. Classe NAO entra, e o literal dela cai no lado homonimo -- divida -- ou no lado que REPROVA.
    """
    por_sitio = _literais_por_sitio()
    achados: dict[str, dict[str, set[str]]] = {}
    for caso, sitios in testemunhas().items():
        for sitio in sitios:
            arquivo, nome = sitio.split("|", 1)
            if "/" in arquivo:
                continue
            try:
                modulo = importlib.import_module(f"safe_analytics.{arquivo[:-3]}")
                objeto = getattr(modulo, nome)
            except (ImportError, AttributeError):
                continue
            if isinstance(objeto, type):
                continue
            if isinstance(objeto, FunctionType):
                textos: set[str] = set(por_sitio.get(arquivo, {}).get(nome, ()))
            else:
                textos = set(_textos(objeto))
            do_arquivo = achados.setdefault(arquivo, {})
            for texto in textos:
                do_arquivo.setdefault(texto, set()).add(caso)
    return {arquivo: {texto: tuple(sorted(casos)) for texto, casos in sorted(textos.items())}
            for arquivo, textos in sorted(achados.items())}


def casos_que_mantem(arquivo: str, texto: str) -> tuple[str, ...]:
    """Os casos que mantem ESTE texto, NESTE arquivo, igual ao catalogo. Vazio quando nao ha."""
    return textos_mantidos_iguais().get(arquivo, {}).get(texto, ())
