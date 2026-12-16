"""REGENERACAO: subir `BUSINESS_VERSION` nao pode mudar uma virgula do resumo ja entregue.

O EIXO QUE O PLANO DO PASSO 7 NAO TINHA, e ele nao e parte do eixo da porta de tras. Os dois sao
provas diferentes e so a segunda toca a decisao do dono:

  - A PORTA DE TRAS prova que o GRAVADO VELHO LE. `service._texto_da_conclusao` renderiza do irmao
    `mensagens` quando ele existe e usa o texto gravado quando nao existe, e `mensagens.render` aceita
    string onde espera especificacao. Uma analise de `81b789b` aberta hoje mostra a conclusao dela.
  - ESTA PROVA e sobre o GRAVADO VELHO REGERADO. `BUSINESS_VERSION` sobe nesta PR, e
    `service._execute` compara `doc["negocio"]["versao"]` com ela: diferente, a PROXIMA ATUALIZACAO de
    TODA analise existente chama `_update_business` e reescreve `negocio` inteiro pela regra nova.
    Ler o gravado velho nao diz nada sobre o que sai dessa reescrita.

A DECISAO DO DONO E QUE DOSSIE GRAVADO NAO SE REESCREVE. Entao a reescrita tem de ser invisivel no
que o cliente ja recebeu.

================================================================================================
O CONSERTO DA RODADA 1 DA AUDITORIA DA PR #18: A ANCORA SAI DO GIT, E NAO DO CODIGO DE HOJE
================================================================================================

A PRIMEIRA VERSAO DESTA TESTEMUNHA PASSAVA A VAZIO, e a auditoria mediu em que classe. Ela montava o
lado "forma de `81b789b`" chamando `_achatar`, que renderiza a especificacao com o MESMO
`mensagens.render` que o teste depois exercita -- entao o byte a byte comparava DOIS CAMINHOS DE
LEITURA no mesmo head, a string sintetizada contra a especificacao renderizada, e os dois passavam pelo
mesmo escritor de numero. Defeito no escritor entrava nos dois lados e se cancelava: com a porta da
especificacao desrespeitando o `milhar` gravado (`2024` virando `2.024`), com as `casas` erradas, e ate
com a convencao do proprio portugues derivando, ela ficava VERDE.

E A MESMA CLASSE QUE JA CUSTOU UMA RODADA NA PR #11: prova certificando o comportamento NOVO como se
fosse o antigo. Testemunha que passa a vazio e pior que testemunha nenhuma, porque e citada como prova.

ENTAO O LADO ANTIGO DA COMPARACAO VEM DE BYTES COMMITADOS, lidos do blob do git em `81b789b` -- nunca
de nada que o codigo de hoje sintetize. O golden dos entregaveis e a UNICA ancora a `81b789b` que o
projeto tem, e e ela que entra aqui: a analise e construida pelo MESMO caminho do golden
(`golden.construir_analise`, uma funcao so para os dois consumidores), posta na forma de `81b789b`,
REGERADA, e o resumo que sai e comparado com o `.txt` que `81b789b` commitou. Nenhum caminho da
comparacao passa duas vezes pelo mesmo render.

MEDIDO ANTES DE CONSERTAR: nenhuma outra testemunha da suite exercita um cofre na versao 8 lido sob a
versao 9. `BUSINESS_VERSION` so e mencionado neste arquivo; o golden constroi tudo do zero, ja na
versao corrente; e a fixture de `0.22` (`tests/fixtures/dossie_0_22_0.json`) e um DOSSIE DE AUDITORIA,
sem `negocio` e sem `conclusoes` -- medido pelas chaves de topo dela. Entao este caminho nao tem
nenhuma outra prova, e a testemunha e consertada em vez de removida.

O QUE ELA NAO E. Ela nao mede o texto EM INGLES -- o ingles e a PR C, e `IDIOMAS_DISPONIVEIS`
continua `("pt-BR",)` ate la. Ela mede que a mudanca de FORMA do que e gravado nao vazou para o texto
entregue em portugues.

Base sintetica, gerada pelo proprio teste, relogio congelado, em pasta descartavel. Nenhum dado real.
"""

