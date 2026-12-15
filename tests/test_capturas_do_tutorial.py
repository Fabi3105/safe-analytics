"""Toda captura do tutorial e conferida por alguem, e a declaracao diz por quem e quando.

NENHUM PORTAO DESTE REPOSITORIO ENXERGA PIXEL, e esta guarda nao finge o contrario.
`scripts/guard_commit.py` casa regex sobre bytes de texto; `.png` e binario comprimido e o padrao
nunca casa. A varredura de arvore inteira de `tests/test_identidade_auditoria.py` le texto, pelo
mesmo motivo. O caminho de maquina que ficou publico em tres capturas nao escapou do portao -- ele
nunca esteve no alcance dele. E um furo de DOMINIO, nao de padrao.

O que fecha a classe sem OCR e o que esta aqui: o universo sai DO DISCO, e cada arquivo tem de
aparecer numa declaracao escrita por uma pessoa, com QUEM conferiu e QUANDO. Imagem nova entra pela
declaracao, que e onde uma pessoa olha -- e e a pessoa, nao o regex, que ve o pixel.

AS DUAS PONTAS REPROVAM, porque declaracao que so cobra num sentido fecha metade da porta:

  - imagem no disco sem declaracao: ninguem olhou aquela imagem;
  - declaracao sem imagem no disco: a linha sobrou e nao cobra mais nada, e inventario que nao
    descreve o disco serve para calar surpresa.

O UNIVERSO NAO E LISTA A MAO. Ele e `pasta.iterdir()`, a mesma forma que este repositorio usa desde
a rodada 5 para a particao total: arquivo novo entra no universo sem ninguem lembrar de acrescenta-lo
-- inclusive arquivo que ainda nem foi para o indice do git, que e quando a pessoa ainda esta
olhando para ele. Lista literal no lugar da derivacao deixaria o arquivo novo passar calado, e e
exatamente essa a mutacao que derruba esta guarda.

O QUE ESTA GUARDA NAO E: ela nao le pixel e nao sabe o que a imagem mostra. O veredito escrito aqui
vale o quanto vale quem o escreveu, e a conferencia foi FEITA A OLHO, sem OCR -- texto em regiao
densa pode ter escapado. Isso esta dito em `LIMITE_DA_CONFERENCIA` e nao em prosa de cobertura.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PASTA_DAS_CAPTURAS = "frontend/public/tutorial"

# Os sufixos que contam como captura, MEDIDOS do disco e nao supostos: hoje a pasta so tem `.png`, e
# `test_o_conjunto_de_sufixos_de_imagem_sai_do_disco` reprova no dia em que isso mudar. A comparacao
# e feita em minusculas DE PROPOSITO: `.PNG` e imagem e tem de entrar pela declaracao, nao escapar
# por caixa. O nome, ao contrario, casa EXATO -- ver `test_quase_certo_*`.
SUFIXOS_DE_IMAGEM = {".png"}

# Quantas capturas a pasta tem. Igualdade exata, nao piso: numero apresentado como exato sem nada que
# o sustente e a classe de defeito que esta serie ja encontrou cinco vezes.
CAPTURAS_MEDIDAS = 14

DATA_DA_CONFERENCIA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
TAMANHO_MINIMO_DE_QUEM = 4
TAMANHO_MINIMO_DO_VEREDITO = 60

# O limite da leitura, dito em voz alta em vez de uma frase de cobertura. A auditoria de 2026-12-14
# declarou o mesmo limite sobre as mesmas imagens.
#
# ESTE TEXTO DEIXOU DE SER RECEITA E VIROU DECLARACAO MEDIDA. Ate 2026-12-15 ele PRESCREVIA um
# conserto de transporte -- "tire o espaco que o motor poe em volta do dois-pontos e da barra" -- e a
# auditoria dirigida de 2026-12-15 mediu que a prescricao estava errada em cima do fato: o motor nao
# inseriu espaco nenhum. Receita errada aqui nao e prosa infeliz, e verde falso na mao de quem a
# seguir, e por isso ela saiu em vez de ser corrigida.
#
# E ela saiu SEM SUBSTITUTA, de proposito: o criterio e que nada neste repositorio prescreva
# procedimento cujo acerto a propria suite nao consegue conferir, e conferir qualquer receita de OCR
# exigiria OCR dentro da suite, que nao entra. Entao o que fica e o que foi MEDIDO, com os numeros
# ATRIBUIDOS a quem os mediu -- nenhum deles foi remedido aqui, e nenhuma passada de OCR foi refeita
# para "confirmar": OCR nao entra nesta suite nem no CI, nem como conferencia de uma vez so.
LIMITE_DA_CONFERENCIA = (
    "conferencia FEITA A OLHO, abrindo uma imagem de cada vez, SEM OCR. Texto pequeno em regiao "
    "densa pode ter escapado, e escapou antes: a mesma classe de caminho de maquina ficou tres "
    "rodadas de captura dentro de imagens publicas sem ninguem notar. "
    "Condicao de saida: NAO SAI. O mecanismo permanente continua sendo a PESSOA que abre a "
    "imagem e assina, OCR nenhum entra nesta suite nem no CI, e NENHUM MECANISMO E PROMETIDO no "
    "lugar dele. "
    "O QUE AS PASSADAS DE OCR FEITAS A MAO, locais e offline, de fato corroboraram: o texto das "
    "tres capturas corrigidas e o neutro, e nao ha caminho de maquina nas regioes densas -- na "
    "auditoria dirigida de 2026-12-15, 198 recortes lidos, 8315 caracteres reconhecidos e UM unico "
    "casamento, que e o caminho neutro de exemplo que o proprio conserto desenhou (numeros dela). "
    "Isso e corroboracao por mecanismo independente, e nao cobertura: as passadas foram a mao, uma "
    "vez, e nao sao guarda nenhuma. "
    "DUAS COISAS QUE ESTE TEXTO AFIRMAVA E QUE A MEDIDA DESFEZ, as duas medidas na auditoria "
    "dirigida de 2026-12-15 (numeros dela, nao remedidos aqui), sobre cena plantada e calibrada "
    "contra o bloco real e conferida por hash: "
    "(1) a cegueira do OCR era de CONFIGURACAO, e nao propriedade da regiao densa -- na receita de "
    "2x mais LANCZOS, binarizacao e margem branca, o motor LEU a cena plantada exatamente no mesmo "
    "bloco de 4 px que esta declaracao dava como cego. E leitura FRAGIL, e o numero e o que a torna "
    "honesta: 1 de 36 variantes recuperou a cena; a binarizacao e que ajudou, e mais ampliacao nao "
    "ajudou. 'OCR nao le a regiao densa' estava errado; 'OCR le mal, numa receita so' e o que foi "
    "medido. "
    "(2) o modo de falhar NAO e espaco inserido, e sim GLIFO COLADO -- a saida medida nao tinha "
    "espaco nenhum, zero, e o motor colou um glifo vizinho ALFANUMERICO na letra de unidade. Isso "
    "apaga a ancora de palavra do padrao com o caminho inteiro legivel no texto, que e um modo de "
    "falhar silencioso e nao ruidoso. "
    "A CONSEQUENCIA, e e ela que custa caro: padrao aplicado VERBATIM ao texto que o OCR devolve da "
    "limpo FALSO, e o conserto de transporte que estava escrito aqui dava VERDE FALSO para quem o "
    "seguisse -- ele removia um espaco que nao existia e deixava o padrao apagado do mesmo jeito. "
    "Foi preciso um passo que esta declaracao nunca teve, descolar a letra de unidade inserindo "
    "separador, para o rotulo acender. "
    "Nada substitui a receita que saiu, e cena plantada acendendo o instrumento antes de o verde "
    "valer continua sendo a unica condicao que esta declaracao impoe a quem tentar de novo."
)

# O que foi feito nas tres imagens que carregavam topologia, dito aqui porque o veredito de cada uma
# cita o conserto e a pessoa que revisar a PR precisa saber qual foi o metodo.
#
# RECORTE/TARJA, E NAO RECAPTURA. Recaptura obrigaria a rodar o programa inteiro sobre uma base
# sintetica nova, e os numeros que o tutorial CITA em prosa (7.169 linhas, 98,12% de cobertura)
# mudariam junto -- o conserto de uma imagem viraria reescrita do texto do tutorial. E recaptura
# feita de dentro de um workspace renderiza o caminho DAQUELE workspace, que e a mesma classe de
# topologia. Entao cada regiao que vazava foi preenchida com a cor de fundo medida nela, e so onde a
# regiao INTEIRA era o vazamento um caminho neutro foi redesenhado no lugar. Onde o vazamento era um
# pedaco de uma linha cujos vizinhos sobrevivem (o espaco livre em disco, o carimbo no nome do
# arquivo), a regiao foi apenas APAGADA: redesenhar ali exigiria a fonte do navegador que gerou a
# captura, e ela nao se reproduz -- a diferenca apareceria colada no texto vizinho.
METODO_DO_CONSERTO = "recorte e tarja, com caminho neutro redesenhado onde a regiao inteira vazava"

# O INVENTARIO. nome do arquivo -> (quem conferiu, quando, o que viu).
#
# `quem` e o identificador publico de quem conferiu -- o mesmo que assina os commits e aparece na URL
# do repositorio. Nome de maquina e nome de pasta de trabalho NAO entram aqui, pelo mesmo motivo que
# os mantem fora de `scripts/guard_commit.py`: escreve-los seria cometer, dentro da guarda, o
# vazamento que ela existe para fechar.
CAPTURAS_CONFERIDAS: dict[str, tuple[str, str, str]] = {
    "01-cruzar.png": (
        "fam3105", "2026-12-15",
        "limpa, COM DECISAO DECLARADA: mostra a lista de unidades do computador (`C:` e `D:`), e so "
        "isso -- nenhuma pasta, nenhum nome de usuario, nenhum projeto, nenhum espaco livre, nenhum "
        "carimbo. Letra de unidade nua nao e caminho para lugar nenhum e o passo e justamente o "
        "navegador de unidades; apagar a lista inventaria uma tela que o programa nao produz.",
    ),
    "02-principal.png": (
        "fam3105", "2026-12-15",
        "CORRIGIDA: carregava o caminho de trabalho do dono DUAS VEZES na mesma imagem -- na barra "
        "de navegacao e na faixa `Pasta selecionada`. As duas viraram um caminho neutro de exemplo. "
        "O que o passo explica (a pasta inteira vira uma fonte so, com padrao de nome) continua "
        "inteiro, e os nomes dos arquivos e os tamanhos nao foram tocados.",
    ),
    "02b-varios-arquivos.png": (
        "fam3105", "2026-12-15",
        "CORRIGIDA: carregava o caminho de trabalho do dono na barra de navegacao, uma vez. Virou o "
        "mesmo caminho neutro de exemplo. O que o passo explica (tres meses marcados dentro de uma "
        "pasta com doze arquivos) continua inteiro, inclusive a faixa verde com os tres nomes.",
    ),
    "03-ligacoes.png": (
        "fam3105", "2026-12-15",
        "limpa: as tres fontes adicionadas e os blocos `Como ligar`, com nomes de coluna da base "
        "sintetica e contagens de linha. Sem caminho, sem espaco em disco, sem carimbo.",
    ),
    "04-sem-correspondencia.png": (
        "fam3105", "2026-12-15",
        "limpa: o resultado da verificacao com 0% de cobertura, so contagens e percentuais da base "
        "sintetica. Sem caminho, sem espaco em disco, sem carimbo.",
    ),
    "05-verificado.png": (
        "fam3105", "2026-12-15",
        "limpa: o mesmo resultado depois da correcao da chave, com 98,12% de cobertura. So contagens "
        "e percentuais da base sintetica. Sem caminho, sem espaco em disco, sem carimbo.",
    ),
    "06-protecao.png": (
        "fam3105", "2026-12-15",
        "limpa: a tela de protecao mostra NOMES DE COLUNA e a acao escolhida para cada uma, e nenhum "
        "valor de dado. Sem caminho, sem espaco em disco, sem carimbo.",
    ),
    "07-higienizacao.png": (
        "fam3105", "2026-12-15",
        "limpa: o nome da analise e as regras de higienizacao marcadas. Sem caminho, sem espaco em "
        "disco, sem carimbo.",
    ),
    "08-foco.png": (
        "fam3105", "2026-12-15",
        "limpa: a lista de pontos relevantes, com nomes de coluna e medidas da base sintetica. Sem "
        "caminho, sem espaco em disco, sem carimbo.",
    ),
    "09-dashboard.png": (
        "fam3105", "2026-12-15",
        "limpa quanto a caminho e a espaco em disco, COM DECISAO DECLARADA sobre data: o cabecalho "
        "mostra `dados de <data, hora>` e `proxima verificacao <data, hora>`, que sao campos que o "
        "PROGRAMA renderiza e que o passo 8 do tutorial explica (o painel se atualiza a cada 15 "
        "minutos). Data nao e topologia de sistema de arquivos, e a mesma data ja e publica e "
        "irremovivel pela data do commit destas imagens. Fica.",
    ),
    "10-exportar.png": (
        "fam3105", "2026-12-15",
        "CORRIGIDA, tres coisas: o caminho de trabalho do dono aparecia duas vezes (campo `Pasta ou "
        "servidor` e barra de navegacao) e virou caminho neutro; o ESPACO LIVRE EM DISCO foi apagado "
        "da linha `Destino`, que continua dizendo que o destino e disco deste computador; e o "
        "CARIMBO de data e hora da captura, que ficava colado no nome do arquivo gerado, foi "
        "apagado. O aviso de arquivo sem criptografia, que e o que o passo explica, continua.",
    ),
    "11-ajustes.png": (
        "fam3105", "2026-12-15",
        "limpa: um grafico de colunas com os ajustes de ordem e de valores visiveis, e o `SHA-256` "
        "truncado do painel, que e hash da base sintetica. Sem caminho, sem espaco em disco.",
    ),
    "12-rosca.png": (
        "fam3105", "2026-12-15",
        "limpa: o grafico de rosca por regiao e o `SHA-256` truncado do painel, que e hash da base "
        "sintetica. Sem caminho, sem espaco em disco, sem carimbo.",
    ),
    "13-auditoria.png": (
        "fam3105", "2026-12-15",
        "limpa quanto a caminho e a espaco em disco, COM A MESMA DECISAO DECLARADA de `09`: a linha "
        "de identificacao mostra `dossie de <data, hora>` e o hash do dossie, que sao campos que o "
        "programa renderiza e que o passo 11 existe para mostrar. Data nao e topologia de sistema de "
        "arquivos. Fica.",
    ),
}


def _arquivos_do_disco(pasta: Path) -> list[str]:
    """O universo, DO DISCO -- nao de lista a mao, nao do indice do git.

    `iterdir` e de proposito mais largo que `git ls-files`: um `.png` solto na pasta, que ainda nao
    foi para o indice, ja reprova. E quando a pessoa ainda esta olhando para o arquivo que o aviso
    serve para alguma coisa.
    """
    return sorted(c.name for c in pasta.iterdir() if c.is_file())


def _problemas_dos_campos(nome: str, entrada: object) -> list[str]:
    """Os campos obrigatorios da declaracao: quem conferiu, quando, e o que viu."""
    if not isinstance(entrada, tuple) or len(entrada) != 3:
        return [f"{nome}: declaracao que nao tem os tres campos (quem, quando, veredito)"]
    quem, quando, veredito = entrada
    achados = []
    if not isinstance(quem, str) or len(quem.strip()) < TAMANHO_MINIMO_DE_QUEM:
        achados.append(f"{nome}: declaracao sem QUEM conferiu")
    if not isinstance(quando, str) or not DATA_DA_CONFERENCIA.fullmatch(quando.strip()):
        achados.append(f"{nome}: declaracao sem QUANDO foi conferida, no formato AAAA-MM-DD")
    if not isinstance(veredito, str) or len(veredito.strip()) < TAMANHO_MINIMO_DO_VEREDITO:
        achados.append(f"{nome}: declaracao sem VEREDITO escrito")
    return achados


def problemas_do_inventario(pasta: Path, declaradas: dict[str, object]) -> list[str]:
    """Tudo o que nao fecha entre o disco e a declaracao. Lista vazia = inventario fecha.

    Esta funcao e o que a bateria exercita sobre copias descartaveis da pasta, para cada eixo ter
    cena propria em vez de um interruptor so.
    """
    do_disco = _arquivos_do_disco(pasta)
    achados: list[str] = []
    for nome in do_disco:
        if Path(nome).suffix.lower() not in SUFIXOS_DE_IMAGEM:
            # DECISAO DECLARADA: a pasta e so de capturas. Arquivo que nao e imagem nao tem onde ser
            # declarado -- e se ganhasse uma linha na declaracao, a declaracao deixaria de descrever
            # o que uma pessoa precisa OLHAR. Entao ele reprova, nomeado, e a decisao de onde ele
            # mora e tomada na hora.
            achados.append(f"{nome}: arquivo que nao e captura dentro da pasta das capturas")
            continue
        if nome not in declaradas:
            achados.append(f"{nome}: imagem no disco sem declaracao")
    for nome in sorted(declaradas):
        if nome not in do_disco:
            achados.append(f"{nome}: declaracao sem imagem correspondente no disco")
            continue
        achados.extend(_problemas_dos_campos(nome, declaradas[nome]))
    return achados


def _copia_descartavel(tmp_path: Path) -> Path:
    """Uma copia da pasta das capturas, para a bateria mexer sem tocar na arvore."""
    destino = tmp_path / "tutorial"
    shutil.copytree(RAIZ / PASTA_DAS_CAPTURAS, destino)
    return destino


# ------------------------------------------------------------------------------------------------
# CONTROLE POSITIVO: o inventario de hoje fecha, e a guarda olhou de verdade
# ------------------------------------------------------------------------------------------------


def test_o_inventario_das_capturas_fecha_nas_duas_pontas():
    """EIXO: imagem sem declaracao reprova, e declaracao sem imagem reprova.

    Motivo esperado, se falhar: ou entrou captura nova em `frontend/public/tutorial/` e ninguem a
    conferiu -- e conferir e abrir a imagem e olhar, nao editar esta lista --, ou uma imagem saiu e a
    declaracao dela sobrou.

    A guarda nao enxerga pixel nenhum: ela cobra que uma PESSOA tenha olhado e assinado. O veredito
    vale o quanto vale quem o escreveu, e o limite dessa leitura esta em `LIMITE_DA_CONFERENCIA`.
    """
    pasta = RAIZ / PASTA_DAS_CAPTURAS
    assert pasta.is_dir(), f"a pasta das capturas sumiu: {PASTA_DAS_CAPTURAS}"
    do_disco = _arquivos_do_disco(pasta)
    # A GUARDA TEM DE TER OLHADO. Universo vazio fecha com qualquer declaracao, e e assim que esta
    # familia de varredura falha calada.
    assert len(do_disco) >= 10, (
        f"a pasta das capturas tem so {len(do_disco)} arquivo(s). A varredura pode estar cega, e "
        "universo vazio fecha contra qualquer declaracao."
    )
    assert len(do_disco) == CAPTURAS_MEDIDAS, (
        f"a pasta tem {len(do_disco)} captura(s) e esta escrito {CAPTURAS_MEDIDAS}. Igualdade exata, "
        "nao piso: captura nova e decisao para tomar na hora, nao numero para atualizar."
    )
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert not achados, (
        "o inventario das capturas do tutorial nao fecha:\n"
        + "\n".join(f"  {linha}" for linha in achados)
        + "\n\nNenhum portao deste repositorio enxerga pixel: `.png` e binario comprimido e o regex "
          "nunca casa. Quem ve a imagem e uma pessoa, e e por isso que a declaracao diz QUEM e "
          "QUANDO. Abra a imagem, olhe, e escreva o que viu."
    )


def test_o_conjunto_de_sufixos_de_imagem_sai_do_disco():
    """EIXO: sufixo novo na pasta das capturas reprova pedindo decisao, em vez de entrar calado.

    Motivo esperado, se falhar: a pasta ganhou um tipo de arquivo que `SUFIXOS_DE_IMAGEM` nao
    conhece. O conjunto e MEDIDO do disco e nao suposto -- supor `{.png, .jpg, .svg, ...}` para o
    caso de um dia precisar e escrever cobertura que nada sustenta.
    """
    medidos = {Path(nome).suffix.lower() for nome in _arquivos_do_disco(RAIZ / PASTA_DAS_CAPTURAS)}
    assert medidos == SUFIXOS_DE_IMAGEM, (
        f"a pasta tem os sufixos {sorted(medidos)} e esta declarado {sorted(SUFIXOS_DE_IMAGEM)}. "
        "Tipo novo de arquivo na pasta das capturas e decisao para tomar na hora."
    )
    assert len(LIMITE_DA_CONFERENCIA) > 200, "o limite da conferencia esta sem motivo escrito"
    assert "ondicao de saida" in LIMITE_DA_CONFERENCIA, "o limite esta sem condicao de saida"
    assert len(METODO_DO_CONSERTO) > 40, "o metodo do conserto esta sem descricao"


def test_o_caminho_legitimo_continua_passando():
    """A guarda nao pode gritar no legitimo: a pasta de hoje, copiada e intacta, fecha.

    Guarda que reprova o caminho normal acaba desligada, e esse e o principio que este repositorio
    ja aplicou ao deixar `.venv` fora do padrao congelado do portao.
    """
    import tempfile

    with tempfile.TemporaryDirectory() as tmp:
        pasta = _copia_descartavel(Path(tmp))
        assert problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS) == []


# ------------------------------------------------------------------------------------------------
# BATERIA DE FALSIFICACAO, um eixo por caso. Vermelho por guarda vizinha nao conta.
# ------------------------------------------------------------------------------------------------


def test_imagem_nova_sem_declaracao_reprova(tmp_path):
    """EIXO 1: o universo sai DO DISCO, entao `.png` novo reprova sem ninguem editar o teste.

    E a mutacao que derruba esta guarda esta nomeada: trocar `_arquivos_do_disco` por uma lista
    literal. O caso de baixo mede exatamente isso.
    """
    pasta = _copia_descartavel(tmp_path)
    (pasta / "14-nova-captura.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert any("14-nova-captura.png" in a and "sem declaracao" in a for a in achados), achados


def test_a_derivacao_do_disco_e_o_que_segura_o_eixo_1(tmp_path):
    """EIXO 1, o outro lado: com lista literal no lugar da derivacao, a imagem nova PASSA.

    Isto nao e decoracao. A guarda inteira vale o que vale a derivacao: se o universo virar a lista
    das catorze capturas de hoje, o arquivo novo some do universo e o inventario fecha vazio -- a
    guarda fica verde justamente porque parou de enxergar. Este caso prende a diferenca entre as
    duas versoes, e a bateria de mutacao da PR exercitou a mesma troca na arvore de verdade.
    """
    pasta = _copia_descartavel(tmp_path)
    (pasta / "14-nova-captura.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    def _lista_literal(_pasta: Path) -> list[str]:
        return sorted(CAPTURAS_CONFERIDAS)

    verdadeiro = globals()["_arquivos_do_disco"]
    try:
        globals()["_arquivos_do_disco"] = _lista_literal
        assert problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS) == [], (
            "com lista literal a imagem nova deveria passar calada; se ela ja reprova por outro "
            "motivo, o eixo 1 esta sendo medido por guarda vizinha e nao por este teste"
        )
    finally:
        globals()["_arquivos_do_disco"] = verdadeiro
    assert any("14-nova-captura.png" in a for a in problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS))


def test_declaracao_orfa_reprova(tmp_path):
    """EIXO 2: imagem removida ou renomeada deixa a declaracao dela vermelha."""
    pasta = _copia_descartavel(tmp_path)
    (pasta / "12-rosca.png").unlink()
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert any("12-rosca.png" in a and "sem imagem correspondente" in a for a in achados), achados


def test_quase_certo_por_caixa_no_nome_reprova(tmp_path):
    """EIXO 3a: nome que difere so por caixa NAO casa a declaracao. O casamento de nome e exato.

    DECISAO DECLARADA: sufixo compara em minusculas (`.PNG` e imagem), nome compara EXATO. Nome que
    casasse por caixa deixaria `02-Principal.png` herdar o veredito de `02-principal.png`, que e um
    arquivo diferente que ninguem olhou. O git distingue os dois; a declaracao tambem.
    """
    pasta = _copia_descartavel(tmp_path)
    (pasta / "12-rosca.png").rename(pasta / "12-Rosca.png")
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert any("12-Rosca.png" in a and "sem declaracao" in a for a in achados), achados
    assert any("12-rosca.png" in a and "sem imagem correspondente" in a for a in achados), achados


def test_quase_certo_por_extensao_em_maiuscula_reprova(tmp_path):
    """EIXO 3b: `.PNG` conta como imagem e tem de ser declarado -- nao escapa por caixa do sufixo.

    O outro veredito possivel seria tratar `.PNG` como arquivo que nao e imagem. Os dois reprovam, e
    a escolha importa pela MENSAGEM: dizer `imagem sem declaracao` manda abrir a imagem e olhar, que
    e o que fecha a classe; dizer `nao e captura` mandaria mover o arquivo.
    """
    pasta = _copia_descartavel(tmp_path)
    (pasta / "14-nova.PNG").write_bytes(b"\x89PNG\r\n\x1a\n")
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert any("14-nova.PNG" in a and "sem declaracao" in a for a in achados), achados
    assert not any("14-nova.PNG" in a and "nao e captura" in a for a in achados), achados


def test_quase_certo_por_acento_e_por_espaco_no_nome_reprova(tmp_path):
    """EIXO 3c: acento e espaco no nome nao casam a declaracao. Mesmo criterio: nome exato."""
    pasta = _copia_descartavel(tmp_path)
    (pasta / "12 rosca.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (pasta / "12-roscá.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert any("12 rosca.png" in a and "sem declaracao" in a for a in achados), achados
    assert any("12-roscá.png" in a and "sem declaracao" in a for a in achados), achados


def test_arquivo_que_nao_e_imagem_na_pasta_reprova(tmp_path):
    """EIXO 5: `.md` ou `.svg` dentro da pasta das capturas reprova, com a decisao escrita.

    DECISAO DECLARADA: a pasta e so de captura. Um `.md` ali nao tem onde ser declarado, e dar uma
    linha a ele faria a declaracao deixar de descrever o que uma pessoa precisa OLHAR. A declaracao
    mora em `tests/`, que e onde este repositorio ja guarda os inventarios declarados.
    """
    pasta = _copia_descartavel(tmp_path)
    (pasta / "LEIAME.md").write_text("nota solta", encoding="utf-8")
    (pasta / "icone.svg").write_text("<svg/>", encoding="utf-8")
    achados = problemas_do_inventario(pasta, CAPTURAS_CONFERIDAS)
    assert any("LEIAME.md" in a and "nao e captura" in a for a in achados), achados
    assert any("icone.svg" in a and "nao e captura" in a for a in achados), achados


def test_declaracao_sem_quem_ou_sem_quando_reprova(tmp_path):
    """EIXO 4: os tres campos sao prometidos, entao a falta de um reprova nomeando o campo.

    Motivo esperado, se falhar: a promessa dos tres campos passou a ser prosa. Declaracao com o
    campo vazio e pior que declaracao ausente -- ela parece conferida.
    """
    pasta = _copia_descartavel(tmp_path)
    base = dict(CAPTURAS_CONFERIDAS)
    original = base["12-rosca.png"]

    base["12-rosca.png"] = ("", original[1], original[2])
    assert any("12-rosca.png" in a and "QUEM" in a for a in problemas_do_inventario(pasta, base))

    base["12-rosca.png"] = (original[0], "", original[2])
    assert any("12-rosca.png" in a and "QUANDO" in a for a in problemas_do_inventario(pasta, base))

    base["12-rosca.png"] = (original[0], "15/12/2026", original[2])
    assert any("12-rosca.png" in a and "QUANDO" in a for a in problemas_do_inventario(pasta, base))

    base["12-rosca.png"] = (original[0], original[1], "limpa")
    assert any("12-rosca.png" in a and "VEREDITO" in a for a in problemas_do_inventario(pasta, base))

    base["12-rosca.png"] = (original[0], original[1])
    assert any("12-rosca.png" in a and "tres campos" in a for a in problemas_do_inventario(pasta, base))

    # E o legitimo de volta: com os tres campos a mesma declaracao passa. Guarda que reprova tudo
    # nao reprova nada.
    base["12-rosca.png"] = original
    assert problemas_do_inventario(pasta, base) == []
