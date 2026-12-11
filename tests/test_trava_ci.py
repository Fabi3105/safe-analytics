"""Trava do CI: o piso vem de um marcador, e leitura ambigua reprova o job.

Todos os dados sao sinteticos, escritos em pasta temporaria pelos proprios testes.

A bateria tem duas camadas, e a ordem importa. A camada 1 usa o formato real do
arquivo: um README.md de verdade, Markdown com HTML dentro, montado como fixture e lido
pelo modulo pelo mesmo caminho que ele usa em producao. A camada 2 chama as funcoes
direto, caso a caso.

A ordem vem de uma licao que custou tres rodadas: varredura de um codepoint por vez nao
pode, por construcao, achar separador de varios caracteres (&nbsp;) nem separador que e
letra (U+02BC). Quem comeca pela varredura abstrata acredita estar coberto e nao esta.
Entao primeiro o arquivo de verdade, depois a varredura.
"""

import re
import sys
import unicodedata

import pytest

import trava_ci

MARCADOR_BOM = f"<!-- {trava_ci.CHAVE}: 409 -->"
FRASE_BOA = "mais de 400 testes automatizados"

# O formato real: Markdown com HTML dentro, lista, selo, comentario HTML que nao e o
# marcador, bloco de codigo e bloco recolhido. E o terreno onde a leitura de prosa
# falhou duas vezes.
MOLDE = """\
# Safe Analytics

- **O problema:** base sintetica de exemplo, sem nenhum dado real.
- **Como roda:** pacote portatil para Windows, com cofre local cifrado; {frase} e um teste de ponta a ponta na tela.

<!-- A contagem exata da suite fica so aqui, nesta linha, e e ela que a trava do CI le. -->
{marcador}

[![Testes](https://exemplo.invalido/badge.svg)](https://exemplo.invalido/acoes)

Paragrafo com HTML dentro, como no README de verdade: <kbd>Ctrl</kbd>, <br> e
<!-- um comentario HTML que nao e o marcador -->.

<details>
<summary>Bloco recolhido</summary>

```text
Bloco de codigo com <!-- um comentario dentro -->.
{extra}
```

</details>
"""


def escreve_readme(tmp_path, marcador=MARCADOR_BOM, frase=FRASE_BOA, extra="", fim_de_linha="\n"):
    texto = MOLDE.format(marcador=marcador, frase=frase, extra=extra)
    caminho = tmp_path / "README.md"
    caminho.write_bytes(texto.replace("\n", fim_de_linha).encode("utf-8"))
    return caminho


def escreve_xml(tmp_path, total, pulados=(), nome="resultado-dos-testes.xml"):
    casos = [f'<testcase classname="tests.test_exemplo" name="test_{i}" time="0.01"/>' for i in range(total - len(pulados))]
    casos += [f'<testcase classname="tests.test_exemplo" name="{n}"><skipped type="pytest.skip"/></testcase>' for n in pulados]
    caminho = tmp_path / nome
    caminho.write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<testsuites><testsuite name="pytest" '
        f'errors="0" failures="0" skipped="{len(pulados)}" tests="{total}" time="1.0">'
        + "".join(casos)
        + "</testsuite></testsuites>",
        encoding="utf-8",
    )
    return caminho


def reprova(texto):
    """O motivo pelo qual a leitura do marcador reprova o job."""
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_texto(texto)
    return str(erro.value)


def linha_de_marcador(corpo):
    return f"<!-- {trava_ci.CHAVE}: {corpo} -->"


# ---------------------------------------------------------------------------
# Camada 1: no formato real do arquivo, lido como em producao.
# ---------------------------------------------------------------------------


def test_readme_de_verdade_da_o_piso(tmp_path):
    assert trava_ci.piso_do_arquivo(escreve_readme(tmp_path)) == 409


def test_readme_com_crlf_da_o_piso(tmp_path):
    """Arquivo vindo de editor do Windows: CRLF nao pode virar formato invalido."""
    assert trava_ci.piso_do_arquivo(escreve_readme(tmp_path, fim_de_linha="\r\n")) == 409