from __future__ import annotations

import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

import golden_documentos as golden
from safe_analytics import mensagens, negocio

RAIZ = Path(__file__).resolve().parents[1]

# O COMMIT QUE E A ANCORA: aquele cujo golden e o estado "antes" de todo o passo 7. Escrito aqui
# porque e o que o teste AFIRMA -- a prova e sobre AQUELE commit, e nao sobre "o anterior", que muda
# de significado a cada rebase.
#
# ELE NAO E A BASE DA PR, e a distincao importa: a base se move (a PR #15 entrou na `main` entre a
# auditoria e esta rodada), e o intervalo do portao de segredo acompanha. O golden, nao: a PR #15 nao
# tocou nenhum dos 26 arquivos, e por isso o estado "antes" do passo 7 continua sendo este commit.
# `test_a_ancora_e_o_golden_commitado_e_nao_o_arquivo_do_disco` mede as duas coisas -- que o commit
# e alcancavel a partir do head, e que o blob dele bate com o disco de hoje.
COMMIT_DA_ANCORA = "81b789b"

# A BASE DO GOLDEN que esta testemunha regenera, e por que ela.
#
# A SENSIBILIDADE AO `milhar` GRAVADO TEM DUAS DIRECOES, e a versao anterior deste comentario so media
# uma -- achado da rodada 2 da auditoria. As duas acendem dentro desta mesma testemunha; o que mudou e
# o que se pode concluir delas sobre a ESCOLHA DA BASE. Medido por mim na arvore de `a0e6eb8`,
# corrompendo `mensagens._render_numero` em memoria e comparando o resumo de cada base com o golden
# commitado na ancora. A UNIDADE E O NO DIVERGENTE, somando `.docx` e `.pdf`:
#
#   LIGANDO o agrupamento onde o gravado diz que NAO agrupa -- acende o ANO dos rotulos de periodo
#   (`2024` virando `2.024`), que e a direcao que o cabecalho deste arquivo usa como exemplo:
#       vendas 6, qualidade 6, pequena 4, negocio 6, categorias 7.
#   Acende nas CINCO bases, entao esta direcao NAO distingue base nenhuma.
#
#   DESLIGANDO o agrupamento onde o gravado diz que agrupa -- acende numero gravado que cruza o
#   milhar:
#       vendas 2 (a contagem de registros da correlacao, `1.200`), negocio 2 (a inclinacao de
#       Theil-Sen, `2.214,4`), qualidade 0, pequena 0, categorias 0.
#
# ENTAO A ESCOLHA NAO SE SUSTENTA POR EXCLUSIVIDADE EM DIRECAO NENHUMA, e dizer o contrario seria
# repetir aqui a classe de defeito que esta rodada veio consertar. A direcao do ano acende em cinco; a
# direcao do agrupamento acende em DUAS -- `vendas` tambem pega uma corrupcao que desligue o
# agrupamento. O que sustenta `negocio` e mais estreito e esta dito como tal: ela carrega o numero
# gravado de MAIOR magnitude no regime em que o agrupamento aparece, e e a base que o golden ganhou
# justamente para alcancar esse regime. `vendas` serviria; `negocio` e a que o historico do projeto ja
# nomeia para este regime.
#
# A UNIDADE IMPORTA, e esta e a segunda licao da rodada: contando OCORRENCIAS DE ANO em vez de NOS, a
# mesma medida da 12, 12, 8, 12 e 12 -- um no de periodo carrega dois anos. Os dois conjuntos de
# numeros sao verdade sobre coisas diferentes, e nenhum deles vale sem a unidade ao lado.
#
# UMA BASE, E NAO AS CINCO, com o custo medido: cada base do golden leva de 30 a 60 segundos para
# construir, e a regeneracao dobra isso. Quem cobre as cinco byte a byte e o proprio golden, que o diff
# desta PR nao toca -- e ele prende uma ERA (digesto escrito dentro do teste), nao a ORIGEM que esta
# testemunha prende (bytes lidos do blob). Cobertura nao se soma por uniao de nos acesos: o que se
# sobrepoe numa cena e a CENA, nao a PROPRIEDADE, e por isso nenhum outro eixo substitui este.
BASE_DA_ANCORA = "negocio"


