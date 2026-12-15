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
que o cliente ja recebeu: a analise na forma anterior, regerada sob a versao nova, tem de render o
MESMO resumo, byte a byte, nos dois formatos. Se um pedaco mudar, esta prova reprova NOMEANDO o no,
o formato e os dois textos.

O QUE ELA NAO E. Ela nao mede o texto EM INGLES -- o ingles e a PR C, e `IDIOMAS_DISPONIVEIS`
continua `("pt-BR",)` ate la. Ela mede que a mudanca de FORMA do que e gravado nao vazou para o texto
entregue em portugues.

Base sintetica, gerada pelo proprio teste, relogio congelado, em pasta descartavel. Nenhum dado real.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import golden_documentos as golden
from safe_analytics import mensagens, negocio

# A versao que o `negocio` da FIXTURE declara. E `BUSINESS_VERSION - 1` de proposito, e nao um numero
# escrito: e assim que ela continua sendo "uma analise gravada pela regra ANTERIOR" em qualquer
# commit desta PR -- inclusive naquele em que `BUSINESS_VERSION` sobe, onde ela passa a ser
# literalmente a versao de `81b789b`. Numero escrito aqui envelheceria no commit seguinte, e a
# fixture viraria "uma analise atual", com a prova verde por nao regenerar nada.
VERSAO_GRAVADA = negocio.BUSINESS_VERSION - 1

# A FORMA DO NUMERO dentro dos `args` GRAVADOS, depois da regeneracao. ESTA LINHA E A INVERSAO: o
# commit anterior desta PR declarava `"string"` -- o numero era gravado ja formatado em portugues
# (`"2.214,4"`) -- e ficava verde na `main`. Agora a regeneracao grava ESPECIFICACAO, e e por isso que
# a igualdade byte a byte abaixo passou a medir alguma coisa: ela compara um resumo lido pela porta de
# tras (string gravada) com um resumo lido da forma nova, e os dois tem de sair identicos.
FORMA_DO_NUMERO_GRAVADO = "especificacao"

CAMPOS = ("titulo", "o_que", "por_que", "acao", "limite")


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


@pytest.fixture
def analise_na_forma_anterior(tmp_path, monkeypatch):
    """Uma analise cujo `negocio` esta na forma GRAVADA pela regra anterior, pronta para regenerar.

    Duas coisas a fazem "anterior", e as duas sao necessarias:

      1. `negocio["versao"]` e `BUSINESS_VERSION - 1`, que e o que faz `service._execute` considerar a
         leitura DESATUALIZADA e chamar `_update_business` na proxima atualizacao;
      2. toda folha `num_*` dos `args` esta na forma de `81b789b` -- STRING ja formatada em portugues
         --, convertida pela renderizacao em `pt-BR` do que estiver gravado. Enquanto o numero for
         gravado como string, a conversao e identidade e nao muda nada; depois do conserto, ela desfaz
         a especificacao e devolve o cofre ao estado de `81b789b`.

    A base e sintetica e a pasta e descartavel.
    """
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    golden.congelar(monkeypatch)
    service = Service(tmp_path / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, golden.FRASE)
    fonte = golden.base_negocio(tmp_path / "base.csv")
    doc = service.create("Negocio", {"tipo": "arquivo", "caminho": str(fonte)}, {})
    interno = service._load(doc["id"])
    convertidas = _reescrever_na_forma_anterior(interno)
    interno["negocio"]["versao"] = VERSAO_GRAVADA
    service._save(interno)
    try:
        yield service, doc["id"], tmp_path, convertidas
    finally:
        service.shutdown()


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
    `chave`, juncao tem `itens`, e o que nao tem nenhum dos dois e numero. Assim esta funcao atravessa
    o commit que cria a forma nova sem precisar ser reescrita junto -- antes dele ela nao acha nada e
    e identidade, que e exatamente o estado que a caracterizacao afirma.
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


def test_a_fixture_esta_mesmo_na_forma_anterior(analise_na_forma_anterior):
    """GUARDA DE PREMISSA, e ela vem primeiro: fixture que nao esta na forma anterior prova nada.

    Motivo esperado, se falhar: ou a conversao parou de achar o numero gravado, ou `negocio` deixou de
    carregar o campo `versao`. Nos dois casos a prova seguinte ficaria verde por nao haver o que
    regenerar -- que e a forma mais barata de uma prova de regeneracao mentir.
    """
    service, analysis_id, _raiz, convertidas = analise_na_forma_anterior
    doc = service._load(analysis_id)
    assert doc["negocio"]["versao"] == VERSAO_GRAVADA != negocio.BUSINESS_VERSION, (
        "a fixture nao esta marcada como gravada pela regra anterior"
    )
    # A CONVERSAO FEZ ALGUMA COISA. Enquanto o produto gravava string, ela era identidade e este
    # numero era zero -- era o estado que a caracterizacao do commit anterior afirmava. Com o conserto
    # dentro, ela desfaz a especificacao de verdade, e zero aqui significaria que a fixture nao esta na
    # forma anterior coisa nenhuma: ela seria uma analise ATUAL, e a prova seguinte ficaria verde sem
    # comparar forma nenhuma.
    assert convertidas >= 8, (
        f"a conversao para a forma de 81b789b desfez {convertidas} especificacao(oes) de numero. Com "
        "o numero gravado como especificacao, ela tem de desfazer todas -- se ela desfaz zero, ou o "
        "produto voltou a gravar string, ou a conversao parou de achar."
    )
    folhas = _folhas_de_numero(doc)
    assert len(folhas) >= 8, (
        f"so {len(folhas)} folha(s) `num_*` gravada(s) na fixture; a base sintetica deixou de levar "
        "conclusao numerica, e a prova de regeneracao nao teria o que comparar"
    )
    fora = [(onde, nome, valor) for onde, nome, valor in folhas if not isinstance(valor, str)]
    assert not fora, f"folha(s) `num_*` que nao voltaram a forma de 81b789b: {fora[:5]}"


