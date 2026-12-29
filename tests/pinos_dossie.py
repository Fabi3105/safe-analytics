"""PINOS DA SUPERFICIE DO DOSSIE DE AUDITORIA (entrega E3 do plano do pos-passo 7).

SEIS CRITERIOS, E NAO SETE. A primeira versao deste arquivo dizia "os sete criterios" na pendencia de
`evidence.py`, e o plano do pos-passo 7 repetia o numero. Medido por `ast` sobre as chamadas de
`_criterion` dentro de `_relevance_of_analysis`, em `d5180c8` e na arvore de hoje: sao SEIS sitios.
Quem conta sete provavelmente esta contando as DUAS formas do resultado de abrangencia temporal (a
contagem de meses e `Sem coluna de data`) como dois criterios. A medida esta em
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

# O QUE A E3a (mecanismo, portugues identico) DERRUBOU, por arquivo, e o que ela DEIXOU.
#
# A E3a migrou o texto que o dossie GRAVA: `_criterion`, `_parecer`, `_result`, `fitness`, `lineage`,
# `reconcile`, a causa de divergencia, os vinte e dois `_item` e o texto da trilha. Cada campo passou
# a ter o irmao `{chave, args}` ao lado, com o portugues gravado byte a byte. 224 chaves `dossie.*`.
#
# O QUE SOBROU, declarado por arquivo abaixo. O recorte da E3a e o texto GRAVADO: o que `audit_report`
# escreve na hora de imprimir (titulo de secao, cabecalho de tabela, vocabulario de celula) nao e
# gravado em lugar nenhum e nao tem onde pendurar irmao -- ele sai na E3b, junto com o ingles.
RESIDUO = ("o que SOBROU depois da E3a (mecanismo): ela migrou o texto GRAVADO, e isto aqui nao e "
           "gravado. " + SELO)

ARQUIVOS: dict[str, Pendencia] = {
    "audit_report.py": Pendencia(
        295, "o documento do dossie: os titulos das nove secoes, os cabecalhos de tabela e o "
             "vocabulario de celula. Caiu de 300 para 295 porque a E3a trocou `brand.SIGNATURE` pela "
             "chave `marca.assinatura` no rodape e passou o rodape do tema por `report.texto_do_tema` "
             "-- o resto deste modulo imprime, e nao grava. " + RESIDUO, SAIDA),
    "evidence.py": Pendencia(
        63, "o que a E3a NAO nomeia, medido: `BAND_NAMES` (a banda do tamanho de efeito), a "
            "`sustentacao` de `_classify`, o `nome` de cada efeito, a `unidade` de cada intervalo e as "
            "quinze entradas do glossario (`CRITERIA_TEXT`). Caiu de 184 para 63: os seis criterios, "
            "os nove resultados textuais, as cinco dimensoes de aptidao, os motivos do parecer e as "
            "tres causas de divergencia sairam por chave. " + RESIDUO, SAIDA),
    "audit_checks.py": Pendencia(
        77, "o que a E3a NAO nomeia, medido: a leitura de cada procedimento (Benford, vazios, chaves, "
            "robustez, sensibilidade, amostra, alteracoes manuais) e a EVIDENCIA de cada item do "
            "checklist. A evidencia esta na gaveta DADO por decisao do dono (17/12) e por isso ela "
            "NAO sai por chave: ela e montada a partir da base. Caiu de 168 para 77 com a `pergunta`, "
            "o `risco`, a `recomendacao` e a `area` dos vinte e dois itens, mais a linhagem e as "
            "quatro situacoes da conciliacao. " + RESIDUO, SAIDA),
    "identidade.py": Pendencia(
        18, "os avisos de identidade que o dossie imprime ao lado de um valor (`valor gravado nao "
            "reconhecido`, `texto cortado`, `valor de tipo `). O RESTO de `identidade.py` ja esta no "
            "catalogo desde o passo 6 -- estes 18 sao o que sobrou, e sao do dossie. " + SELO, SAIDA),
}

# `audit.py` SAIU DA TABELA DE CIMA, e a ausencia e o fato: a E3a migrou os trinta e um nomes de
# evento, os cinco destinos e os sete pedacos de detalhe para `dossie.trilha.*`, e o modulo ficou com
# ZERO prosa. Pino de tamanho zero nao e permitido
# (`test_toda_pendencia_tem_motivo_e_condicao_de_saida_escritos` cobra `prosa > 0`) e pino para arquivo
# sem prosa reprova por conta propria -- a divida acabou, e o jeito de dizer isso e a entrada nao
# existir.
#
# A NOTA QUE ESTAVA AQUI DIZIA QUE A AUSENCIA BASTAVA, E ISSO FICOU FALSO. Ate a E2a, sair da tabela
# tirava junto a POSSE do arquivo, e com ela as 43 chaves que o `audit.py` cita: a derivacao por
# superficie lia so `ARQUIVOS`, entao `chaves_da_superficie("dossie")` deixou de ve-las,
# `pendentes.dossie` do `en-US` declarava 180 onde faltavam 223, e as 43 restantes nao caiam em
# superficie nenhuma -- divida de traducao existente que NINGUEM declarava, e que nao cai nem na lista
# do portao, porque a E3a (com razao) passou a derivar aquela lista do RECORTE DO RESUMO.
#
# A E3a nao podia fechar isso: o conserto mora em `tests/inventario_de_texto.py`, instrumento
# COMPARTILHADO que uma PR de superficie le e nao edita, e ela reportou o furo com um caso que
# afirmava as 43 pelo nome. A E2a (painel HTML em ingles) fechou-o porque precisou da MESMA coisa: o
# `painel.jsx` chegou a prosa zero na mesma semana. O caso daquele furo SAIU no mesmo commit em que a
# posse voltou, e no lugar dele ficou a forma nova da mesma testemunha -- as 43 existem, TEM POSSE e
# contam como divida --, mais o controle de que a tabela de posse e lida de verdade (com ela vazia, as
# 43 tem de CAIR da derivacao). Veja `tests/test_frases_do_dossie.py`.
#
# AS DUAS TABELAS RESPONDEM PERGUNTAS DIFERENTES, e e so isso que mudou: `ARQUIVOS` e DIVIDA e sai
# quando chega a zero; `ARQUIVOS_MIGRADOS` e POSSE e passa a importar justamente quando a divida acaba,
# porque e so entao que o arquivo CITA chave. Veja `inventario_de_texto.arquivos_migrados`, e a mesma
# declaracao em `tests/pinos_painel.py` para o `painel.jsx`.
ARQUIVOS_MIGRADOS: dict[str, str] = {
    "audit.py": (
        "E3a: os 31 nomes de evento, os 5 destinos e os 7 pedacos de detalhe da trilha viraram a "
        "familia `dossie.trilha.*` (43 chaves). A prosa foi a zero e o pino saiu, como manda a regra; "
        "esta entrada devolve a POSSE, que e o que faz as 43 chaves contarem em `pendentes.dossie`. "
        "Medido na E2a: sem ela, `pendentes.dossie` declara 180 e faltam 223."),
}

# A DIVIDA DE HOMONIMIA DESTA SUPERFICIE, por arquivo, que a PR da gaveta CATALOGO (item 69) trouxe.
# MEDIDA em `26cc72a` pelo inventario, nunca ajustada a mao.
#
# O QUE ELA E: literal de prosa portuguesa, escrito A MAO, que a gaveta CATALOGO absolvia so porque o
# valor dele coincide com um texto que o catalogo tambem tem. Ele continua devendo traducao, e agora
# conta. E a SEGUNDA PARCELA da divida: `prosa` mede a gaveta FORA e isto mede a CATALOGO -- para o
# dossie, 453 de prosa mais 73 de homonimia, 526 ao todo.
#
# E `audit.py` ESTA AQUI COM A PROSA EM ZERO, o que e achado desta PR e nao descuido: ele esta em
# `ARQUIVOS_MIGRADOS`, isto e, a prosa dele FOI A ZERO e o pino saiu, como manda a regra. Migrado quer
# dizer "a prosa deste arquivo saiu", e nao "este arquivo nao deve mais nada": a coincidencia de valor
# continuava absolvendo sete literais num arquivo que a tabela de migrados dizia quitado. Os 31 nomes de
# evento NAO estao nesses sete -- eles sao gemeo congelado, sustentado por
# `test_frases_do_dossie.py::test_os_nomes_de_evento_da_trilha_saem_identicos_a_ancora`, que compara o
# literal escrito a mao em `d5180c8` com o que a arvore de hoje renderiza do catalogo.
#
# OS SETE, MEDIDOS SITIO A SITIO: SEIS sao de `DESTINATIONS` -- os cinco nomes de destino, com um deles
# escrito DUAS vezes porque ali o codigo e a palavra coincidem -- e UM e o campo de contagem final de
# `CONTAGENS_FINAIS_DO_DETALHE`. Nenhum dos sete tem caso que o mantenha igual ao catalogo: a tabela de
# destinos nao e comparada com `dossie.trilha.destino.*` por caso nenhum, ao contrario de
# `EVENT_NAMES`. Essa diferenca entre as duas tabelas IRMAS e achado desta PR, e ela e a razao de uma
# estar no lado de gemeo e a outra no de divida.
HOMONIMOS: dict[str, int] = {
    "evidence.py": 38,
    "audit_report.py": 25,
    "audit.py": 7,
    "audit_checks.py": 2,
    "identidade.py": 1,
}