@lru_cache(maxsize=1)
def versao_gravada() -> int:
    """`BUSINESS_VERSION` como `COMMIT_DA_ANCORA` a declarava, lida do BLOB -- nunca derivada da de hoje.

    PREGUICOSA, E ISSO E CONSERTO DE RODADA DE AUDITORIA. A primeira versao desta leitura rodava no
    CORPO DO MODULO, com `check=True`. Medido em clone `--depth 1`: o modulo quebrava na COLETA, com
    `CalledProcessError` nu, e o caso de premissa deste arquivo -- cuja PRIMEIRA assertiva existe
    justamente para dizer "o clone e RASO, falta `fetch-depth: 0`" -- nunca chegava a executar. Nenhum
    defeito passava (erro de coleta reprova o CI), mas o DIAGNOSTICO sumia; e foi perder o diagnostico,
    por esta mesma causa, que custou uma rodada inteira na A1.

    Agora a leitura e resolvida NA CHAMADA, pelos casos, e a coleta termina mesmo em clone raso. Nao ha
    `try/except` que devolva valor: ou a assertiva nomeia o que falta, ou estoura.

    E NENHUMA MENSAGEM DAQUI CARREGA CAMINHO. O `-C <caminho>` saiu do `argv` e virou `cwd=`: com o
    caminho dentro do comando, o `CalledProcessError` imprimia o caminho ABSOLUTO do checkout, e a
    regra deste repositorio -- que e publico -- e descrever a FORMA e nunca o valor.

    Uma unica linha do fonte daquele commit, achada pelo nome da constante: se ela sumir, mudar de nome
    ou aparecer duas vezes, isto estoura pela assertiva em vez de devolver um numero plausivel. A
    quebra de linha vem de `golden.QUEBRA_DE_LINHA`, a mesma que o golden usa -- `str.splitlines()`
    quebraria tambem em U+2028 e companhia.
    """
    lido = subprocess.run(["git", "show", f"{COMMIT_DA_ANCORA}:src/safe_analytics/negocio.py"],
                          cwd=RAIZ, capture_output=True)
    assert lido.returncode == 0, (
        f"o fonte de `negocio.py` nao pode ser lido em {COMMIT_DA_ANCORA}. A causa mais provavel e "
        "CLONE RASO: no CI, `fetch-depth: 0` ausente no passo de checkout; localmente, um clone com "
        "`--depth`. O caso de premissa deste arquivo nomeia o clone raso perguntando ao proprio git -- "
        "leia-o primeiro. O caminho do checkout NAO entra nesta mensagem, de proposito."
    )
    achadas = [linha for linha in golden.QUEBRA_DE_LINHA.split(lido.stdout.decode("utf-8"))
               if linha.startswith("BUSINESS_VERSION = ")]
    assert len(achadas) == 1, (
        f"{COMMIT_DA_ANCORA} tem {len(achadas)} linha(s) `BUSINESS_VERSION = `; a leitura ficou "
        "ambigua, e um numero plausivel aqui seria pior que numero nenhum"
    )
    return int(achadas[0].split("=", 1)[1].strip())

