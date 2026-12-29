"""Golden dos documentos entregues ao cliente: o .docx E o PDF, texto por texto.

PARA QUE SERVE. O passo 5 do roteiro de i18n junta a formatacao de numero e de data num modulo
unico. A promessa dessa PR e "zero mudanca de comportamento em portugues", e promessa dessas so vale
com algo que MEDE o documento de verdade -- nao a funcao auxiliar, o arquivo que chega ao cliente.
Este modulo grava a sequencia ordenada de texto dos DOZE entregaveis -- tres bases sinteticas, cada
uma com relatorio e dossie, cada um em Word e em PDF -- a partir de `27d43df`, e o teste compara
depois.

POR QUE O PDF TAMBEM, e nao so o .docx como o plano dizia. O PDF e entregue ao cliente igual ao
Word -- `service.build_report` e `service.export_dossier` aceitam os dois formatos, e o cliente
escolhe. Golden que cobre so um dos dois deixa metade da entrega sem rede, e a metade descoberta e
justamente a que o cliente mais abre.

E O PDF ENTRA SEM DEPENDENCIA NOVA. `tests/test_relatorio_auditoria.py` registra que o projeto nao
tem `pypdf` e nao ganha dependencia por causa de teste, e isso continua valendo: o extrator aqui e
biblioteca padrao (`zlib`, `base64`, `re`). Ele funciona porque os dois documentos usam apenas as
fontes base do PDF (Helvetica e Courier, veja `report.build_pdf` e `audit_report.build_audit_pdf`),
entao as strings do fluxo de conteudo sao texto literal em WinAnsi, e nao indice de glifo de fonte
embutida.
O dia em que alguem registrar uma fonte TrueType, o extrator para de ler texto -- e e por isso que
os pisos de cegueira abaixo existem.

COMPARACAO CEGA CONCORDA COM TUDO, e e esse o defeito que esta serie ja pagou. Um extrator que
deixe de achar nos devolve lista vazia, lista vazia e igual a lista vazia, e o golden fica VERDE com
o documento inteiro trocado. Entao a comparacao vem com CINCO pisos, e cada um e medido. Os quatro
primeiros sao os do plano; o quinto nasceu junto com a mascara do hash e SOBREVIVEU a ela: a mascara
saiu quando o hash passou a reproduzir, e o piso virou a exigencia de que o hash esteja mesmo ali,
inteiro, um por dossie e nenhum no relatorio:

  1. PISO DE NOS: cada documento tem de render pelo menos a contagem declarada em `PISOS`.
  2. CELULA DE TABELA: uma string que so existe dentro de uma tabela. Extrator que pare de descer
     em `w:tbl` (ou que deixe de ler as `Paragraph` de dentro das `Table` do PDF) perde as tabelas
     inteiras -- e o relatorio E quase todo tabela.
  3. CABECALHO: uma string do bloco de abertura (capa, titulo, "Emitido em"). No PDF ela e desenhada
     por `on_cover`, fora do fluxo normal da historia; no Word ela e o inicio do corpo.
  4. RODAPE: uma string do rodape. No Word o rodape vive em `word/footer1.xml`, uma PARTE separada
     do pacote: extrator que leia so `word/document.xml` passaria verde com a assinatura e o tema do
     rodape (`report._save_docx`) inteiramente trocados. No PDF ele e desenhado por `on_page`.
  5. O HASH DO DOSSIE ESTA NA COMPARACAO: um item por dossie e nenhum no relatorio, com os 64
     digitos conferidos. A comparacao nao deixa passar nada -- a mascara que escondia o `sha256`
     saiu quando a causa dela foi consertada, pelo motivo medido mais abaixo. O piso existe porque
     hash que sumisse do documento faria a comparacao concordar sem comparar o selo.

E a exigencia de ancora e MEDIDA por parte, nao escrita a mao: o teste
`test_toda_parte_que_rende_texto_tem_ancora_declarada` le o pacote, pergunta a cada parte se ela rende
texto, e cobra ancora de toda parte que renda. Medido em
`27d43df`, os dois .docx tem `word/document.xml` e `word/footer1.xml` e NAO tem nenhuma
`word/header*.xml` -- o dia em que o Word ganhar cabecalho de pagina, a exigencia aparece sozinha e
o golden fica vermelho ate alguem escrever a ancora. Dado escrito por arquivo ("este nao tem
cabecalho") voltaria a ser lista a mao, e continuaria dizendo que nao tem.

O QUE FICA FORA DA COMPARACAO, declarado:

  - `docProps/`: carrega titulo, autor e a data de criacao do pacote. A data muda a cada execucao,
    e comparar o que muda sozinho treina quem le a reprovar por ruido.
  - os PNG dos graficos (`word/media/*.png` e as imagens do PDF). Texto de eixo e de rotulo de
    grafico e DESENHADO pelo matplotlib dentro do PNG -- `report.fatia_da_rosca` escreve o percentual
    da fatia da rosca, e `report._chart` formata os eixos. Nada disso e no de
    texto nem string de fluxo de conteudo, e nenhum extrator de texto o alcanca. Fica fora, DITO
    aqui, e com caso proprio no inventario da varredura.
  - o relogio, o identificador e a data do arquivo: congelados por `congelar` e por
    `_congelar_arquivo`. Sem os tres, o documento muda sozinho a cada execucao.
"""

from __future__ import annotations

import base64
import itertools
import os
import random
import re
import uuid
import zlib
from datetime import date, datetime, timezone
from pathlib import Path
from typing import NamedTuple
from xml.etree import ElementTree

from safe_analytics import (acompanhamento, audit, audit_report, evidence, exportacao, jornada,
                            mensagens, relogio, report, service as modulo_service)

# Os idiomas que o golden compara. Veja `sufixo_do_idioma` para o porque de o padrao nao ter sufixo.
IDIOMAS_DO_GOLDEN = mensagens.IDIOMAS_DISPONIVEIS

RAIZ = Path(__file__).resolve().parents[1]
PASTA_GOLDEN = Path(__file__).resolve().parent / "golden"

# O commit de onde o golden foi gravado. Escrito aqui porque golden sem origem e numero sem
# procedencia: quem le depois nao tem como saber se o arquivo descreve o comportamento de antes da
# mudanca ou o de depois dela.
COMMIT_DE_ORIGEM = "27d43df"

# E a origem do golden do RESUMO EXECUTIVO, que entrou depois. Ele nao pode dizer `27d43df`: o resumo
# nunca esteve no golden ate esta rodada, entao o arquivo dele descreve o comportamento de HOJE, e nao
# o de antes da serie. Que esta PR nao mudou o texto do resumo esta provado por outro instrumento --
# geracao antes/depois dos vinte entregaveis, zero divergencias --, e nao por este arquivo.
COMMIT_DE_ORIGEM_DO_RESUMO = "6ff47ea+"

FRASE = "frase-de-teste-123"
NOME = "PESSOA_SINTETICA_Z"

# Relogio congelado. Escolhido com dia > 12 de proposito: com dia <= 12, `%d/%m/%Y` e `%m/%d/%Y`
# produzem data valida nos dois, e um erro de ordem passaria como data plausivel. Com dia 31, a
# forma de en-US fica obviamente errada se alguem trocar a convencao sem querer.
MOMENTO = datetime(2026, 12, 31, 23, 45, 7)


