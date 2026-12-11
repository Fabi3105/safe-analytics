"""O teste de tela nao pode guardar conhecimento de redacao em portugues.

Depois que o e2e passou a ser ancorado em `data-testid`, achar elemento ficou independente da
redacao. Afirmar valor nao ficou: enquanto a API devolver o rotulo em portugues como identidade
(`evidence.py:523,531,533`), comparar a tela com a API e comparar duas strings em portugues. A regra
que resta, e que este teste guarda, e que o e2e nao tenha um lado proprio dessa comparacao: todo
valor esperado vem bruto da API ou do proprio DOM. Mapa de rotulo dentro do e2e esconderia a troca
de rotulo por codigo do passo 4 em vez de deixa-la reprovar, e esconder e o defeito.

Um teste so, de proposito: as tres guardas abaixo sao uma afirmacao unica sobre o mesmo arquivo, e
dividir em tres funcoes mudaria a contagem da suite sem acrescentar cobertura.

Comentario nao e guarda: o cabecalho do jornada.mjs descreve esta regra, e este arquivo e o que a
torna executavel.
"""

from __future__ import annotations

from pathlib import Path

from rotulos_0_22 import ROTULOS_0_22

RAIZ = Path(__file__).resolve().parents[1]
JORNADA = RAIZ / "frontend" / "e2e" / "jornada.mjs"
FONTES = ("evidence.py", "audit_checks.py", "service.py")

# O unico rotulo que o e2e ainda escreve.
#
# Por que: hoje `checklist[].status` chega da API ja como o rotulo de exibicao, e a etapa
# `auditoria-ler` precisa contar quantos itens estao conformes para conferir o cartao da tela contra
# a API. Nao ha identidade estavel para contar por ela, entao o rotulo entra escrito, uma vez so.
#
# Condicao de saida: o passo 4 do roteiro de i18n acrescenta `codigo` aos enums; quando a tela expuser
# `data-status` e o dossie trouxer `parecer.checklist_codigo`, a contagem passa a ser por codigo e
# esta excecao sai junto com a linha. Qualquer segundo rotulo nao entra aqui sem decisao do dono.
PERMITIDO = "Conforme"


def literais(texto: str):
    """(linha, conteudo) de cada literal de string do arquivo, fora de comentario.

    Varredura por caractere, e nao por regex, porque o arquivo tem `"http://127.0.0.1"` dentro de
    string e `'[data-testid="resposta"]'` com aspas de um tipo dentro do outro: regex ingenua
    confunde os dois casos e a guarda falharia aberta.
    """
    i, linha, fim = 0, 1, len(texto)
    while i < fim:
        atual = texto[i]
        se_segue = texto[i + 1:i + 2]
        if atual == "\n":
            linha += 1
            i += 1
        elif atual == "/" and se_segue == "/":
            while i < fim and texto[i] != "\n":
                i += 1
        elif atual == "/" and se_segue == "*":
            termino = texto.find("*/", i + 2)
            termino = fim if termino < 0 else termino + 2
            linha += texto.count("\n", i, termino)
            i = termino
        elif atual in "\"'`":
            aspas, abriu, comeco = atual, linha, i + 1
            i += 1
            while i < fim:
                if texto[i] == "\\":
                    i += 2
                    continue
                if texto[i] == aspas:
                    break
                if texto[i] == "\n":
                    linha += 1
                i += 1
            yield abriu, texto[comeco:i]
            i += 1
        else:
            i += 1


def _palavra_inteira(rotulo: str, conteudo: str) -> bool:
    """`Alta` dentro de `Altamente` nao conta; `Alta` dentro de `Situacao: Alta` conta."""
    inicio = 0
    while True:
        posicao = conteudo.find(rotulo, inicio)
        if posicao < 0:
            return False
        antes = conteudo[posicao - 1] if posicao else ""
        depois = conteudo[posicao + len(rotulo):posicao + len(rotulo) + 1]
        if not (antes.isalnum() or antes == "_") and not (depois.isalnum() or depois == "_"):
            return True
        inicio = posicao + 1


def test_e2e_nao_guarda_rotulo_de_tela():
    assert JORNADA.is_file(), f"{JORNADA} nao existe"
    texto = JORNADA.read_text(encoding="utf-8")
    encontrados = list(literais(texto))
    assert encontrados, "nenhum literal de string lido no jornada.mjs: a varredura falhou aberta"

    # 1. Premissa do conjunto congelado: ele tem de descrever os rotulos que o produto usa hoje.
    #    Sem isto, renomear um rotulo no Python deixaria a guarda 2 verde por vacuidade.
    fontes = {nome: (RAIZ / "src" / "safe_analytics" / nome).read_text(encoding="utf-8") for nome in FONTES}
    ausentes = sorted(r for r in ROTULOS_0_22
                      if not any(f'"{r}"' in t or f"'{r}'" in t for t in fontes.values()))
    assert not ausentes, (
        "rotulos de ROTULOS_0_22 que nao existem mais como literal em "
        + ", ".join(FONTES)
        + f": {ausentes}. Se foram renomeados de proposito, atualize tests/rotulos_0_22.py no mesmo commit."
    )

    # 2. Nenhum rotulo de exibicao escrito dentro do e2e, exceto o permitido.
    intrusos = [
        f"{JORNADA.name}:{linha}: {rotulo!r} em {conteudo[:80]!r}"
        for linha, conteudo in encontrados
        for rotulo in sorted(ROTULOS_0_22)
        if rotulo != PERMITIDO and _palavra_inteira(rotulo, conteudo)
    ]
    assert not intrusos, (
        "o e2e passou a guardar rotulo de tela; o valor esperado tem de vir da API ou do DOM:\n"
        + "\n".join(intrusos)
    )

    # 3. A excecao e exatamente uma, numa linha so: divida inventariada, nao porta aberta.
    ocorrencias = [linha for linha, conteudo in encontrados if _palavra_inteira(PERMITIDO, conteudo)]
    assert len(ocorrencias) == 1, (
        f"{PERMITIDO!r} e a unica excecao e vale por uma ocorrencia so; achei {len(ocorrencias)} "
        f"nas linhas {sorted(set(ocorrencias))}. Precisando de outra, decida com o dono antes."
    )