# A versao que o `negocio` da FIXTURE declara. ELA SAI DO PROPRIO COMMIT DE ANCORA, lida do blob do
# git -- nao de `BUSINESS_VERSION - 1`, e a correcao e MEDIDA e nao de estilo.
#
# Ate a PR A2 esta linha era `negocio.BUSINESS_VERSION - 1`, com a justificativa de que assim ela
# continuaria sendo "a versao anterior" em qualquer commit. A justificativa valia enquanto TODO
# aumento de `BUSINESS_VERSION` mudasse a FORMA DO NUMERO -- e a PR A2 aumentou por OUTRO motivo (a
# analise por NIVEL passou a gravar o irmao `mensagens`). Com ela, `BUSINESS_VERSION - 1` passou a
# valer 9, e 9 e justamente a versao em que o numero JA e especificacao: a fixture continuaria sendo
# convertida para a forma de `81b789b` (string) e passaria a DECLARAR uma versao que nunca gravou
# string -- rotulo errado sobre a cena certa, com o teste verde, porque o unico efeito de `versao` e
# ser diferente da atual.
#
# LIDA DO BLOB, a cena diz o que ela e: a versao que `81b789b` declarava, que e o commit de onde os
# bytes do golden desta prova tambem vem. O caminho e o mesmo de `_golden_commitado`.
#
# E ELA E FUNCAO, NAO CONSTANTE DE MODULO: `versao_gravada()` resolve na CHAMADA, pelos casos, para a
# COLETA terminar mesmo em clone raso e o caso de premissa conseguir se nomear. Veja o docstring dela
# para a medida que obrigou a mudanca.

# A FORMA DO NUMERO dentro dos `args` GRAVADOS, depois da regeneracao. ESTA LINHA E A INVERSAO: o
# primeiro commit desta PR declarava `"string"` -- o numero era gravado ja formatado em portugues
# (`"2.214,4"`) -- e ficava verde na `main`.
FORMA_DO_NUMERO_GRAVADO = "especificacao"

CAMPOS = ("titulo", "o_que", "por_que", "acao", "limite")


def _base_do_golden() -> golden.Base:
    """A `Base` do golden que esta testemunha usa, buscada por nome na tabela do golden.

    Por nome e nao por indice: base nova na frente da tabela trocaria a base desta prova em silencio.
    """
    achada = next((base for base in golden.BASES if base.nome == BASE_DA_ANCORA), None)
    assert achada is not None, (
        f"a base {BASE_DA_ANCORA!r} saiu da tabela do golden; esta testemunha perdeu a ancora"
    )
    assert "resumo" in achada.documentos, (
        f"a base {BASE_DA_ANCORA!r} deixou de ter o resumo entre os entregaveis do golden"
    )
    return achada


def _golden_commitado(nome: str) -> list[str]:
    """A sequencia de texto do golden COMO ELA FOI COMMITADA na ancora, lida do blob do git.

    NAO e `golden.ler`, e a diferenca e o conserto desta rodada: `golden.ler` abre o arquivo no DISCO,
    isto e, na arvore de hoje. Aqui a leitura e do OBJETO do git naquele commit -- bytes que ninguem
    nesta arvore pode ter produzido. Se alguem regravar o golden no disco, esta prova continua medindo
    contra o commit, e a divergencia aparece.
    """
    bruto = subprocess.run(
        ["git", "show", f"{COMMIT_DA_ANCORA}:tests/golden/{nome}.txt"],
        cwd=RAIZ, check=True, capture_output=True).stdout.decode("utf-8")
    linhas = golden.QUEBRA_DE_LINHA.split(bruto)
    return linhas[:-1] if linhas and linhas[-1] == "" else linhas


def _forma_do_numero(valor) -> str:
    """A forma de UMA folha `num_*`: `string` quando ela ja vem formatada, `especificacao` quando nao.

    A regra e sobre o TIPO, nao sobre o conteudo: string e numero que alguem ja escreveu numa
    convencao, e so `formato` sabe em qual. Dicionario e especificacao -- valor mais casas, sem
    convencao nenhuma dentro --, e quem escolhe a convencao passa a ser a renderizacao.
    """
    return "string" if isinstance(valor, str) else "especificacao" if isinstance(valor, dict) else type(valor).__name__


def _folhas_de_numero(doc: dict) -> list[tuple[str, str, object]]:
    """Toda folha `num_*` GRAVADA em `negocio`: conclusoes e limites. Derivado, nunca listado."""
    negocio_do_doc = doc.get("negocio") or {}
    achadas: list[tuple[str, str, object]] = []
    for item in negocio_do_doc.get("conclusoes") or []:
        for campo, spec in sorted((item.get("mensagens") or {}).items()):
            for nome, valor in mensagens.folhas_da_especificacao(spec):
                if nome.startswith("num_"):
                    achadas.append((f"{item['id']}.{campo}", nome, valor))
    for numero, spec in enumerate(negocio_do_doc.get("limites_mensagens") or []):
        for nome, valor in mensagens.folhas_da_especificacao(spec):
            if nome.startswith("num_"):
                achadas.append((f"limites[{numero}]", nome, valor))
    return achadas