def _congelar_arquivo(caminho: Path) -> Path:
    """Prende a data de modificacao do arquivo sintetico.

    MEDIDO pelo proprio golden, e nao previsto: `audit_checks._file_entry` grava a data de modificacao da
    FONTE dentro do dossie ("modificado_em"), e ela e a hora em que o teste escreveu o CSV. Sem isto,
    os seis dossies divergiam a cada execucao num campo que nao tem nada a ver com formatacao -- e
    teste que falha por ruido acaba desligado, nao consertado. O congelamento do `datetime.now()` nao
    cobre este caso: a hora vem do sistema de arquivos, nao do relogio do processo.
    """
    marca = MOMENTO.replace(tzinfo=timezone.utc).timestamp()
    os.utime(caminho, (marca, marca))
    return caminho


class _Congelado(datetime):
    """`datetime` com `now()` preso em `MOMENTO`, para o "Emitido em" nao mudar a cada execucao."""

    @classmethod
    def now(cls, tz=None):  # noqa: D102
        return MOMENTO.replace(tzinfo=timezone.utc).astimezone(tz) if tz is not None else MOMENTO


# Os modulos que estampam hora no que e entregue, DIRETA ou INDIRETAMENTE. Lista USADA pela funcao
# que congela e CONFERIDA pelo teste contra o fonte. Os tres ultimos entraram
# porque o golden os encontrou, um de cada vez, e nenhum estava na lista do plano:
#
#   - `audit.py`: o dossie IMPRIME a trilha (secao 11, uma linha por evento, com a hora).
#   - `evidence.py`: grava `gerado_em`, que NAO aparece no texto mas entra no `sha256` do dossie -- e o
#     `sha256` aparece ("Hash deste dossie: ..."). Hora que nao se le muda hash que se le.
#   - `acompanhamento.py`: carimba a hora dos alertas de variacao, que entram no dossie.
#
# Congelar uma camada so revela a seguinte, e por isso a lista nao e escrita a mao: o teste
# `test_o_relogio_esta_congelado_e_todo_modulo_de_entrega_entra` a confere contra o fonte.
# `relogio` vem PRIMEIRO porque ele e a FONTE: desde o conserto do instante carimbado, todo relogio
# do produto passa por `relogio.agora`, entao congelar este modulo congela a cadeia inteira em vez
# de congelar sete pontas. Os outros sete continuam na lista porque cada um estampa a propria hora
# com `datetime.now()` direto, e a lista deixa de ser "quem eu lembrei" so quando cada um deles
# tambem passar pela fonte -- o inventario que cobra isso esta em `tests/test_relogio_do_produto.py`.
MODULOS_COM_RELOGIO = (relogio, report, audit_report, exportacao, jornada, audit, evidence, acompanhamento)


def congelar(monkeypatch) -> None:
    """Prende as TRES fontes de variacao do documento: relogio, identificador e data do arquivo.

    A terceira (a data de modificacao da fonte) fica em `_congelar_arquivo`, chamada pelos geradores de
    base. As duas daqui:

      - RELOGIO: `service._now` e o `datetime` dos modulos que estampam hora no que e entregue.
      - IDENTIFICADOR: `uuid.uuid4`. Os ids de analise e de foco sao aleatorios, e a TRILHA de
        auditoria encadeia um hash sobre o conteudo de cada evento -- que inclui o id. Sem congelar,
        os seis dossies divergiam na secao 11 num hash que nao tem nada a ver com formatacao. Achado
        pelo proprio golden, uma camada depois do relogio: congelar a hora so revelou a proxima fonte.

    O CONTADOR E UM SO PARA A EXECUCAO INTEIRA, E ISSO TORNA A ORDEM PARTE DO DOCUMENTO -- achado da
    PR C, medido pelo proprio golden e nao previsto por ninguem. O id da analise entra na trilha de
    auditoria, a trilha e encadeada por hash, e o hash sai impresso no dossie: construir uma analise A
    MAIS, ou construi-las em outra ordem, muda o `sha256` de dossies que nao mudaram uma palavra.
    Quando a PR C acrescentou a analise inglesa, os dossies portugueses ficaram vermelhos -- arquivos
    que esta PR nao deveria poder tocar.

    A SAIDA NAO FOI REINICIAR O CONTADOR POR ANALISE, e a tentativa esta registrada porque ela parecia
    a limpa: reiniciar torna o id independente da ordem, mas MUDA a sequencia que os trinta goldens ja
    gravados usaram (na execucao continua, a segunda base comeca onde a primeira parou), e ai o
    conserto regravaria o portugues -- exatamente o que o aceite (b) proibe.

    A saida foi a ORDEM: os entregaveis do idioma padrao sao construidos PRIMEIRO, todos, e so depois
    os traduzidos. Assim a sequencia de ids que o portugues consome e identica a de antes da PR C, e o
    ingles consome o que vem depois. Veja `montar_documentos`.
    """
    monkeypatch.setattr(modulo_service, "_now", lambda: MOMENTO.replace(tzinfo=timezone.utc))
    for modulo in MODULOS_COM_RELOGIO:
        monkeypatch.setattr(modulo, "datetime", _Congelado)
    contador = itertools.count(1)
    monkeypatch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(contador), version=4))


# ---------------------------------------------------------------------------------------------
# As tres bases sinteticas. Nenhum dado real, e nenhuma vem de arquivo: sao geradas por semente
# fixa, para o golden ser o mesmo em qualquer maquina.
# ---------------------------------------------------------------------------------------------

def base_vendas(caminho: Path, linhas: int = 1200) -> Path:
    """Dinheiro, data e grupo: exercita milhar, duas casas, serie mensal e projecao."""
    rng = random.Random(11)
    saida = ["id;nome_cliente;canal;receita;custo;dia"]
    for i in range(1, linhas + 1):
        canal = "Web" if i % 2 else "Loja"
        centro = 300 if canal == "Web" else 100
        receita = rng.gauss(centro, 20)
        mes = i % 24
        saida.append(f"{i};{NOME}{i};{canal};{receita:.2f};{receita * 0.6 + rng.gauss(0, 3):.2f};"
                     f"{date(2023 + mes // 12, mes % 12 + 1, rng.randint(1, 28))}")
    caminho.write_text("\n".join(saida), encoding="utf-8")
    return _congelar_arquivo(caminho)


def base_qualidade(caminho: Path, linhas: int = 900) -> Path:
    """Celula vazia e coluna correlacionada: exercita percentual de completude e coeficiente."""
    rng = random.Random(23)
    saida = ["id;regiao;receita;desconto;entrega;dia"]
    for i in range(1, linhas + 1):
        regiao = ("Norte", "Sul", "Leste")[i % 3]
        receita = rng.gauss(500, 80)
        # Uma em cada sete celulas de desconto fica vazia: taxa de nulos visivel no documento.
        desconto = "" if i % 7 == 0 else f"{receita * 0.08 + rng.gauss(0, 2):.2f}"
        mes = i % 18
        saida.append(f"{i};{regiao};{receita:.2f};{desconto};{rng.randint(1, 40)};"
                     f"{date(2024 + mes // 12, mes % 12 + 1, rng.randint(1, 28))}")
    caminho.write_text("\n".join(saida), encoding="utf-8")
    return _congelar_arquivo(caminho)