# Os cinco separadores que str.splitlines() quebra e QUEBRA_DE_LINHA nao quebra. Quebrar
# so em CR, LF e CRLF e decisao de desenho, e estava explicada em comentario no modulo e
# guardada por nenhum teste: trocar o split por str.splitlines() passava a suite inteira.
# Com a troca, um destes separadores entre lixo e um marcador valido viraria duas linhas
# de aparencia sadia, e o piso de dentro do lixo seria aceito.
#
# Por codepoint, nunca por literal: caractere invisivel colado no arquivo de teste e a
# mesma armadilha que a trava existe para pegar.
SEPARADORES_QUE_SO_O_SPLITLINES_QUEBRA = [
    (0x2028, "separador-de-linha"),
    (0x2029, "separador-de-paragrafo"),
    (0x0085, "proxima-linha"),
    (0x000B, "tabulacao-vertical"),
    (0x000C, "avanco-de-pagina"),
]


@pytest.mark.parametrize(
    "ponto",
    [ponto for ponto, _ in SEPARADORES_QUE_SO_O_SPLITLINES_QUEBRA],
    ids=[f"U+{ponto:04X}-{nome}" for ponto, nome in SEPARADORES_QUE_SO_O_SPLITLINES_QUEBRA],
)
def test_separador_de_linha_exotico_no_arquivo_nao_abre_a_trava(tmp_path, ponto):
    """Separador exotico na mesma linha logica do marcador reprova, e nao vira piso.

    Para a trava e uma linha unica, com lixo em volta, que nao casa o formato exato.
    Para str.splitlines() seriam duas linhas sadias, e o piso 10 escondido depois do
    lixo passaria num repositorio de centenas de testes: suite encolhendo em silencio,
    que e exatamente o que esta trava existe para pegar.
    """
    separador = chr(ponto)
    assert f"a{separador}b".splitlines() == ["a", "b"], "a amostra fixa envelheceu"
    caminho = escreve_readme(
        tmp_path, marcador=f"<!-- contagem antiga -->{separador}{linha_de_marcador('10')}"
    )
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(caminho)
    assert "formato invalido" in str(erro.value)


@pytest.mark.parametrize(
    "frase",
    [
        "mais de 400 testes automatizados",
        "1.409 testes automatizados",
        "1 409 testes automatizados",
        "1&nbsp;409 testes automatizados",
        "99999 testes automatizados",
        "nenhuma contagem na frase",
    ],
)
def test_a_frase_visivel_nao_muda_o_piso(tmp_path, frase):
    """A prosa nao e lida em nenhuma circunstancia: so o marcador tem o numero."""
    assert trava_ci.piso_do_arquivo(escreve_readme(tmp_path, frase=frase)) == 409


def test_marcador_com_separador_de_milhar_no_arquivo_reprova(tmp_path):
    caminho = escreve_readme(tmp_path, marcador=linha_de_marcador("1.409"))
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(caminho)
    assert "formato invalido" in str(erro.value)


def test_marcador_com_nbsp_no_arquivo_reprova(tmp_path):
    """&nbsp; tem seis caracteres: varredura de um codepoint por vez nunca o acharia."""
    caminho = escreve_readme(tmp_path, marcador=linha_de_marcador("1&nbsp;409"))
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(caminho)
    assert "formato invalido" in str(erro.value)


def test_marcador_ausente_no_arquivo_reprova(tmp_path):
    caminho = escreve_readme(tmp_path, marcador="<!-- sem marcador nenhum aqui -->")
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(caminho)
    assert "nao achei o marcador" in str(erro.value)


def test_segundo_marcador_dentro_de_bloco_de_codigo_reprova(tmp_path):
    """Nao ha leitura de Markdown aqui: dentro de bloco de codigo conta como ocorrencia."""
    caminho = escreve_readme(tmp_path, extra=MARCADOR_BOM)
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(caminho)
    assert "2 marcadores" in str(erro.value)


def test_readme_ausente_no_disco_reprova(tmp_path):
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(tmp_path / "nao-existe.md")
    assert "nao consegui ler" in str(erro.value)


def test_readme_em_outra_codificacao_reprova(tmp_path):
    """README salvo em UTF-16 reprova com a mensagem da trava, nao com traceback."""
    caminho = tmp_path / "README.md"
    caminho.write_bytes(MOLDE.format(marcador=MARCADOR_BOM, frase=FRASE_BOA, extra="").encode("utf-16"))
    with pytest.raises(trava_ci.Reprovado) as erro:
        trava_ci.piso_do_arquivo(caminho)
    assert "nao consegui ler" in str(erro.value)