def test_a_regeneracao_sob_a_versao_nova_nao_muda_um_byte_do_resumo(analise_na_forma_anterior):
    """O EIXO: analise na forma anterior, REGERADA, com o resumo byte a byte igual ao de antes.

    Motivo esperado, se falhar: a regra nova escreve texto diferente da antiga para o mesmo dado. O
    erro aponta o formato, a posicao do no e os dois textos -- e e ai que se decide se a mudanca foi
    intencional (e vai para a secao "Mudancas em portugues" do corpo da PR) ou se e regressao.
    """
    service, analysis_id, raiz, _convertidas = analise_na_forma_anterior
    antes_doc = service._load(analysis_id)
    antes_texto = _texto_gravado(antes_doc)
    antes = _resumo(service, analysis_id, raiz / "antes", "antes")

    service.refresh(analysis_id)

    depois_doc = service._load(analysis_id)
    depois = _resumo(service, analysis_id, raiz / "depois", "depois")

    # A REGENERACAO ACONTECEU DE FATO: sem isto a igualdade abaixo seria igualdade de nada.
    assert depois_doc["negocio"]["versao"] == negocio.BUSINESS_VERSION, (
        f"`negocio` continuou na versao {depois_doc['negocio']['versao']}: a atualizacao nao "
        "regenerou a leitura, e esta prova nao mediu regeneracao nenhuma"
    )
    # E A VERSAO DOS DADOS NAO SUBIU. Ela aparece no resumo, dentro de `resumo.hash_da_fonte`, entao
    # uma versao nova mudaria um no por motivo do INSTRUMENTO e nao do produto. Com os mesmos dados e
    # os mesmos paineis, `_execute` nao regrava o resultado -- e e isto que se afirma aqui, em vez de
    # se supor.
    assert depois_doc["resultado"]["versao"] == antes_doc["resultado"]["versao"], (
        "a versao dos dados subiu na atualizacao; a comparacao passaria a ter um no diferente por "
        "construcao, e a prova precisaria de outro desenho"
    )

    for formato_ in ("docx", "pdf"):
        anteriores, atuais = antes[formato_], depois[formato_]
        assert len(anteriores) == len(atuais), (
            f"resumo.{formato_}: o resumo regerado tem {len(atuais)} no(s) e o anterior tem "
            f"{len(anteriores)}"
        )
        diferentes = [(posicao, a, b) for posicao, (a, b) in enumerate(zip(anteriores, atuais))
                      if a != b]
        assert not diferentes, (
            f"resumo.{formato_}: a regeneracao mudou {len(diferentes)} no(s) do resumo:\n"
            + "".join(f"  no {posicao}:\n    antes : {a!r}\n    depois: {b!r}\n"
                      for posicao, a, b in diferentes[:10])
        )

    # E O TEXTO GRAVADO tambem e byte a byte: ele e o que a porta de tras entrega a uma analise sem
    # irmao, e mudar o texto gravado mudaria o resumo de quem nao regenerar.
    depois_texto = _texto_gravado(depois_doc)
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


def test_a_forma_do_numero_gravado_depois_de_regenerar_e_a_declarada(analise_na_forma_anterior):
    """CARACTERIZACAO: que forma o numero gravado tem DEPOIS da regeneracao.

    Esta e a linha que INVERTE no commit que conserta: hoje `string`, depois `especificacao`. Sem ela,
    a prova de igualdade acima poderia estar verde porque a regeneracao reescreveu exatamente a mesma
    coisa -- e ai ela nao diria nada sobre a decisao do dono.

    Motivo esperado, se falhar: a forma do numero gravado mudou. Se foi o conserto, inverta a
    declaracao `FORMA_DO_NUMERO_GRAVADO` no mesmo commit.
    """
    service, analysis_id, _raiz, _convertidas = analise_na_forma_anterior
    service.refresh(analysis_id)
    folhas = _folhas_de_numero(service._load(analysis_id))
    assert folhas, "a analise regerada nao tem folha `num_*` nenhuma"
    formas = {_forma_do_numero(valor) for _onde, _nome, valor in folhas}
    assert formas == {FORMA_DO_NUMERO_GRAVADO}, (
        f"a forma do numero gravado depois de regenerar e {sorted(formas)} e esta declarada "
        f"{FORMA_DO_NUMERO_GRAVADO!r}.\n"
        + "".join(f"  {onde}.{nome} = {valor!r}\n" for onde, nome, valor in folhas[:8])
    )