def base_pequena(caminho: Path, linhas: int = 120) -> Path:
    """Poucas linhas e medida entre -1 e 1: exercita grupo pequeno e numero sem milhar."""
    rng = random.Random(37)
    saida = ["id;setor;indice;itens;dia"]
    for i in range(1, linhas + 1):
        setor = ("A", "B", "C", "D", "E", "F")[i % 6]
        mes = i % 12
        saida.append(f"{i};{setor};{rng.uniform(-1, 1):.4f};{rng.randint(1, 9)};"
                     f"{date(2025, mes + 1, rng.randint(1, 28))}")
    caminho.write_text("\n".join(saida), encoding="utf-8")
    return _congelar_arquivo(caminho)


def base_negocio(caminho: Path, linhas: int = 1400) -> Path:
    """Venda com nome de coluna comum e um SALTO de ~150x entre a janela recente e a do ano anterior.

    POR QUE ESTA BASE EXISTE. Ela fecha no golden o A1 da auditoria, que antes so tinha prova por
    raciocinio. As outras tres bases deixam a coluna "Meses recentes" do relatorio em `-` (medido), e e
    por isso que o agrupamento ligado por engano em `report._change_cell` atravessou doze entregaveis.

    E ela nao escreve painel nenhum a mao: os nomes de coluna (`pedido_id`, `cliente_id`, `valor_venda`,
    `data_venda`) sao os que `negocio.detect_roles` reconhece, entao `service._update_business` poe os
    indicadores de negocio sozinho e `negocio.indicator` liga `visual["comparacao"]` em cada um. E o
    caminho que QUALQUER CSV de venda segue -- foi assim que a auditoria o reproduziu.

    O salto: os tres meses mais recentes valem ~150x os de um ano antes, o que da variacao relativa de
    quatro digitos (`+14xxx,x%`) -- acima do limiar de 999,95 em que o agrupamento aparece.
    """
    rng = random.Random(53)
    saida = ["pedido_id;cliente_id;produto;categoria;valor_venda;data_venda"]
    hoje = MOMENTO.date()
    for i in range(1, linhas + 1):
        # 24 meses para tras a partir do mes anterior ao do relogio congelado.
        meses_atras = i % 24
        ano = hoje.year - (1 if hoje.month - 1 - meses_atras % 12 <= 0 and meses_atras >= hoje.month else 0)
        mes = (hoje.month - 1 - meses_atras) % 12 + 1
        ano = hoje.year + ((hoje.month - 1 - meses_atras) // 12)
        # Os tres meses mais recentes carregam o salto.
        salto = 150.0 if meses_atras < 3 else 1.0
        valor = rng.gauss(1.3, 0.2) * salto
        saida.append(f"{10000 + i};C-{rng.randint(1, 120):04d};"
                     f"{('Alfa', 'Beta', 'Gama')[i % 3]};{('Linha A', 'Linha B')[i % 2]};"
                     f"{max(valor, 0.05):.2f};{date(ano, mes, rng.randint(1, 28))}")
    caminho.write_text("\n".join(saida), encoding="utf-8")
    return _congelar_arquivo(caminho)


# OS NOMES NAO TEM ESPACO de proposito, e isso e medida e nao estilo: com `"Tipo A"`, o extrator de
# PDF devolvia `'Tipo'` e `'B'` em nos separados (o texto quebrou de linha no meio do valor), e (P1)
# classifica PEDACO -- `'B'` tem um caractere e fica abaixo do piso de quatro da classe de dado do
# cliente, entao o pedaco aparecia como texto sem classe. Afrouxar o piso de (P1) para caber seria
# baixar uma guarda existente para acomodar uma base nova; trocar o nome da categoria resolve sem
# tocar em pino nenhum.
# E NAO TEM DIGITO, pelo mesmo tipo de motivo: com `"CAT01"`, (P1) tirava `01` do pedaco como NUMERO
# (a substituicao de numero roda antes da de valor do cliente, de proposito -- veja o comentario de
# `classificar`) e sobrava `CAT`, que nao casa com valor nenhum da base. De novo: a saida e escolher um
# valor sintetico que nao cai na armadilha, e nao mexer na ordem de uma particao que ja esta medida.
CATEGORIAS_DA_QUINTA = ("CATALFA", "CATBETA", "CATGAMA", "CATDELTA", "CATEPSILON", "CATZETA",
                        "CATETA", "CATTETA", "CATIOTA")


def base_categorias(caminho: Path, linhas: int = 1300) -> Path:
    """Nove categorias e identificacao preenchida: a base que ALCANCA os dois sitios de juncao.

    POR QUE ELA EXISTE, medido antes de ela existir: as quatro bases acima nao imprimem NENHUM dos dois
    sitios que montam prosa a partir de lista -- zero ocorrencias de "As 5 maiores de" (negocio
    `_categories`, que exige cinco grupos com valor e aqui elas tem duas categorias) e zero de
    "Analista:" (report `_credit_lines`, que so sai com `identificacao` preenchida, e o golden nunca
    preenchia). Os dois chegam ao relatorio E ao resumo; sem esta base, a juncao por chave de catalogo
    entrava sem nenhum entregavel comparado que a imprimisse.

    Totais ESTRITAMENTE decrescentes por categoria, de proposito: com empate o DuckDB devolve ora uma
    ora outra ordem, e caso que muda sozinho acaba desligado em vez de consertado -- foi o que
    aconteceu com tres bases desta serie.
    """
    rng = random.Random(97)
    saida = ["pedido_id;cliente_id;categoria;valor_venda;data_venda"]
    hoje = MOMENTO.date()
    for i in range(1, linhas + 1):
        indice = i % len(CATEGORIAS_DA_QUINTA)
        valor = (len(CATEGORIAS_DA_QUINTA) - indice) * 3.0 + indice * 0.17
        meses_atras = i % 18
        mes = (hoje.month - 1 - meses_atras) % 12 + 1
        ano = hoje.year + ((hoje.month - 1 - meses_atras) // 12)
        saida.append(f"{20000 + i};C-{rng.randint(1, 90):04d};{CATEGORIAS_DA_QUINTA[indice]};"
                     f"{valor:.2f};{date(ano, mes, rng.randint(1, 28))}")
    caminho.write_text("\n".join(saida), encoding="utf-8")
    return _congelar_arquivo(caminho)


# ---------------------------------------------------------------------------------------------
# A SEXTA BASE: analise por CAMPO COMUM (`tipo: cruzamento`), a superficie do passo 7 que o golden
# nunca cobriu.
#
# POR QUE ELA EXISTE, medido antes de ela existir: as cinco bases acima sao todas `tipo: arquivo`, e
# com isso NENHUM dos vinte e seis entregaveis do golden passava por `nivel.level_reading`,
# `nivel.size_note`, `nivel.within_reading` nem `nivel.level_labels` -- a analise por nivel entregava
# conclusao, limites e rotulo de coluna sem um unico byte comparado. Medido nesta base: tres
# conclusoes (uma de sentido positivo e duas de sentido oposto), o intervalo de 95%, o ramo "a relacao
# continua" de `within_reading` e o ramo "a relacao se mantem" da robustez.
#
# ELA E `tipo: cruzamento`, e por isso `construir` devolve o DESCRITOR DA FONTE e nao um caminho: a
# analise por nivel tem quatro arquivos e uma configuracao de chave, e nao ha "um CSV" para apontar.
# Veja `construir_analise`.
#
# AS QUATRO FONTES: `cadastro` da o nome e a UF do lugar (e por isso existe -- sem ela nao ha
# `municipio_nome` nem `municipio_uf`, e os ramos de UF de `within_reading` nem rodam), e `escola`,
# `saude` e `transporte` dao UMA medida cada, de origens diferentes, que e o que `choose_measures`
# precisa para formar par entre fontes.
#
# OS NOMES DE LUGAR NAO TEM ESPACO NEM DIGITO, pela mesma licao medida de `CATEGORIAS_DA_QUINTA`: com
# espaco o extrator de PDF devolve o valor partido em dois nos, e com digito a classificacao de (P1)
# tira o digito como NUMERO antes de reconhecer o valor da base.
#
# A CONTAGEM DE REGISTROS POR LUGAR E DESCASADA ENTRE AS FONTES de proposito (`escola` por `n % 2`,
# `saude` por `n % 3`): com a mesma contagem nas duas, as colunas de registro ficam identicas e a
# correlacao entre elas sai 1,0 -- um par degenerado tomaria o lugar do par de MEDIDA na leitura. E os
# dois patamares (32 e 4; 31 e 5) existem para o ramo de ROBUSTEZ: ele so roda quando o numero de
# lugares com 30 registros ou mais em cada fonte e pelo menos 30 e MENOR que o total (medido: 30 de 90).
LUGARES_DA_SEXTA = 90
# Dez radicais sem acento, combinados dois a dois: noventa nomes distintos sem espaco e sem digito.
RADICAIS_DO_LUGAR = ("ALFA", "BETA", "GAMA", "DELTA", "EPSILON", "ZETA", "ETA", "TETA", "IOTA", "KAPA")
UFS_DA_SEXTA = ("SP", "MG", "BA")


def base_nivel(caminho: Path) -> dict:
    """Quatro fontes cruzadas por municipio. Devolve o DESCRITOR da fonte, nao um caminho.

    Os arquivos sao escritos ao lado de `caminho` (que serve so de pasta de destino, como nas outras
    bases), e cada um e congelado em data de modificacao pelo mesmo motivo das demais.
    """
    pasta = caminho.parent
    rng = random.Random(71)
    cadastro, escola, saude, transporte = [], [], [], []
    for n in range(LUGARES_DA_SEXTA):
        codigo = f"35{n:04d}0"
        nome = "MUN" + RADICAIS_DO_LUGAR[n % 10] + RADICAIS_DO_LUGAR[(n // 10) % 10]
        cadastro.append([codigo, nome, UFS_DA_SEXTA[n % 3]])
        nota = 400 + n * 2.0 + rng.gauss(0, 30)
        gasto = 100 + n * 1.3 + rng.gauss(0, 22)
        espera = 60 - n * 0.4 + rng.gauss(0, 9)
        for _ in range(32 if n % 2 == 0 else 4):
            escola.append([codigo[:6], f"{nota + rng.gauss(0, 10):.1f}"])
        for _ in range(31 if n % 3 != 2 else 5):
            saude.append([codigo, f"{gasto + rng.gauss(0, 7):.1f}"])
        for _ in range(6 + n % 5):
            transporte.append([codigo, f"{espera + rng.gauss(0, 4):.1f}"])

    def gravar_fonte(arquivo: str, cabecalho: list[str], linhas: list[list]) -> str:
        alvo = pasta / arquivo
        corpo = [";".join(cabecalho)] + [";".join(str(valor) for valor in linha) for linha in linhas]
        alvo.write_text("\n".join(corpo), encoding="utf-8")
        return str(_congelar_arquivo(alvo))

    tabelas = [
        {"apelido": "cadastro", "caminho": gravar_fonte(
            "nivel-cadastro.csv", ["codigo_ibge", "nome_municipio", "sigla_uf"], cadastro)},
        {"apelido": "escola", "caminho": gravar_fonte(
            "nivel-escola.csv", ["municipio", "nota"], escola)},
        {"apelido": "saude", "caminho": gravar_fonte(
            "nivel-saude.csv", ["codigo_ibge", "gasto"], saude)},
        {"apelido": "transporte", "caminho": gravar_fonte(
            "nivel-transporte.csv", ["codigo_ibge", "espera"], transporte)},
    ]
    # `escola` liga pelo codigo de SEIS digitos e as outras por SETE: o normalizador `ibge6` existe
    # para isso, e a base o exercita de verdade em vez de so declara-lo.
    nivel = {"nome": "municipio", "fontes": [
        {"apelido": "cadastro", "colunas": ["codigo_ibge"], "normalizacao": "ibge6",
         "rotulos": {"nome": "nome_municipio", "uf": "sigla_uf"}},
        {"apelido": "escola", "colunas": ["municipio"], "normalizacao": "ibge6"},
        {"apelido": "saude", "colunas": ["codigo_ibge"], "normalizacao": "ibge6"},
        {"apelido": "transporte", "colunas": ["codigo_ibge"], "normalizacao": "ibge6"},
    ]}
    return {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}


class Base(NamedTuple):
    """Uma base do golden: como construir, o que mascarar, o que perguntar e o que entra na comparacao.

    `perguntas` e `documentos` entraram com a quarta base. A pergunta salva e o que faz o tamanho de
    efeito chegar ao relatorio (o A2); e `documentos` existe porque uma base pode ter um entregavel
    instavel por motivo alheio a formatacao -- e ai o certo e dizer QUAL entregavel entra, com o motivo,
    em vez de deixar o golden intermitente ou de perder a base inteira.
    """

    nome: str
    # `construir(caminho)` devolve UM de dois: o `Path` do CSV (base `tipo: arquivo`) ou o DESCRITOR
    # da fonte ja montado (base `tipo: cruzamento`, que tem varios arquivos e uma configuracao de
    # chave, e por isso nao tem "um CSV" para apontar). Quem traduz os dois e `construir_analise`.
    construir: object
    mascaras: dict
    perguntas: tuple = ()
    documentos: tuple = ("relatorio", "dossie", "resumo")
    motivo_do_recorte: str = ""
    # A identificacao e gravada ANTES da criacao da analise: `service.build_report` monta o tema a
    # partir de `doc["identificacao"]`, que `create` copia da identificacao do cofre. Sem ela, a linha
    # de credito do analista nao e impressa em entregavel nenhum.
    identificacao: tuple = ()


# As bases do golden. As tres primeiras vieram com o golden; a quarta entrou na rodada 2, depois de a
# auditoria mostrar que as tres nao alcancavam dois sitios que mudam o portugues entregue; a sexta
# entrou no passo 7 porque as cinco anteriores sao todas `tipo: arquivo` e nenhuma delas passa por
# `nivel.py`.
BASES = (
    Base("vendas", base_vendas, {"nome_cliente": "mascarar"}),
    Base("qualidade", base_qualidade, {}),
    Base("pequena", base_pequena, {}),
    # A quarta base fecha, NO GOLDEN, o A1 e o A2 da auditoria -- que antes so tinham prova por
    # raciocinio e por caso unitario. Medido nela: "Faturamento no periodo" e "Ticket medio por pedido"
    # imprimem `+14774,7%` e `+14632,3%` na coluna "Meses recentes", e a pergunta salva imprime
    # `variação (%) 3670,764` na linha de evidencia -- os dois no regime de quatro digitos em que o
    # agrupamento aparece.
    #
    # SO O RELATORIO entra: o dossie desta base tem empate de ordenacao no painel "Ticket medio por
    # pedido" e recebe diagnostico de reprodutibilidade diferente a cada execucao. Isso nao tem nada a
    # ver com formatacao, e por isso o recorte esta declarado aqui e conferido por teste, em vez de a
    # base inteira ficar de fora (perdendo o A1 e o A2) ou de o golden virar intermitente.
    Base("negocio", base_negocio, {},
         perguntas=({"tipo": "variacao", "medida": {"funcao": "soma", "coluna": "valor_venda"},
                     "grupo": "categoria", "data": "data_venda"},),
         documentos=("relatorio", "resumo"),
         motivo_do_recorte="o dossie tem empate de ordenacao no painel 'Ticket medio por pedido' e "
                           "recebe diagnostico de reprodutibilidade diferente a cada execucao, por "
                           "motivo alheio a formatacao"),
    # A quinta base fecha os dois sitios de JUNCAO -- `negocio._categories` e `report._credit_lines` --
    # que nenhuma das quatro acima imprime. Veja `base_categorias` para a medida que a justifica.
    #
    # SO O RELATORIO E O RESUMO entram: medido nos dossies das quatro bases acima, o dossie nao imprime
    # nem a linha de credito do analista nem a frase das categorias lideres -- ele nao acrescenta
    # alcance nenhum para o que esta base existe para alcancar, e cada dossie custa ~1.100 itens de
    # golden gravado.
    Base("categorias", base_categorias, {},
         documentos=("relatorio", "resumo"),
         identificacao=(("analista", NOME), ("empresa", "EMPRESA_SINTETICA_Y"),
                        ("cargo", "CARGO_SINTETICO_X"), ("contato", "CONTATO_SINTETICO_W")),
         motivo_do_recorte="o dossie nao imprime nenhum dos dois sitios de juncao que esta base existe "
                           "para alcancar (medido: zero ocorrencias de 'Analista:' e de 'As 5 maiores "
                           "de' nos seis dossies do golden), entao ele custaria ~1.100 itens gravados "
                           "sem acrescentar alcance"),
    # A SEXTA BASE e a unica `tipo: cruzamento` do golden, e e ela que poe a ANALISE POR NIVEL dentro
    # da comparacao byte a byte. Veja `base_nivel` para a medida que a justifica e para o porque de
    # cada escolha dos dados sinteticos.
    #
    # SO O RELATORIO E O RESUMO entram, e o motivo e de SOBREPOSICAO e nao de instabilidade: o texto de
    # nivel que o dossie imprime -- as tres conclusoes e o limite de pessoas -- JA esta preso pelo
    # relatorio E pelo resumo desta mesma base, e o aviso de tamanho nao aparece nele. O dossie
    # repetiria texto ja comparado, por um custo em itens gravados da ordem do dossie das outras bases.
    #
    # O MOTIVO E DE FORMA, E NAO DE NUMERO, e isso e conserto da rodada 1 da auditoria. A primeira
    # versao deste bloco citava TRES contagens de item como medidas (o .docx, o PDF e o total), e o
    # auditor remediu as tres com o MESMO extrator e obteve valores diferentes: numero apresentado como
    # medido que nao reproduz, em prosa de repositorio publico, sem nenhum instrumento que o re-derive.
    # As duas grandezas justificavam exatamente a mesma exclusao, entao o numero SAIU do texto vivo em
    # vez de ganhar instrumento -- a razao que decide e a SOBREPOSICAO, e ela e conferivel sem contar
    # item nenhum. Numero que nao diz de que arvore saiu envelhece calado; este nao precisa existir.
    Base("nivel", base_nivel, {},
         documentos=("relatorio", "resumo"),
         motivo_do_recorte="o texto de nivel que o dossie imprime -- as tres conclusoes e o limite de "
                           "pessoas -- ja esta preso pelo relatorio e pelo resumo desta mesma base, e o "
                           "aviso de tamanho nao aparece nele; o dossie repetiria texto ja comparado "
                           "por um custo em itens gravados da ordem do dossie das outras bases"),
)


# ------------------------------------------------------------------------------------------------
# OS IDIOMAS QUE O GOLDEN COMPARA, DERIVADOS DO QUE O PRODUTO OFERECE
#
# `mensagens.IDIOMAS_DISPONIVEIS` e a fonte, e nao uma lista daqui: idioma que o produto OFERECE e que
# nenhum entregavel comparado alcanca e furo, e com a derivacao ele entra cobrando golden sozinho, no
# mesmo commit em que o catalogo dele fica completo. Lista propria aqui separaria as duas coisas em
# silencio -- o produto ofereceria `de-DE` e o golden continuaria verde sem um unico documento nele.
#
# SO O RESUMO SAI TRADUZIDO, e isso e o recorte do passo 7, declarado: o relatorio completo nao foi
# migrado para o catalogo e um golden dele em ingles seria quatro quintos portugues, prendendo a
# queda de `t()` em vez do texto traduzido. O dossie nem imprime a superficie do resumo. Os dois saem
# no passo 8, e ate la o que prende o portugues deles sao os 30 entregaveis de sempre.
DOCUMENTOS_TRADUZIDOS = ("resumo",)


def sufixo_do_idioma(idioma: str) -> str:
    """O sufixo do nome de arquivo para este idioma. VAZIO no padrao, e e por isso que ele e vazio.

    Os trinta goldens portugueses tem de manter o nome BYTE A BYTE -- renomea-los seria regravar o
    golden inteiro para acomodar um idioma novo, e o aceite (b) desta serie e que o portugues nao se
    regrava. Entao o padrao nao ganha sufixo e os outros ganham o PRIMEIRO pedaco do codigo (`en-US`
    -> `-en`), derivado do codigo e nao escrito ao lado dele.
    """
    return "" if idioma == mensagens.IDIOMA_PADRAO else f"-{idioma.split('-')[0].lower()}"


def nome_do_entregavel(base: str, documento: str, formato_: str, idioma: str) -> str:
    """O nome de um entregavel no golden. A UNICA forma de montar esse nome, e por isso ela e funcao.

    Com o nome montado em cada sitio por f-string, um sitio que esquecesse o sufixo compararia o
    entregavel ingles com o arquivo portugues -- e a comparacao passaria a medir idioma nenhum.
    """
    return f"{base}-{documento}{sufixo_do_idioma(idioma)}.{formato_}"


def entregaveis_do_golden() -> tuple[str, ...]:
    """Todo entregavel do golden, DERIVADO de bases x documentos x formatos x idiomas.

    Nunca lista de nomes: base nova, documento novo ou IDIOMA novo entram aqui sozinhos, e e isso que
    faz o golden crescer junto com o produto em vez de ficar para tras em silencio.
    """
    nomes = []
    for base in BASES:
        for documento in base.documentos:
            for formato_ in ("docx", "pdf"):
                for idioma in IDIOMAS_DO_GOLDEN:
                    if idioma != mensagens.IDIOMA_PADRAO and documento not in DOCUMENTOS_TRADUZIDOS:
                        continue
                    nomes.append(nome_do_entregavel(base.nome, documento, formato_, idioma))
    return tuple(nomes)


def construir_analise(raiz: Path, base: "Base", idioma: str = ""):
    """A analise de UMA base do golden, pelo caminho do produto. Devolve `(service, id, pasta)`.

    POR QUE ISTO E UMA FUNCAO, e nao o corpo do laco de `montar_documentos`: desde o passo 7 ha DOIS
    consumidores desta construcao -- o golden, que compara os entregaveis dela com os bytes gravados, e
    a testemunha de regeneracao, que precisa da MESMA analise para poder comparar o documento regerado
    com o golden COMMITADO. Dois caminhos de construcao, ainda que iguais no dia em que sao escritos,
    deixariam a testemunha comparar o documento de uma analise com o golden de outra -- e ai ela
    reprovaria por diferenca de construcao, nao de regeneracao, e a pessoa seguinte afrouxaria a
    comparacao em vez de consertar a duplicacao.

    O relogio tem de estar congelado ANTES desta chamada: a hora entra no documento.
    """
    from safe_analytics.service import Service
    from safe_analytics.vault import Vault

    pasta = raiz / base.nome
    pasta.mkdir(parents=True, exist_ok=True)
    service = Service(pasta / "drive" / "workspace")
    service.vault = Vault.create(service.workspace, FRASE)
    if base.identificacao:
        service.save_identity(dict(base.identificacao))
    origem = base.construir(pasta / "base.csv")
    # DUAS FORMAS, e a distincao e do CONSTRUTOR e nao um campo a mais na tabela: base de arquivo
    # devolve o caminho do CSV, base de cruzamento devolve o descritor inteiro (tabelas mais chave).
    # Um campo "tipo" na `Base` seria uma segunda fonte para a mesma escolha, e o construtor ja a diz.
    fonte = origem if isinstance(origem, dict) else {"tipo": "arquivo", "caminho": str(origem)}
    # O NOME DA ANALISE E O MESMO NOS DOIS IDIOMAS, e isso e decisao e nao descuido. Ele e DADO
    # AUTORAL -- o usuario o escolhe ao criar a analise -- e nao texto do produto: traduzi-lo seria
    # defeito, porque "Vendas Q4 Nordeste" tem de sair assim no relatorio em ingles. E usar o MESMO
    # nome nos dois lados e o que faz a comparacao medir idioma: com nomes diferentes, parte da
    # diferenca entre o entregavel PT e o EN seria o nome, e nao a traducao.
    doc = service.create(base.nome.capitalize(), fonte, base.mascaras,
                         idioma=idioma or None)
    if doc.get("focos"):
        service.choose_focus(doc["id"], [doc["focos"][0]["id"]])
    for pergunta in base.perguntas:
        # A pergunta salva e o que leva o tamanho de efeito ao relatorio: `report._evidence_line`
        # so e chamado para investigacao guardada com `no_relatorio`.
        service.ask(doc["id"], pergunta)
    service.generate_dossier(doc["id"])
    return service, doc["id"], pasta


def montar_documentos(raiz: Path) -> dict[str, Path]:
    """Gera os quatro entregaveis para cada base. Devolve {nome do golden: arquivo no disco}.

    O relogio tem de estar congelado ANTES desta chamada: a hora entra no documento.
    """
    arquivos: dict[str, Path] = {}
    for base in BASES:
        service, analise, pasta = construir_analise(raiz, base)
        doc = {"id": analise}
        destino = pasta / "saida"
        destino.mkdir()
        for formato in ("docx", "pdf"):
            if "relatorio" in base.documentos:
                service.build_report(doc["id"], formato, str(destino), "relatorio")
                arquivos[f"{base.nome}-relatorio.{formato}"] = destino / f"relatorio.{formato}"
            if "dossie" in base.documentos:
                service.export_dossier(doc["id"], formato, str(destino), "dossie")
                arquivos[f"{base.nome}-dossie.{formato}"] = destino / f"dossie.{formato}"
            if "resumo" in base.documentos:
                # O RESUMO EXECUTIVO, que ate esta rodada nao estava no golden: `montar_documentos`
                # chamava `build_report(..., "relatorio")` sem `resumo=True`, entao a superficie que o
                # passo 6 migrou -- justamente ela -- nao tinha nenhum entregavel comparado byte a
                # byte. Medido na epoca: trocar o paragrafo de `resumo.nota` por outro, com outro
                # sentido, passava em 157 casos, porque o unico instrumento que o segurava era uma
                # asercao de SUBSTRING ("relatório completo") em test_jornada.
                service.build_report(doc["id"], formato, str(destino), "resumo", resumo=True)
                arquivos[f"{base.nome}-resumo.{formato}"] = destino / f"resumo.{formato}"

    # OS TRADUZIDOS VEM DEPOIS DE TODOS OS DO IDIOMA PADRAO, e a ordem e exigencia e nao preferencia:
    # o id da analise entra na trilha de auditoria, que e encadeada por hash, e o hash sai impresso no
    # dossie. Construir a analise inglesa antes de uma portuguesa desloca a sequencia de ids e muda o
    # `sha256` de dossies que nao mudaram uma palavra -- medido, e foi assim que o golden ficou
    # vermelho em arquivo que a PR C nao deveria poder tocar. Veja `congelar`.
    #
    # UMA ANALISE POR IDIOMA, e nao uma analise com dois: o idioma MORA NA ANALISE (`doc["idioma"]`)
    # desde o passo 6, entao a segunda analise e a forma honesta de medir -- ela percorre o mesmo
    # caminho de criacao, gravacao e leitura que a de um cliente de verdade.
    for base in BASES:
        for idioma in IDIOMAS_DO_GOLDEN:
            if idioma != mensagens.IDIOMA_PADRAO:
                _montar_traduzidos(raiz, base, idioma, arquivos)
    return arquivos


def _montar_traduzidos(raiz: Path, base: "Base", idioma: str, arquivos: dict[str, Path]) -> None:
    """Os entregaveis de UMA base num idioma que nao e o padrao. So `DOCUMENTOS_TRADUZIDOS`.

    A pasta e OUTRA (`<base>-<idioma>`), porque `construir_analise` cria um cofre proprio por pasta e
    duas analises no mesmo cofre compartilhariam identificacao e tema -- o que misturaria as duas
    leituras justamente onde a comparacao precisa que elas sejam independentes.
    """
    documentos = [d for d in base.documentos if d in DOCUMENTOS_TRADUZIDOS]
    if not documentos:
        return
    pasta_do_idioma = raiz / f"{base.nome}-{idioma}"
    pasta_do_idioma.mkdir(parents=True, exist_ok=True)
    service, analise, pasta = construir_analise(pasta_do_idioma, base, idioma)
    destino = pasta / "saida"
    destino.mkdir(exist_ok=True)
    for formato_ in ("docx", "pdf"):
        for documento in documentos:
            service.build_report(analise, formato_, str(destino), documento,
                                 resumo=(documento == "resumo"))
            arquivos[nome_do_entregavel(base.nome, documento, formato_, idioma)] = (
                destino / f"{documento}.{formato_}")


# ---------------------------------------------------------------------------------------------
# Leitura do .docx: a sequencia ordenada dos nos `w:t` de document.xml, header*.xml e footer*.xml.
# ---------------------------------------------------------------------------------------------

NO_DE_TEXTO = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"
PARTE_DO_CORPO = "word/document.xml"
PARTE_DE_CABECALHO = re.compile(r"word/header\d*\.xml")
PARTE_DE_RODAPE = re.compile(r"word/footer\d*\.xml")

# As partes comparadas, em ordem. `docProps/` NAO esta aqui, de proposito (veja o cabecalho).
def partes_comparadas(nomes: list[str]) -> list[str]:
    """As partes do pacote que entram na comparacao, em ordem estavel."""
    corpo = [PARTE_DO_CORPO] if PARTE_DO_CORPO in nomes else []
    cabecalhos = sorted(n for n in nomes if PARTE_DE_CABECALHO.fullmatch(n))
    rodapes = sorted(n for n in nomes if PARTE_DE_RODAPE.fullmatch(n))
    return corpo + cabecalhos + rodapes


def nos_do_docx(caminho: Path) -> list[tuple[str, str]]:
    """(parte, texto) para cada no de texto, na ordem do documento.

    A parte entra no par de proposito: no que migre de `document.xml` para `footer1.xml` muda de
    lugar no documento de verdade, e uma sequencia sem a parte nao veria a mudanca.
    """
    import zipfile

    saida: list[tuple[str, str]] = []
    with zipfile.ZipFile(caminho) as pacote:
        for parte in partes_comparadas(pacote.namelist()):
            arvore = ElementTree.fromstring(pacote.read(parte))
            for no in arvore.iter(NO_DE_TEXTO):
                saida.append((parte, no.text or ""))
    return saida


def nos_de_tabela_do_docx(caminho: Path) -> list[str]:
    """So os textos que estao DENTRO de uma tabela, para o piso da celula de tabela."""
    import zipfile

    tabela = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}tbl"
    saida: list[str] = []
    with zipfile.ZipFile(caminho) as pacote:
        arvore = ElementTree.fromstring(pacote.read(PARTE_DO_CORPO))
        for item in arvore.iter(tabela):
            for no in item.iter(NO_DE_TEXTO):
                saida.append(no.text or "")
    return saida


# ---------------------------------------------------------------------------------------------
# Leitura do PDF: so fluxo de conteudo de pagina, so operador que MOSTRA texto.
# ---------------------------------------------------------------------------------------------

INICIO_DE_FLUXO = re.compile(rb"stream\r?\n")
# `(x) Tj` e `[(a) -10 (b)] TJ`, as duas formas com que o reportlab mostra texto.
MOSTRA_TEXTO = re.compile(rb"\[((?:\((?:\\.|[^\\()])*\)|[^\[\]])*)\]\s*TJ"
                          rb"|\(((?:\\.|[^\\()])*)\)\s*Tj")
LITERAL = re.compile(rb"\((?:\\.|[^\\()])*\)")
OCTAL = re.compile(rb"\\([0-7]{1,3})")
# As tres fugas que o PDF escreve com UMA barra: `\(`, `\)` e `\\`. Escritas sem `rb` de proposito --
# em literal cru, `rb"\\("` sao TRES bytes (duas barras e um parentese), e nenhum literal de PDF tem
# isso. Com a forma errada, todo parentese do SQL do relatorio aparecia escapado no golden.
RESERVADOS = ((b"\\(", b"\x01"), (b"\\)", b"\x02"), (b"\\\\", b"\x03"))


def _fluxos(dados: bytes):
    """Todo fluxo do arquivo, descomprimido pelas tres formas que o reportlab usa."""
    for marca in INICIO_DE_FLUXO.finditer(dados):
        inicio = marca.end()
        fim = dados.find(b"endstream", inicio)
        if fim < 0:
            continue
        bruto = dados[inicio:fim].strip()
        for tentativa in (lambda b: zlib.decompress(base64.a85decode(b, adobe=True)),
                          lambda b: zlib.decompress(b),
                          lambda b: b):
            try:
                yield tentativa(bruto)
            except Exception:  # noqa: BLE001  (fluxo que nao abre por esta via; tenta a seguinte)
                continue
            break


def _texto_do_literal(cru: bytes) -> str:
    """Um literal de string do PDF em texto, desfazendo as fugas octais, em WinAnsi."""
    for padrao, marca in RESERVADOS:
        cru = cru.replace(padrao, marca)
    cru = OCTAL.sub(lambda m: bytes([int(m.group(1), 8)]), cru)
    for padrao, marca in RESERVADOS:
        cru = cru.replace(marca, padrao[1:])
    # WinAnsi, e nao latin-1. Os dois so coincidem fora da faixa 0x80-0x9F; dentro dela o WinAnsi
    # poe aspa curva, travessao e RETICENCIA, e a reticencia aparece em todo hash abreviado do
    # dossie. Lido como latin-1, o byte 0x85 virava U+0085 (NEL), que `str.splitlines()` trata
    # como quebra de linha -- entao o golden gravava um item e lia dois. E a mesma armadilha que
    # `scripts/trava_ci.py` ja documenta para o marcador do README.
    return cru.decode("cp1252", errors="replace")


def textos_do_pdf(dados: bytes) -> list[str]:
    """A sequencia ordenada do texto MOSTRADO pelo PDF.

    O filtro `BT`/`Tf` existe para nao ler imagem: os PNG dos graficos tambem sao fluxos
    comprimidos, e bytes de pixel contem parenteses por acidente. Sem o filtro, o golden do PDF
    ficaria cheio de lixo binario -- e lixo binario que muda a cada execucao faz o teste ser
    desligado em vez de consertado.
    """
    saida: list[str] = []
    for fluxo in _fluxos(dados):
        if b"BT" not in fluxo or b"Tf" not in fluxo:
            continue
        for achado in MOSTRA_TEXTO.finditer(fluxo):
            if achado.group(1) is not None:
                saida.append("".join(_texto_do_literal(p.group(0)[1:-1])
                                     for p in LITERAL.finditer(achado.group(1))))
            else:
                saida.append(_texto_do_literal(achado.group(2)))
    return saida


# O HASH DO DOSSIE ENTRA NA COMPARACAO. Ate `8a9a209` ele era o UNICO item mascarado, e a mascara
# saiu porque a causa dela foi consertada.
#
# O QUE A MASCARA ESCONDIA, e por que ela existia. O `sha256` do dossie NAO era reproduzivel entre
# execucoes da MESMA base: ele cobria `integridade.vazios[].qui2` em precisao total
# (`audit_checks._missing_pattern`, `float(chi)`), que vem de soma paralela, e os ultimos digitos
# mudam conforme a ordem da soma (`0.2914507772020726` contra `0.29145077720207263`). Como o hash
# cobria o JSON inteiro, ele mudava junto. MEDIDO em `8a9a209`: 40 geracoes identicas da base
# `qualidade` (relogio, uuid e data do arquivo congelados), 39 comparacoes, 3 divergencias, com so
# DOIS valores distintos de hash -- a instabilidade e binaria.
#
# (A primeira versao daquele comentario dizia "uma a cada dezesseis". Aquilo era UMA observacao -- um
# laco que repetia ate divergir, e divergiu na 16a -- apresentada como frequencia. Numero que vai
# para decisao precisa do metodo junto.)
#
# O CONSERTO. O produto JA TINHA a regra certa: `evidence.valor_canonico` arredonda float para nove
# digitos significativos justamente "para ignorar ruido de ponto flutuante de somas paralelas". Ela
# era aplicada as linhas de painel e nao ao dossie. Agora `evidence.hash_do_dossie` a aplica a
# estrutura inteira ANTES de hashear -- o dossie gravado continua em precisao total, e so o que
# entra no hash fica canonico. Acabada a causa, acabou a justificativa da mascara: o hash volta para
# a comparacao, que e o que prende a reprodutibilidade para sempre.
#
# E O QUE A MASCARA ESCONDIA ALEM DO HASH: nada. Medido nas 39 comparacoes de `8a9a209`, com a
# mascara DESLIGADA, o unico item de texto que variava era este, nos dois formatos, e o unico campo
# do dossie que variava era o `qui2`. Remedido no head desta PR, sobre o mesmo universo: zero itens
# de texto variaveis e zero campos variaveis. O `qui2` TAMBEM e impresso no documento, mas
# arredondado para uma casa ("0,3"), entao o numero que a pessoa le sempre foi estavel: a
# instabilidade chegava ao artefato por um canal so, o `sha256`.
LINHA_DO_HASH = re.compile(r"^([^	]+	Hash deste dossiê: )([0-9a-f]{64})$")

# O marcador que ENTRA NO LUGAR do hash na comparacao de era (veja
# `test_golden_documentos.test_so_as_linhas_de_hash_mudaram_em_relacao_a_8a9a209`). Ele NAO entra no
# golden: o golden grava e compara o hash de verdade.
NO_LUGAR_DO_HASH = "<linha do hash do dossie>"


def linhas_de_hash(linhas: list[str]) -> list[str]:
    """Os itens que trazem o hash do dossie, para o teste contar quantos sao."""
    return [linha for linha in linhas if LINHA_DO_HASH.fullmatch(linha)]


def sem_as_linhas_de_hash(linhas: list[str]) -> list[str]:
    """A sequencia com o hash trocado por um marcador fixo -- tudo menos as linhas de hash.

    Serve para uma pergunta so, e e a do aceite desta PR: o conjunto de itens que mudam no texto
    entregue entre `8a9a209` e hoje e EXATAMENTE as linhas de hash? Com o hash neutralizado, as duas
    sequencias tem de ser identicas, e nao parecidas.
    """
    return [LINHA_DO_HASH.sub(lambda achado: achado.group(1) + NO_LUGAR_DO_HASH, linha) for linha in linhas]


# ---------------------------------------------------------------------------------------------
# A LINHA DE AMBIENTE: a segunda coisa do entregavel que TEM de variar, e por isso a segunda que sai
# da comparacao byte a byte.
#
# POR QUE ELA EXISTE NO DOCUMENTO: dizer o que produziu aquele dossie. Uma linha de auditoria que
# nao variasse com o ambiente nao serviria para nada -- ela so informa porque acompanha a realidade.
#
# E POR QUE ELA NAO PODE SER COMPARADA BYTE A BYTE: porque entao ela vira falso vermelho. Medido: em
# 28/12 o `numpy` -- que o dossie IMPRIME e que nem declarado estava no `pyproject.toml`, chegava so
# como transitiva -- resolveu 2.6.0 contra os 2.5.5 gravados aqui, e 18 comparacoes ficaram vermelhas
# sem ninguem ter tocado na arvore. Os tres pacotes agora estao presos em versao exata (veja
# `tests/test_dependencia_do_entregavel.py`), e MESMO ASSIM a linha entra na particao por forma: ela
# imprime tambem a versao do PYTHON, que vem do runner e que nenhum pino de pacote alcanca. Um patch
# do interpretador devolveria o vermelho com os tres pacotes presos.
#
# O QUE FICA LIVRE E SO O NUMERO. A prosa, a pontuacao, a ordem dos campos e o `Hash da fonte:` que
# divide a linha com o ambiente continuam byte a byte -- so os cinco numeros de versao viram
# marcador. Liberar a linha inteira deixaria passar o campo trocado de lugar, o rotulo reescrito e o
# hash da fonte alterado, que e a forma de cegueira que este arquivo inteiro existe para evitar.
#
# NO .docx a frase inteira e um item so; NO PDF ela quebra depois de "Safe", e a metade de cima nao
# tem numero nenhum -- ela continua byte a byte, e e so a metade de baixo que entra nesta gaveta.
VERSOES_DO_AMBIENTE = re.compile(
    r"(Analytics )[0-9][^,]*(, Python )[0-9][^,]*(, DuckDB )[0-9][^,]*"
    r"(, SciPy )[0-9][^,]*(, NumPy )[0-9][0-9A-Za-z.+_-]*(\.)$"
)

# O marcador que entra no lugar de CADA numero de versao. Ele nao entra no golden: o golden grava as
# versoes de verdade, e e isso que permite a conferencia contra o ambiente instalado.
NO_LUGAR_DA_VERSAO = "<versao>"


def linhas_de_ambiente(linhas: list[str]) -> list[str]:
    """Os itens que trazem os numeros de versao do ambiente, para o teste contar quantos sao."""
    return [linha for linha in linhas if VERSOES_DO_AMBIENTE.search(linha)]


def sem_as_versoes_do_ambiente(linhas: list[str]) -> list[str]:
    """A sequencia com os CINCO numeros de versao trocados por marcador, e nada mais tocado."""
    def trocar(achado: "re.Match[str]") -> str:
        return "".join(achado.group(i) + (NO_LUGAR_DA_VERSAO if i < 6 else "") for i in range(1, 7))
    return [VERSOES_DO_AMBIENTE.sub(trocar, linha) for linha in linhas]


def versoes_declaradas_na_linha(linha: str) -> dict[str, str]:
    """Os cinco numeros como (campo -> versao), para conferir contra o ambiente que roda a suite."""
    achado = VERSOES_DO_AMBIENTE.search(linha)
    if not achado:
        return {}
    cru = linha[achado.start():]
    partes = cru.rstrip(".").split(", ")
    nomes = ("Analytics", "Python", "DuckDB", "SciPy", "NumPy")
    return {nome: parte.split(" ")[-1] for nome, parte in zip(nomes, partes)}


def sequencia(nome: str, caminho: Path) -> list[str]:
    """A sequencia de texto do entregavel, no formato de uma linha por item do golden."""
    if nome.endswith(".docx"):
        cruas = [f"{parte}\t{texto}" for parte, texto in nos_do_docx(caminho)]
    else:
        cruas = [f"pdf\t{texto}" for texto in textos_do_pdf(caminho.read_bytes())]
    return cruas


def gravar(nome: str, linhas: list[str]) -> Path:
    """Grava o arquivo de golden. A ESCRITA E INCONDICIONAL: ele sobrescreve golden existente.

    E SOBRE ISTO QUE A PR #13 AFIRMOU ERRADO, e a auditoria mediu: a mensagem do commit `f1282f2` diz
    que "o gravador recusa sobrescrever golden existente". Nao recusa -- a recusa estava num roteiro de
    scratchpad que gravou os doze arquivos novos, e nao aqui. O FATO continuava de pe (os catorze
    goldens antigos nao foram regravados), mas pelo outro motivo: nao existe chamador nenhum desta
    funcao na arvore.

    Protecao que depende de ninguem ter escrito a primeira chamada deixa de existir no dia em que
    alguem escrever. Entao o acidente virou pino:
    `tests/test_golden_documentos.py::test_o_gravador_de_golden_nao_tem_chamador_na_arvore` deriva por
    `ast` os chamadores de `gravar` em todo arquivo versionado e reprova nomeando o arquivo e a linha.
    Quem precisar regravar golden escreve o roteiro FORA da arvore, de propósito: regravar golden e
    decisao dita em voz alta, nao efeito de rodar a suite.
    """
    PASTA_GOLDEN.mkdir(parents=True, exist_ok=True)
    alvo = PASTA_GOLDEN / f"{nome}.txt"
    alvo.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")
    return alvo


# Quebra de linha so em CR, LF e CRLF. `str.splitlines()` quebraria tambem em U+2028, U+2029,
# U+0085, U+000B e U+000C, e qualquer um desses dentro do texto do documento partiria um item em dois
# na leitura -- o golden gravaria um e leria dois, e a comparacao acusaria diferenca que nao existe.
QUEBRA_DE_LINHA = re.compile(r"\r\n|\r|\n")


def ler(nome: str) -> list[str]:
    alvo = PASTA_GOLDEN / f"{nome}.txt"
    texto = alvo.read_text(encoding="utf-8")
    linhas = QUEBRA_DE_LINHA.split(texto)
    return linhas[:-1] if linhas and linhas[-1] == "" else linhas
