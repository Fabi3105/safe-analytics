"""O unico mapa dos rotulos de exibicao dos enums de auditoria. Identidade e o codigo, nunca o texto.

Antes do passo 4 do roteiro de i18n, o texto em portugues era as duas coisas ao mesmo tempo: o que o
auditor le e a chave pela qual o programa decidia. Isso significa que editar a REDACAO de um rotulo
mudava o PARECER -- um painel divergente deixava de bloquear, o paragrafo de diagnostico sumia do PDF
e a cor na tela trocava, tudo sem nenhum teste ficar vermelho. Esse defeito tem nome no roteiro (R1)
e este modulo e a metade dele que some: daqui para frente o codigo e a identidade e o rotulo e so
apresentacao.

COMO USAR, e o que nao fazer aqui dentro:

  - sempre `CODIGO -> rotulo`. Quem precisa decidir compara codigo com codigo. Quem precisa
    escrever para o leitor pega o rotulo aqui.
  - os mapas de EXIBICAO deste modulo nao tem inverso, de proposito. Rotulo de exibicao que volta a
    virar identidade e o defeito de novo, e e por isso que `SITUACAO`, `CHECKLIST` e as outras sete
    tabelas vivas so se leem no sentido `CODIGO -> rotulo`.
  - o unico mapa inverso do backend MORA AQUI, na secao congelada do fim do arquivo:
    `GRAVADOS_0_22` e rotulo -> codigo, para os oito enums. Ele e congelado de proposito e nao
    acompanha rename -- derivado do mapa vivo, renomear um rotulo fazia o dossie JA GRAVADO parar de
    ser entendido. Esta frase negava a existencia dessa tabela aqui e apontava para `service`, o que
    era errado por tres lados ao mesmo tempo depois de `81bbb7b`: a tabela entrou neste arquivo, a
    funcao que a le saiu de `service`, e ela deixou de servir a dois motivos so.
  - a funcao que consulta esse inverso e `identidade.codigo_de_rotulo`.
    `service._codigo_de_rotulo` e so o nome reimportado, para quem ja o chamava. Quem a chama, e
    quantos sao, nao fica escrito aqui: fato contavel em prosa solta foi um achado desta serie
    (prosa afirmando numero sem nada que a sustente). O inventario dos chamadores e EXECUTAVEL, em
    `tests/test_identidade_auditoria.py::test_os_chamadores_do_mapa_inverso_estao_inventariados`.
  - a ORDEM de declaracao de cada enum e a ordem canonica do campo, e ela e usada para ordenar
    (achado por relevancia em `evidence.evaluate_findings`, ponto por severidade em
    `audit_checks.audit_points`). Mudar a ordem das linhas muda a ordenacao do dossie.
  - este modulo NAO e o lugar de consertar logica. Se um teste reprova por causa de um rotulo, o
    conserto e no codigo que compara, nunca no texto daqui.

O QUE NAO ESTA AQUI, dito para ninguem procurar:

  - as chaves dos dicionarios GRAVADOS no cofre (`reprodutibilidade.contagem` e
    `parecer.checklist`). Elas sao texto em portugues por coincidencia historica, mas nao sao
    rotulo: sao formato de arquivo, congelado porque o `sha256` do dossie prende a revisao do
    auditor. Ficam escritas a mao em `evidence.py`, e `tests/test_cofre_dossie.py` as cobra.
  - os 15 rotulos legados da tela (`Conciliado`, `Estavel`, `Integra`, `Significativo`...), que o
    backend ainda entrega como texto solto ou booleano. Nao sao enum do dossie; sao trabalho do
    passo 6.
  - homonimos: a "Media" de `medida_recomendada` em `evidence.py` e a "Media" de severidade aqui
    sao textos iguais e coisas diferentes. O catalogo dos passos 6 e 7 tem de dar chave distinta a
    cada um e nunca deduplicar por valor; a traducao divergindo e a prova de que a regra esta certa.
  - aliases de SQL, ids de painel e nomes de medida DAX. Ficam em portugues como IDENTIFICADORES, e
    renomear qualquer um deles invalida analise gravada e o modelo do cliente. Decisao registrada
    aqui para nao se perder, e nada neste passo mexe neles.
"""

from __future__ import annotations

# parecer.situacao (evidence.py)
SITUACAO = {
    "apta": "Apta",
    "apta_com_ressalvas": "Apta com ressalvas",
    "nao_apta": "Não apta",
}

# revisao.decisao (service.py)
DECISAO = {
    "aprovado": "Aprovado",
    "aprovado_com_ressalvas": "Aprovado com ressalvas",
    "reprovado": "Reprovado",
}

# checklist[].status (audit_checks.py)
CHECKLIST = {
    "conforme": "Conforme",
    "atencao": "Atenção",
    "nao_conforme": "Não conforme",
    "nao_aplicavel": "Não aplicável",
}