def _texto_gravado(doc: dict) -> dict[str, str]:
    """Os cinco campos de texto de cada conclusao, mais os limites, como estao GRAVADOS no cofre."""
    negocio_do_doc = doc.get("negocio") or {}
    gravado = {f"{item['id']}.{campo}": item.get(campo, "")
               for item in negocio_do_doc.get("conclusoes") or [] for campo in CAMPOS}
    for numero, texto in enumerate(negocio_do_doc.get("limites") or []):
        gravado[f"limites[{numero}]"] = texto
    return gravado


def _resumo(service, analysis_id: str, destino: Path, marca: str) -> dict[str, list[str]]:
    """O resumo executivo nos dois formatos, pela MESMA sequencia de nos que o golden compara."""
    destino.mkdir(parents=True, exist_ok=True)
    saida: dict[str, list[str]] = {}
    for formato_ in ("docx", "pdf"):
        service.build_report(analysis_id, formato_, str(destino), f"{marca}-{formato_}", resumo=True)
        saida[formato_] = golden.sequencia(f"x.{formato_}", destino / f"{marca}-{formato_}.{formato_}")
    return saida


@pytest.fixture(scope="module")
def regenerada(tmp_path_factory):
    """A analise do golden posta na forma de `81b789b`, REGERADA, com o resumo que saiu disso.

    Duas coisas a fazem "anterior", e as duas sao necessarias:

      1. `negocio["versao"]` e `BUSINESS_VERSION - 1`, que e o que faz `service._execute` considerar a
         leitura DESATUALIZADA e chamar `_update_business` na proxima atualizacao;
      2. toda folha `num_*` dos `args` esta na forma de `81b789b` -- STRING ja formatada em portugues.

    A construcao e a do GOLDEN (`golden.construir_analise`), e nao uma montagem propria: so assim o
    resumo que sai daqui pode ser comparado com o `.txt` que `81b789b` commitou.

    Cara: de modulo. A base e sintetica e a pasta e descartavel.
    """
    from _pytest.monkeypatch import MonkeyPatch

    patch = MonkeyPatch()
    raiz = tmp_path_factory.mktemp("regeneracao")
    golden.congelar(patch)
    service, analise, pasta = golden.construir_analise(raiz, _base_do_golden())
    try:
        interno = service._load(analise)
        convertidas = _reescrever_na_forma_anterior(interno)
        interno["negocio"]["versao"] = versao_gravada()
        service._save(interno)
        antes_doc = service._load(analise)

        service.refresh(analise)

        depois_doc = service._load(analise)
        saida = _resumo(service, analise, pasta / "regerado", "regerado")
        yield {"antes": antes_doc, "depois": depois_doc, "resumo": saida,
               "convertidas": convertidas}
    finally:
        service.shutdown()
        patch.undo()


def _reescrever_na_forma_anterior(doc: dict) -> int:
    """Poe toda folha `num_*` de volta na forma de `81b789b`. Devolve quantas foram convertidas."""
    convertidas = 0
    for spec in _specs_gravadas(doc):
        convertidas += _achatar(spec)
    return convertidas


def _specs_gravadas(doc: dict) -> list[dict]:
    negocio_do_doc = doc.get("negocio") or {}
    especificacoes = [spec for item in negocio_do_doc.get("conclusoes") or []
                      for spec in (item.get("mensagens") or {}).values() if spec]
    return especificacoes + list(negocio_do_doc.get("limites_mensagens") or [])