def test_o_readme_do_repositorio_tem_marcador_valido():
    """A trava guardando a si mesma: o marcador de verdade tem de ser legivel."""
    raiz = trava_ci.Path(trava_ci.__file__).resolve().parents[1]
    assert trava_ci.piso_do_arquivo(raiz / "README.md") > 0


def test_o_workflow_chama_o_modulo_em_vez_de_python_embutido():
    raiz = trava_ci.Path(trava_ci.__file__).resolve().parents[1]
    yaml = (raiz / ".github" / "workflows" / "testes.yml").read_text(encoding="utf-8")
    assert "python scripts/trava_ci.py" in yaml
    assert "shell: python" not in yaml
    assert "permissions:" in yaml


def test_nenhuma_funcao_tira_numero_da_frase_em_prosa():
    """Texto com a frase e sem marcador: nenhum caminho do modulo devolve numero."""
    so_prosa = "- **Como roda:** cofre local cifrado; 409 testes automatizados na tela.\n"
    assert trava_ci.mencoes_ao_marcador(so_prosa) == []
    assert trava_ci.MARCADOR.search(so_prosa) is None
    assert "nao achei o marcador" in reprova(so_prosa)


def test_o_leitor_de_prosa_nao_sobrou_no_caminho_da_trava():
    """A expressao que lia a frase nao existe mais nem no modulo nem no workflow."""
    raiz = trava_ci.Path(trava_ci.__file__).resolve().parents[1]
    for alvo in ["scripts/trava_ci.py", ".github/workflows/testes.yml"]:
        texto = (raiz / alvo).read_text(encoding="utf-8")
        assert r"(\d+) testes automatizados" not in texto, alvo


# ---------------------------------------------------------------------------
# Camada 1, continuacao: o passo do workflow inteiro, com XML de verdade.
# ---------------------------------------------------------------------------


def test_suite_no_piso_fica_verde(tmp_path):
    log = []
    xml = escreve_xml(tmp_path, 409)
    assert trava_ci.conferir(xml, escreve_readme(tmp_path), log.append) == []
    assert "Confere com os 409" in "\n".join(log)


def test_suite_acima_do_piso_fica_verde_com_aviso(tmp_path):
    log = []
    xml = escreve_xml(tmp_path, 415)
    assert trava_ci.conferir(xml, escreve_readme(tmp_path), log.append) == []
    assert "::warning::" in "\n".join(log)


def test_suite_abaixo_do_piso_reprova(tmp_path):
    xml = escreve_xml(tmp_path, 408)
    problemas = trava_ci.conferir(xml, escreve_readme(tmp_path), lambda _: None)
    assert len(problemas) == 1
    assert "408 testes coletados, 1 menos" in problemas[0]


def test_teste_pulado_reprova(tmp_path):
    xml = escreve_xml(tmp_path, 409, pulados=["test_pulou"])
    problemas = trava_ci.conferir(xml, escreve_readme(tmp_path), lambda _: None)
    assert problemas == ["1 teste(s) pulado(s) neste runner."]


def test_pulado_e_marcador_ruim_aparecem_juntos(tmp_path):
    xml = escreve_xml(tmp_path, 409, pulados=["test_pulou"])
    readme = escreve_readme(tmp_path, marcador=linha_de_marcador("1.409"))
    problemas = trava_ci.conferir(xml, readme, lambda _: None)
    assert len(problemas) == 2


def test_xml_ausente_reprova(tmp_path):
    problemas = trava_ci.conferir(tmp_path / "nao-existe.xml", escreve_readme(tmp_path), lambda _: None)
    assert len(problemas) == 1
    assert "nao consegui ler o XML" in problemas[0]


@pytest.mark.parametrize("conteudo", ["", "   \n", "<testsuites", "<a><b></a>", "nao e xml"])
def test_xml_vazio_ou_malformado_reprova(tmp_path, conteudo):
    xml = tmp_path / "resultado-dos-testes.xml"
    xml.write_text(conteudo, encoding="utf-8")
    problemas = trava_ci.conferir(xml, escreve_readme(tmp_path), lambda _: None)
    assert len(problemas) == 1
    assert "nao consegui ler o XML" in problemas[0]


