"""PINOS DA GRAMATICA DE ROTULO -- a superficie que o plano nao previa, e por que ela existe.

DIVERGENCIA DECLARADA DO PLANO, com a medida ao lado. O plano do pos-passo 7 nomeia cinco arquivos de
pino (`relatorio`, `dossie`, `tela`, `painel`, `graficos`). Medido no inventario, sobram seis literais
de `rotulos.py` que nao cabem em nenhum dos cinco, e a razao e estrutural, nao de arrumacao: o ROTULO
HUMANIZADO DE COLUNA e lido por TODAS as superficies -- o resumo ja entregue, o relatorio completo, o
dossie, o painel e a tela imprimem o mesmo rotulo pela mesma funcao. Declara-lo dentro de uma delas
faria a PR de qualquer outra ter de editar aquele pino, que e exatamente o que os arquivos por
superficie existem para impedir. Entao ele tem pino proprio, e a divergencia esta no corpo da PR.

ELE JA E FURO DECLARADO, e com tamanho pinado: no pseudo-idioma do resumo esta e a classe (iii-b) --
"texto que o produto gerou a partir do dado" --, reconhecida CHAMANDO o produto (`friendly_name` sobre
as colunas do perfil) e nao por lista. O que esta aqui e o lado FONTE do mesmo furo.

AS DUAS CONDICOES DE SAIDA DO ITEM 5 DA E1 MORAM JUNTO DO QUE ELAS CONDICIONAM, e nao num teste
solto: elas falam das tabelas deste mesmo arquivo de produto, e quem for mexer nelas passa por aqui.
As asercoes estao em `tests/test_gavetas_neutras_de_idioma.py`.
"""

from __future__ import annotations

from inventario_de_texto import Pendencia

SUPERFICIE = "rotulo"
ENTREGA = "transversal: entra junto com a primeira superficie que precisar do rotulo traduzido"

INSTRUMENTOS = ("tests/pinos_rotulo.py", "tests/test_gavetas_neutras_de_idioma.py")
PREFIXO_DO_GOLDEN = "rotulo"

SAIDA = ("junto com a primeira superficie que precise do rotulo humanizado em ingles alem do que "
         "`ENGLISH` ja cobre; a condicao que derruba a neutralidade das tabelas esta pinada em "
         "`tests/test_gavetas_neutras_de_idioma.py`")

# COMO ESTA SUPERFICIE E CHAMADA NO README, e por que o nome mora AQUI e nao num mapa central.
#
# A secao do README que diz o que sai em ingles e DERIVADA (veja `scripts/secao_de_idiomas.py`), e
# derivar exige um nome legivel por superficie. Um mapa central de nomes seria mais um lugar a
# envelhecer -- e, pior, seria um arquivo COMPARTILHADO que toda PR de superficie teria de editar,
# que e exatamente o que estes arquivos existem para impedir. Com o nome aqui, a superficie carrega o
# proprio rotulo publico e a ordem em que ela aparece na lista.
NOME_PUBLICO = "os nomes de coluna que o programa não reconhece"
ORDEM_PUBLICA = 6

ARQUIVOS: dict[str, Pendencia] = {
    "rotulos.py": Pendencia(
        6, "os seis literais que sobram depois do recorte do passo 6, e os tres grupos sao "
           "diferentes: (a) duas palavras PORTUGUESAS que sao VALOR de `ENGLISH` (`pais`, "
           "`funcionario`) -- `ENGLISH` mapeia token ingles para palavra portuguesa, e em `en-US` o "
           "que sai e a CHAVE, por isso a tabela e neutra POR AUSENCIA e nao por desenho; (b) uma "
           "delas tambem e valor de `MASCULINE`, a tabela de genero, que so e consultada quando a "
           "gramatica do idioma diz `tem_genero` -- hoje so o portugues diz; (c) duas expressoes "
           "regulares COM ACENTO que reescrevem rotulo redundante (`Mediana de media de` -> "
           "`Mediana de`), que nao sao tecnicas por forma justamente porque trazem portugues dentro, "
           "mais o fragmento `ma` de uma delas. " + SAIDA, SAIDA),
}

# A DIVIDA DE HOMONIMIA DESTA SUPERFICIE E ZERO, e o zero e DECLARACAO e nao ausencia -- a tabela existe
# vazia de proposito, porque o contrato dos pinos exige que toda superficie diga quanto deve por
# homonimia, e "nao declarei" e indistinguivel de "nao medi".
#
# E O ZERO AQUI E O CASO MAIS FORTE DA SERIE CONTRA ESTREITAR A REGRA DA GAVETA. `rotulos.py` tem 93
# literais na gaveta CATALOGO por coincidencia de valor -- as tabelas `PHRASES` (50), `PORTUGUESE` (31),
# `ENGLISH` (11) e `FEMININE` (1) --, e NENHUM deles e divida: os 93 sao gemeo congelado, sustentados por
# `test_rotulos_por_idioma.py::test_os_rotulos_do_catalogo_sao_exatamente_as_tabelas_do_modulo`, que
# compara as tabelas deste modulo com a familia `rotulos.coluna.*` do catalogo nos DOIS sentidos. Uma
# regra estreitada para "coincidencia com valor de chave que ESTA superficie cita" mandaria os 93 para
# esta conta, e os 93 estao certos onde estao.
HOMONIMOS: dict[str, int] = {}