def _achatar(spec) -> int:
    """Troca cada folha `num_*` que for ESPECIFICACAO pelo texto dela em `pt-BR`, no lugar.

    A deteccao e pela ESTRUTURA e nao por uma constante do modulo: especificacao de mensagem tem
    `chave`, juncao tem `itens`, e o que nao tem nenhum dos dois e numero.

    ESTA FUNCAO MONTA O ESTADO DE ENTRADA, E NAO O LADO ANTIGO DA COMPARACAO -- e essa distincao e o
    conserto da rodada 1. Ela chama `mensagens.render`, entao o que ela produz carrega qualquer defeito
    que o escritor de numero tenha; por isso ela NAO pode ser a referencia de nada. A referencia e o
    blob do git (`_golden_commitado`). O que ela produz e so o cofre na forma antiga, que a regeneracao
    vai reescrever de qualquer maneira -- e a guarda de premissa conta quantas folhas ela desfez.
    """
    convertidas = 0
    if isinstance(spec, dict) and "itens" in spec:
        for item in spec["itens"]:
            convertidas += _achatar(item)
        return convertidas
    if not (isinstance(spec, dict) and "chave" in spec):
        return 0
    args = spec.get("args") or {}
    for nome, valor in sorted(args.items()):
        if not isinstance(valor, dict):
            continue
        if "chave" in valor or "itens" in valor:
            convertidas += _achatar(valor)
            continue
        args[nome] = mensagens.render(valor, mensagens.IDIOMA_PADRAO)
        convertidas += 1
    return convertidas


def test_a_ancora_e_o_golden_commitado_e_nao_o_arquivo_do_disco():
    """GUARDA DE PREMISSA DA ANCORA: o blob tem de existir e tem de ter conteudo de documento.

    Motivo esperado, se falhar: o commit da ancora nao e mais alcancavel (branch recriada, historico
    reescrito) ou o nome do golden mudou. Nos dois casos a comparacao abaixo nao estaria medindo contra
    `81b789b` coisa nenhuma, e precisa parar em vez de passar.

    E O BLOB TEM DE BATER COM O DISCO, nesta arvore: a PR nao regrava golden nenhum, e esse e o aceite
    (b). Se um dia regravar, a igualdade aqui reprova NOMEANDO -- e e essa a diferenca entre ler do
    commit e ler do disco.
    """
    # A ANCORA TEM DE SER ALCANCAVEL a partir do head. Sem isto, um rebase sobre historico reescrito
    # deixaria `git show` falhar -- o que reprovaria, mas por erro de processo -- ou, pior, resolveria
    # para outro objeto. Aqui a ancestralidade e afirmada em voz alta, pelo proprio git.
    # CLONE RASO E A CAUSA MAIS PROVAVEL, e ela e nomeada primeiro. MEDIDO: o `actions/checkout` baixa
    # `fetch-depth: 1` por padrao, e com isso a ancora nao existe no clone do runner -- esta prova
    # reprovou no CI com `fatal: Not a valid object name`. O workflow passou a pedir o historico
    # inteiro, e esta assercao e a que diz o porque quando alguem rodar num clone raso.
    raso = subprocess.run(["git", "rev-parse", "--is-shallow-repository"], cwd=RAIZ,
                          check=True, capture_output=True).stdout.decode("utf-8").strip()
    assert raso == "false", (
        "o clone e RASO, entao a ancora nao esta nele e esta prova nao pode medir o estado anterior "
        "ao passo 7. No CI isso significa `fetch-depth: 0` ausente no passo de checkout; localmente, "
        "um clone com `--depth`. A prova NAO cai para o arquivo do disco: referencia condicional e o "
        "furo que ela existe para fechar."
    )
    ancestral = subprocess.run(
        ["git", "merge-base", "--is-ancestor", COMMIT_DA_ANCORA, "HEAD"], cwd=RAIZ)
    assert ancestral.returncode == 0, (
        f"{COMMIT_DA_ANCORA} nao e ancestral do head: a ancora desta prova nao esta no historico desta "
        "branch, e a comparacao abaixo nao mede o estado anterior ao passo 7."
    )
    for formato_ in ("docx", "pdf"):
        nome = f"{BASE_DA_ANCORA}-resumo.{formato_}"
        do_commit = _golden_commitado(nome)
        assert len(do_commit) >= 40, (
            f"{nome}: o golden commitado em {COMMIT_DA_ANCORA} tem {len(do_commit)} linha(s); abaixo "
            "disso o documento ou o extrator colapsou, e a comparacao concordaria com quase tudo"
        )
        assert any("Resumo executivo" in linha for linha in do_commit), (
            f"{nome}: o golden commitado nao tem o titulo do resumo; ele nao e o que esta prova pensa"
        )
        assert do_commit == golden.ler(nome), (
            f"{nome}: o golden do DISCO divergiu do commitado em {COMMIT_DA_ANCORA}. Esta PR nao "
            "regrava golden; se a regravacao foi intencional, ela e mudanca em portugues e tem de "
            "estar no corpo da PR."
        )