def test_xml_bem_formado_sem_testsuite_reprova(tmp_path):
    """Nunca falha aberta: sem testsuite o total e 0, abaixo de qualquer piso."""
    xml = tmp_path / "resultado-dos-testes.xml"
    xml.write_text("<testsuites></testsuites>", encoding="utf-8")
    problemas = trava_ci.conferir(xml, escreve_readme(tmp_path), lambda _: None)
    assert "0 testes coletados" in problemas[0]


def test_xml_com_atributo_tests_nao_numerico_reprova(tmp_path):
    xml = tmp_path / "resultado-dos-testes.xml"
    xml.write_text('<testsuites><testsuite tests="muitos"/></testsuites>', encoding="utf-8")
    problemas = trava_ci.conferir(xml, escreve_readme(tmp_path), lambda _: None)
    assert "nao e numero" in problemas[0]


def test_main_devolve_zero_no_verde_e_um_no_vermelho(tmp_path, capsys):
    readme = escreve_readme(tmp_path)
    assert trava_ci.main([str(escreve_xml(tmp_path, 409)), str(readme)]) == 0
    assert trava_ci.main([str(escreve_xml(tmp_path, 10)), str(readme)]) == 1
    assert "Reprovado:" in capsys.readouterr().err


def test_main_sem_os_dois_argumentos_devolve_dois(capsys):
    assert trava_ci.main([]) == 2
    assert "uso:" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Camada 2: chamando as funcoes direto, caso a caso.
# ---------------------------------------------------------------------------

# Os dez corpos que derrubaram a leitura de prosa da PR #6. La se tentava acertar a
# leitura de cada um; aqui cada um reprova, e nenhum e lido como 409 nem como 1.
SEPARADORES_DE_MILHAR = [
    "1.409",
    "1,409",
    "1 409",
    "1&nbsp;409",
    "1&thinsp;409",
    "1&ensp;409",
    "1&#x00a0;409",
    "1&#160;409",
    "1ʼ409",  # U+02BC, apostrofo de categoria Letra: nao e espaco nem pontuacao
    "1 mil e 409",
]


@pytest.mark.parametrize("corpo", SEPARADORES_DE_MILHAR)
def test_separador_de_milhar_reprova_e_nao_vira_numero(corpo):
    linha = linha_de_marcador(corpo)
    assert "formato invalido" in reprova(linha)
    # Nem 409 nem 1: o formato vale para a linha inteira, nao ha leitura parcial.
    assert trava_ci.MARCADOR.search(linha) is None


# Os cinco modos de falha do marcador.


def test_marcador_ausente_reprova():
    assert "nao achei o marcador" in reprova("# Titulo\n\nmais de 400 testes automatizados.\n")


@pytest.mark.parametrize("duplicado", [MARCADOR_BOM, linha_de_marcador("408"), linha_de_marcador("1.409")])
def test_marcador_duplicado_reprova(duplicado):
    """Dois marcadores reprovam mesmo quando dizem o mesmo numero."""
    assert "marcador" in reprova(f"{MARCADOR_BOM}\n{duplicado}\n")


def test_marcador_vazio_reprova():
    assert "formato invalido" in reprova(linha_de_marcador(""))


@pytest.mark.parametrize("corpo", ["quatrocentos e nove", "-", "409.0", "409,0", "+409", "-409", "0", "0409", "4e2"])
def test_marcador_nao_numerico_reprova(corpo):
    assert "formato invalido" in reprova(linha_de_marcador(corpo))


@pytest.mark.parametrize(
    "linha",
    [
        f"{MARCADOR_BOM} e sobrou texto",
        f"texto antes {MARCADOR_BOM}",
        f" {MARCADOR_BOM}",
        f"{MARCADOR_BOM} ",
        f"<p>{MARCADOR_BOM}</p>",
        f"- item de lista: {MARCADOR_BOM}",
    ],
)
def test_marcador_com_lixo_em_volta_na_mesma_linha_reprova(linha):
    assert "formato invalido" in reprova(linha)