# reprodutibilidade.paineis[].status (evidence.py)
REPRODUCAO = {
    "reproduzido": "Reproduzido",
    "divergente": "Divergente",
    "fonte_alterada": "Fonte alterada",
    "com_erro": "Com erro",
}

# resultados[].relevancia (evidence.py). Ordem = da mais relevante para a menos.
RELEVANCIA = {
    "alta": "Alta",
    "moderada": "Moderada",
    "baixa": "Baixa",
    "limitacao": "Limitação",
    "nao_sustentada": "Não sustentada",
}

# criterios_analise[].avaliacao (evidence.py)
AVALIACAO = {
    "adequado": "Adequado",
    "atencao": "Atenção",
    "insuficiente": "Insuficiente",
    "nao_aplicavel": "Não aplicável",
}

# pontos[].severidade (audit_checks.py). Ordem = da mais grave para a menos.
SEVERIDADE = {
    "alta": "Alta",
    "media": "Média",
}

# aptidao.faixa (evidence.py)
FAIXA = {
    "alta": "Alta",
    "adequada": "Adequada",
    "baixa": "Baixa",
    "insuficiente": "Insuficiente",
}

# Os oito enums, por nome de campo. O nome e o que separa homonimo de homonimo: `severidade.alta` e
# ma noticia, `relevancia.alta` e boa e `faixa.alta` e outra coisa ainda. Quem resolve codigo sem
# dizer de qual enum esta falando acabou de reintroduzir o defeito num lugar novo.
ENUMS = {
    "situacao": SITUACAO,
    "decisao": DECISAO,
    "checklist": CHECKLIST,
    "reproducao": REPRODUCAO,
    "relevancia": RELEVANCIA,
    "avaliacao": AVALIACAO,
    "severidade": SEVERIDADE,
    "faixa": FAIXA,
}

# Todo rotulo de exibicao que este modulo define. Fora daqui, nenhum deles pode aparecer como
# literal em src/safe_analytics nem em frontend/src -- e tests/test_sem_rotulo_literal.py varre e
# reprova. As excecoes sao inventariadas la, com arquivo, linha, justificativa e contagem.
ROTULOS = frozenset(rotulo for enum in ENUMS.values() for rotulo in enum.values())

# Todo codigo, por enum, para quem precisa validar entrada.
CODIGOS = {nome: tuple(enum) for nome, enum in ENUMS.items()}


# ---------------------------------------------------------------------------------------------
# DAQUI PARA BAIXO NADA MUDA, NUNCA. Esta tabela nao e mapa de exibicao.
# ---------------------------------------------------------------------------------------------
#
# Os rotulos exatamente como a versao 0.22 os GRAVOU no cofre, com o codigo de cada um. Serve para
# UMA coisa so: `service._normalizar_dossie` ler um dossie que foi gravado antes do passo 4, quando
# o campo `codigo` ainda nao existia.
#
# POR QUE ESCRITA A MAO, e nao invertendo os dicionarios acima. Isto foi medido, nao suposto: com a
# tabela invertida do mapa vivo, renomear um rotulo de exibicao fazia o dossie JA GRAVADO parar de
# ser entendido. Um painel gravado como "Divergente" deixava de virar `divergente`, a contagem caia
# para zero, o painel parava de bloquear o parecer na tela e o paragrafo de diagnostico sumia de um
# PDF reexportado daquele dossie antigo -- em silencio, que e o defeito que o passo 4 existe para
# matar. A mutacao de rotulo do aceite pegou isso, e esta tabela e o conserto.
#
# O texto aqui descreve ARQUIVO JA ESCRITO, e arquivo escrito nao muda de ideia. Renomear um rotulo
# la em cima nao mexe aqui, e e assim que tem de ser. Rotulo novo de verdade (valor que o produto
# comecou a gravar depois de 0.22) nao entra aqui: ele ja nasce com codigo no dossie.
GRAVADOS_0_22 = {
    "situacao": {"Apta": "apta", "Apta com ressalvas": "apta_com_ressalvas", "Não apta": "nao_apta"},
    "decisao": {"Aprovado": "aprovado", "Aprovado com ressalvas": "aprovado_com_ressalvas", "Reprovado": "reprovado"},
    "checklist": {"Conforme": "conforme", "Atenção": "atencao", "Não conforme": "nao_conforme", "Não aplicável": "nao_aplicavel"},
    "reproducao": {"Reproduzido": "reproduzido", "Divergente": "divergente", "Fonte alterada": "fonte_alterada", "Com erro": "com_erro"},
    "relevancia": {"Alta": "alta", "Moderada": "moderada", "Baixa": "baixa", "Limitação": "limitacao", "Não sustentada": "nao_sustentada"},
    "avaliacao": {"Adequado": "adequado", "Atenção": "atencao", "Insuficiente": "insuficiente", "Não aplicável": "nao_aplicavel"},
    "severidade": {"Alta": "alta", "Média": "media"},
    "faixa": {"Alta": "alta", "Adequada": "adequada", "Baixa": "baixa", "Insuficiente": "insuficiente"},
}