def test_a_fixture_esta_mesmo_na_forma_anterior(regenerada):
    """GUARDA DE PREMISSA, e ela vem primeiro: fixture que nao esta na forma anterior prova nada.

    Motivo esperado, se falhar: ou a conversao parou de achar o numero gravado, ou `negocio` deixou de
    carregar o campo `versao`. Nos dois casos a prova seguinte ficaria verde por nao haver o que
    regenerar -- que e a forma mais barata de uma prova de regeneracao mentir.
    """
    doc = regenerada["antes"]
    assert doc["negocio"]["versao"] == versao_gravada() != negocio.BUSINESS_VERSION, (
        "a fixture nao esta marcada como gravada pela regra anterior"
    )
    # A CONVERSAO FEZ ALGUMA COISA. Enquanto o produto gravava string, ela era identidade e este
    # numero era zero. Zero aqui significaria que a fixture nao esta na forma anterior coisa nenhuma:
    # ela seria uma analise ATUAL, e a prova seguinte ficaria verde sem comparar forma nenhuma.
    assert regenerada["convertidas"] >= 8, (
        f"a conversao para a forma de {COMMIT_DA_ANCORA} desfez {regenerada['convertidas']} "
        "especificacao(oes) de numero. Com o numero gravado como especificacao, ela tem de desfazer "
        "todas -- se desfaz zero, ou o produto voltou a gravar string, ou a conversao parou de achar."
    )
    folhas = _folhas_de_numero(doc)
    assert len(folhas) >= 8, (
        f"so {len(folhas)} folha(s) `num_*` gravada(s) na fixture; a base do golden deixou de levar "
        "conclusao numerica, e a prova de regeneracao nao teria o que comparar"
    )
    fora = [(onde, nome, valor) for onde, nome, valor in folhas if not isinstance(valor, str)]
    assert not fora, f"folha(s) `num_*` que nao voltaram a forma de {COMMIT_DA_ANCORA}: {fora[:5]}"


def test_a_regeneracao_aconteceu_e_a_versao_dos_dados_nao_subiu(regenerada):
    """GUARDA DE PREMISSA: sem regeneracao, a igualdade abaixo seria igualdade de nada.

    Motivo esperado, se falhar: `_execute` parou de enxergar a leitura como desatualizada, ou passou a
    regravar o resultado. A versao dos DADOS aparece no resumo, dentro de `resumo.hash_da_fonte`, entao
    uma versao nova mudaria um no por motivo do INSTRUMENTO e nao do produto.
    """
    antes, depois = regenerada["antes"], regenerada["depois"]
    assert depois["negocio"]["versao"] == negocio.BUSINESS_VERSION, (
        f"`negocio` continuou na versao {depois['negocio']['versao']}: a atualizacao nao regenerou a "
        "leitura, e esta prova nao mediu regeneracao nenhuma"
    )
    assert depois["resultado"]["versao"] == antes["resultado"]["versao"], (
        "a versao dos dados subiu na atualizacao; a comparacao passaria a ter um no diferente por "
        "construcao, e a prova precisaria de outro desenho"
    )