# Digito que nao e ASCII. Nenhum e lido como numero.
#
# A posicao do digito e parte do caso. Na primeira posicao quem barra e o [1-9], por um
# motivo que nao e o do digito, e a bateria fica cega ao resto do formato: trocar
# [0-9]* por \d* continua reprovando todos os casos de primeira posicao. Da segunda
# posicao em diante quem barra e o [0-9] escrito a mao, e so ali a troca aparece -- com
# \d, "5" mais o 4 arabe-indico mais "3" viram 543: um piso plausivel, aceito em
# silencio. Por isso cada escrita entra tambem no meio e no fim, e nao so no inicio.
#
# Montados com chr() de proposito: literal que mistura digito arabe-indico com ASCII
# troca de ordem na tela, e ai o leitor nao ve mais em que posicao esta o caractere.
QUATRO_E_TRES_DE_OUTRA_ESCRITA = [
    ("arabe-indico", 0x0664, 0x0663),
    ("devanagari", 0x096A, 0x0969),
    ("fullwidth", 0xFF14, 0xFF13),
]

DIGITOS_NAO_ASCII = [
    pytest.param("٤٠٩", id="arabe-indico"),
    pytest.param("४०९", id="devanagari"),
    pytest.param("４０９", id="fullwidth"),
    pytest.param("৪০৯", id="bengali"),
    pytest.param("4̀" + "09", id="digito-com-marca-combinante"),
    pytest.param("ⅭⅮⅨ", id="numeral-romano-categoria-Nl"),
    pytest.param("¼", id="categoria-No-fracao"),
    pytest.param("⑨", id="categoria-No-circulado"),
    pytest.param("¹⁰⁹", id="categoria-No-sobrescrito"),
    *(
        pytest.param(f"5{chr(quatro)}3", id=f"{nome}-no-meio")
        for nome, quatro, _ in QUATRO_E_TRES_DE_OUTRA_ESCRITA
    ),
    *(
        pytest.param(f"54{chr(tres)}", id=f"{nome}-no-fim")
        for nome, _, tres in QUATRO_E_TRES_DE_OUTRA_ESCRITA
    ),
]


@pytest.mark.parametrize("corpo", DIGITOS_NAO_ASCII)
def test_digito_nao_ascii_reprova_e_nao_vira_numero(corpo):
    linha = linha_de_marcador(corpo)
    assert "formato invalido" in reprova(linha)
    assert trava_ci.MARCADOR.search(linha) is None


def test_a_armadilha_existe_int_e_barra_d_aceitam_digito_nao_ascii():
    """Por que [0-9] escrito a mao em vez de \\d: os dois caminhos obvios aceitariam."""
    assert int("٤٠٩") == 409
    assert re.fullmatch(r"\d+", "٤٠٩") is not None
    assert trava_ci.MARCADOR.fullmatch(linha_de_marcador("٤٠٩")) is None
    # E a armadilha nao depende de o digito ser o primeiro. E no meio, onde o [1-9] da
    # frente nao ajuda, que \d deixaria passar um piso inteiro em vez de reprovar.
    no_meio = f"5{chr(0x0664)}3"
    assert int(no_meio) == 543
    assert re.fullmatch(r"[1-9]\d*", no_meio) is not None
    assert trava_ci.MARCADOR.fullmatch(linha_de_marcador(no_meio)) is None


# ---------------------------------------------------------------------------
# Camada 2, continuacao: varredura por categoria do Unicode.
#
# Esta varredura e a ultima camada de proposito. Ela anda um codepoint por vez, entao
# nao pode, por construcao, achar separador de varios caracteres (&nbsp;, &#160;) nem
# separador que e letra. Quem comeca por aqui acredita estar coberto e nao esta: foi
# essa a licao que custou tres rodadas. Os casos nomeados acima e a camada 1, no formato
# real do arquivo, vem primeiro porque sao eles que pegam essas duas classes.
#
# Entrada fixa, nunca sorteada: teste que sorteia reprova em dia de azar e passa no
# resto, que e o pior dos mundos.
# ---------------------------------------------------------------------------

# Conjunto completo, varrido: tudo que Python considera espaco em branco, ou seja
# White_Space do Unicode mais os separadores de arquivo, grupo, registro e unidade
# (U+001C a U+001F). A categoria Zs inteira cabe dentro dele, conferido no teste abaixo.
ESPACOS_EM_BRANCO = [chr(ponto) for ponto in range(sys.maxunicode + 1) if chr(ponto).isspace()]

