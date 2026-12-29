"""PINOS DA SUPERFICIE DO DOSSIE DE AUDITORIA (entrega E3 do plano do pos-passo 7).

SEIS CRITERIOS, E NAO SETE. A primeira versao deste arquivo dizia "os sete criterios" na pendencia de
`evidence.py`, e o plano do pos-passo 7 repetia o numero. Medido por `ast` sobre as chamadas de
`_criterion` dentro de `_relevance_of_analysis`, nesta arvore: sao SEIS sitios. Quem conta sete
provavelmente esta contando as DUAS formas do resultado de abrangencia temporal (a contagem de meses e
`Sem coluna de data`) como dois criterios. A medida entra com o commit que migra o texto, em
`tests/test_frases_do_dossie.py::test_o_alcance_dos_sitios_e_derivado_e_total`, que deriva o numero do
fonte e reprova se ele mudar.

O motivo de o arquivo ser proprio esta em `tests/pinos_relatorio.py` e vale igual aqui.

O QUE ESTA SUPERFICIE TEM DE PARTICULAR, e e isto que decidiu o desenho do pos-7: o dossie tem SELO.
`hash_do_dossie` e calculado sobre os bytes GRAVADOS, antes da normalizacao -- entao regenerar o texto
de um dossie antigo em outro idioma QUEBRA o selo de toda revisao ja assinada. So o irmao
{chave, args} novo, em dossie novo, e compativel. E por isso que a decisao 1 do dono (17/12) vale aqui
com mais forca do que em qualquer outra superficie.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "dossie"
ENTREGA = "E3"

INSTRUMENTOS = ("tests/pinos_dossie.py", "tests/ancora_do_dossie.py", "tests/cenas_do_dossie.py",
                "tests/test_frases_do_dossie.py")
PREFIXO_DO_GOLDEN = "dossie"

SAIDA = ("E3 do plano do pos-passo 7: uma PR de mecanismo e depois o ingles, com o par {chave, args} "
         "gravado ao lado do texto -- so em dossie NOVO, porque o selo do dossie antigo nao admite "
         "regeneracao")

SELO = ("o selo pesa aqui: `hash_do_dossie` cobre os bytes gravados antes de `_normalizar_dossie`, "
        "entao o texto deste sitio so muda de idioma em dossie novo. " + SAIDA)

# COMO ESTA SUPERFICIE E CHAMADA NO README, e por que o nome mora AQUI e nao num mapa central.
#
# A secao do README que diz o que sai em ingles e DERIVADA (veja `scripts/secao_de_idiomas.py`), e
# derivar exige um nome legivel por superficie. Um mapa central de nomes seria mais um lugar a
# envelhecer -- e, pior, seria um arquivo COMPARTILHADO que toda PR de superficie teria de editar,
# que e exatamente o que estes arquivos existem para impedir. Com o nome aqui, a superficie carrega o
# proprio rotulo publico e a ordem em que ela aparece na lista.
NOME_PUBLICO = "o dossiê de auditoria"
ORDEM_PUBLICA = 2

ARQUIVOS: dict[str, Pendencia] = {
    "audit_report.py": Pendencia(
        300, "o documento do dossie: os titulos das nove secoes, as linhas de conciliacao, de "
             "linhagem e de integridade, e o vocabulario de celula das tabelas. " + SELO, SAIDA),
    "evidence.py": Pendencia(
        184, "os sete criterios (`criterio`, `porque`, com o `codigo` ao lado) e o resultado textual "
             "de cada teste (`metodo`, `hipotese`, `leitura`, `ressalvas`), mais os motivos do "
             "parecer. Os ENUMS ja saem por codigo desde o passo 4 e nao estao nestes 184. " + SELO,
        SAIDA),
    "audit_checks.py": Pendencia(
        168, "os vinte e dois itens do checklist (`pergunta`, `evidencia`, `risco`, `recomendacao`, "
             "com o `codigo` ao lado). A `evidencia` de parte deles e montada A PARTIR DO DADO e, "
             "quando for, cai na gaveta DADO do plano -- dado nao se traduz --, e a separacao entre "
             "as duas e trabalho da E3, nao desta PR: aqui as duas estao juntas na contagem, que e o "
             "lado conservador (prosa a mais, nunca prosa a menos). " + SELO, SAIDA),
    "audit.py": Pendencia(
        41, "o texto da trilha de eventos: o que o analista fez, em ordem, com data. Ele e gravado "
            "evento a evento no cofre. " + SELO, SAIDA),
    "identidade.py": Pendencia(
        18, "os avisos de identidade que o dossie imprime ao lado de um valor (`valor gravado nao "
            "reconhecido`, `texto cortado`, `valor de tipo `). O RESTO de `identidade.py` ja esta no "
            "catalogo desde o passo 6 -- estes 18 sao o que sobrou, e sao do dossie. " + SELO, SAIDA),
}