@pytest.mark.parametrize("formato_", ("docx", "pdf"))
def test_o_resumo_regerado_e_identico_ao_golden_commitado_na_ancora(regenerada, formato_):
    """O EIXO: a analise na forma anterior, REGERADA, contra os BYTES QUE `81b789b` COMMITOU.

    Um lado vem do git; o outro, do produto de hoje. Nenhum caminho passa duas vezes pelo mesmo
    render, e por isso defeito no escritor de numero nao se cancela: ele aparece como no diferente.

    Motivo esperado, se falhar: ou a regra nova escreve texto diferente da antiga para o mesmo dado, ou
    o escritor de numero deixou de honrar o que esta gravado (o `milhar`, as `casas`, a convencao). O
    erro aponta a posicao do no e os dois textos -- e e ai que se decide se a mudanca foi intencional (e
    vai para a secao "Mudancas em portugues" do corpo da PR) ou se e regressao.
    """
    esperado = _golden_commitado(f"{BASE_DA_ANCORA}-resumo.{formato_}")
    atual = regenerada["resumo"][formato_]
    assert len(esperado) == len(atual), (
        f"resumo.{formato_}: o resumo regerado tem {len(atual)} no(s) e o golden de "
        f"{COMMIT_DA_ANCORA} tem {len(esperado)}"
    )
    diferentes = [(posicao, a, b) for posicao, (a, b) in enumerate(zip(esperado, atual)) if a != b]
    assert not diferentes, (
        f"resumo.{formato_}: a regeneracao sob a versao nova mudou {len(diferentes)} no(s) em relacao "
        f"ao golden commitado em {COMMIT_DA_ANCORA}:\n"
        + "".join(f"  no {posicao}:\n    {COMMIT_DA_ANCORA}: {a!r}\n    regerado : {b!r}\n"
                  for posicao, a, b in diferentes[:10])
    )


def test_o_texto_gravado_nao_muda_na_regeneracao(regenerada):
    """O texto GRAVADO tambem e byte a byte: ele e o que a porta de tras entrega a quem nao regenerar.

    Motivo esperado, se falhar: a regra nova grava texto diferente da antiga. Isso nao chega ao
    documento de quem regenerou -- o eixo acima cobre esse --, mas chega ao de quem abrir a analise sem
    atualizar.
    """
    antes_texto = _texto_gravado(regenerada["antes"])
    depois_texto = _texto_gravado(regenerada["depois"])
    assert set(antes_texto) == set(depois_texto), (
        f"as conclusoes mudaram de conjunto:\n  so antes: {sorted(set(antes_texto) - set(depois_texto))}"
        f"\n  so depois: {sorted(set(depois_texto) - set(antes_texto))}"
    )
    mudados = {onde: (antes_texto[onde], depois_texto[onde]) for onde in sorted(antes_texto)
               if antes_texto[onde] != depois_texto[onde]}
    assert not mudados, (
        "texto GRAVADO que mudou na regeneracao:\n"
        + "".join(f"  {onde}:\n    antes : {a!r}\n    depois: {b!r}\n"
                  for onde, (a, b) in mudados.items())
    )


def test_a_forma_do_numero_gravado_depois_de_regenerar_e_a_declarada(regenerada):
    """CARACTERIZACAO: que forma o numero gravado tem DEPOIS da regeneracao.

    Esta e a linha que INVERTEU no commit que consertou: antes `string`, agora `especificacao`. Sem
    ela, a igualdade acima poderia estar verde porque a regeneracao reescreveu exatamente a mesma
    coisa -- e ai ela nao diria nada sobre a decisao do dono.

    Motivo esperado, se falhar: a forma do numero gravado mudou. Se foi um conserto, inverta a
    declaracao `FORMA_DO_NUMERO_GRAVADO` no mesmo commit.
    """
    folhas = _folhas_de_numero(regenerada["depois"])
    assert folhas, "a analise regerada nao tem folha `num_*` nenhuma"
    formas = {_forma_do_numero(valor) for _onde, _nome, valor in folhas}
    assert formas == {FORMA_DO_NUMERO_GRAVADO}, (
        f"a forma do numero gravado depois de regenerar e {sorted(formas)} e esta declarada "
        f"{FORMA_DO_NUMERO_GRAVADO!r}.\n"
        + "".join(f"  {onde}.{nome} = {valor!r}\n" for onde, nome, valor in folhas[:8])
    )