# Amostra fixa, escolhida a mao, de categorias que nao sao espaco em branco: separador
# de milhar de verdade em varias convencoes, caractere invisivel que nao conta como
# espaco, marca combinante, digito de outra escrita, letra e simbolo.
OUTRAS_CATEGORIAS = [
    (0x002E, "Po"),   # . ponto, separador de milhar em pt-BR
    (0x002C, "Po"),   # , virgula
    (0x0027, "Po"),   # ' apostrofo reto, separador de milhar na Suica
    (0x02BC, "Lm"),   # modificador apostrofo: separador que e letra
    (0x2019, "Pf"),   # aspa curva de fechamento
    (0x00B7, "Po"),   # ponto mediano
    (0x2027, "Po"),   # ponto de hifenizacao
    (0x2212, "Sm"),   # sinal de menos matematico
    (0x002D, "Pd"),   # - hifen
    (0x2013, "Pd"),   # travessao curto
    (0x005F, "Pc"),   # _ sublinhado, separador de milhar em Python
    (0x200B, "Cf"),   # espaco de largura zero, que nao e isspace()
    (0x200C, "Cf"),   # nao-juntor de largura zero
    (0x200D, "Cf"),   # juntor de largura zero
    (0x2060, "Cf"),   # juntor de palavra
    (0xFEFF, "Cf"),   # marca de ordem de bytes
    (0x00AD, "Cf"),   # hifen opcional
    (0x0000, "Cc"),   # nulo
    (0x0007, "Cc"),   # campainha
    (0x0300, "Mn"),   # acento grave combinante
    (0x20E3, "Me"),   # moldura de tecla combinante
    (0x0660, "Nd"),   # digito arabe-indico
    (0x2168, "Nl"),   # numeral romano
    (0x00BC, "No"),   # fracao
    (0x0041, "Lu"),   # A
    (0x0061, "Ll"),   # a
    (0x3042, "Lo"),   # hiragana
    (0x1F600, "So"),  # emoji
    (0xE000, "Co"),   # area de uso privado
    (0xD800, "Cs"),   # metade de par substituto
]

POSICOES = ["1{0}409", "{0}409", "409{0}", "40{0}9"]


def _nenhuma_leitura(corpo):
    """O corpo reprova e nenhum pedaco dele e lido como numero."""
    linha = linha_de_marcador(corpo)
    assert "formato invalido" in reprova(linha)
    assert trava_ci.MARCADOR.search(linha) is None


def test_a_varredura_tem_os_29_espacos_e_cobre_a_categoria_zs_inteira():
    """O numero fica fixo: se uma versao do Unicode mudar o conjunto, alguem olha.

    Zs inteira cabe dentro de isspace(), e e por isso que a varredura usa um conjunto
    so. Conferido aqui em vez de assumido.
    """
    zs = {chr(ponto) for ponto in range(sys.maxunicode + 1) if unicodedata.category(chr(ponto)) == "Zs"}
    assert len(ESPACOS_EM_BRANCO) == 29
    assert len(zs) == 17
    assert zs <= set(ESPACOS_EM_BRANCO)


@pytest.mark.parametrize("espaco", ESPACOS_EM_BRANCO, ids=[f"U+{ord(c):04X}" for c in ESPACOS_EM_BRANCO])
def test_espaco_em_branco_no_numero_reprova(espaco):
    for molde in POSICOES:
        _nenhuma_leitura(molde.format(espaco))


@pytest.mark.parametrize(
    "ponto, categoria",
    OUTRAS_CATEGORIAS,
    ids=[f"U+{ponto:04X}-{categoria}" for ponto, categoria in OUTRAS_CATEGORIAS],
)
def test_outra_categoria_no_numero_reprova(ponto, categoria):
    caractere = chr(ponto)
    assert unicodedata.category(caractere) == categoria, "a amostra fixa envelheceu"
    for molde in POSICOES:
        _nenhuma_leitura(molde.format(caractere))


def test_a_varredura_nao_e_so_sempre_vermelha():
    """Controle positivo da varredura: sem caractere estranho, o marcador le."""
    assert trava_ci.piso_do_texto(linha_de_marcador("409")) == 409
    assert trava_ci.piso_do_texto(linha_de_marcador("1409")) == 1409
