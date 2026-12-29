# Safe Analytics

- **O problema:** base sigilosa de empresa não pode subir para uma ferramenta na nuvem, e conta feita à mão em planilha não deixa rastro de como o número saiu.
- **Como resolve:** tudo roda no próprio computador, sem internet, sem IA e sem telemetria; a estatística segue regras fixas, publicadas no próprio dossiê, e cada resultado traz o SQL que o gerou, o hash dos dados e uma trilha de auditoria encadeada por hash.
- **Para quem:** analista, consultor ou equipe que recebe base confidencial com dados pessoais, precisa higienizá-la, decidir o que fazer com cada campo pessoal (manter, mascarar, pseudonimizar ou remover) e entregar número que aguenta revisão de terceiro.
- **O que você leva:** relatório em PDF ou Word, resumo executivo, dossiê de auditoria, painel em HTML que abre em qualquer navegador sem internet, pacote para Power BI, base higienizada com dicionário de dados e, para cada pergunta, um script Python e um SQL que refazem a consulta e os dados fora do programa, com o teste estatístico em 11 dos 19 tipos de pergunta.
- **Como roda:** pacote portátil para Windows, aberto de um drive externo sem instalar nada, com cofre local cifrado em AES-256-GCM e chave derivada por scrypt; mais de 1000 testes automatizados e um teste de ponta a ponta na tela.

<!-- A contagem exata da suíte fica só na linha abaixo, e é dela que a trava do CI tira o piso para reprovar suíte que encolhe; a frase visível acima não é lida. -->
<!-- testes-automatizados: 2453 -->

[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)
[![Testes](https://github.com/Fabi3105/safe-analytics/actions/workflows/testes.yml/badge.svg)](https://github.com/Fabi3105/safe-analytics/actions/workflows/testes.yml)

O selo de Testes cobre a suíte automática, que roda em `windows-latest` a cada *pull request*. O teste de ponta a ponta na tela e os que pedem Windows Sandbox ou contêineres Docker não rodam no CI, porque o runner não tem esse ambiente: são rodados à mão antes de cada versão, e estão listados em [Desenvolvimento](#desenvolvimento).

---

Software portátil para analisar dados sigilosos de empresas. Roda a partir de um drive externo, sem instalar nada no computador, sem IA e sem enviar dados para fora da máquina.

## O que faz

1. **Conecta** a arquivos (CSV, TSV, TXT, Excel, Parquet, JSON) ou bancos de dados, inclusive todas as abas de um Excel empilhadas, quando cada aba é um período, sempre em leitura, e **cruza várias fontes** por colunas-chave, medindo cobertura e multiplicação de linhas antes de executar.
   - **Por chave:** uma fonte principal e as que a completam, como pedidos, itens e clientes do mesmo sistema.
   - **Por um campo comum:** fontes de órgãos ou sistemas diferentes, como emprego (MTE), energia (ANEEL), saúde, educação (INEP) e eleição (TSE), ligadas por município, CNPJ ou mês. Cada fonte é levada a esse nível antes de juntar (soma e média das medidas, percentual dos indicadores 0/1, contagem de registros), então nenhuma linha é multiplicada mesmo quando nenhuma fonte tem uma linha por município. As chaves podem ter formatos diferentes: código IBGE de 6 ou 7 dígitos, só números, ou nome sem acento com a UF. Uma fonte sem o mesmo código é ligada pela tradução de outra (o TSE pelo nome e UF, usando a ANEEL, que traz código e nome). Também filtra linhas (só o 2º turno), abre uma medida em % por categoria (votos por candidato) e divide os totais por um denominador (por mil eleitores). A verificação mostra a cobertura de cada fonte antes de executar. A análise compara as fontes entre si: correlação só entre medidas de fontes diferentes, ranking, mediana por UF, e o aviso de que correlação entre lugares não descreve pessoas. **Sugerir automaticamente** reconhece o campo comum pelo formato dos valores (código IBGE, nome do município com UF, CNPJ) e já monta a tradução. Nomes que não acharam o cadastro aparecem com a grafia mais parecida na mesma UF, e só as equivalências aceitas pelo analista entram. Cada relação é comparada também **dentro da mesma UF**, para separar o que é diferença entre estados do que acontece em cada lugar. A configuração pode ser salva como **modelo de cruzamento** e reaproveitada no mês seguinte com **Trocar arquivo**, e a base resumida fica guardada cifrada no cofre: reabrir a análise e gerar o dossiê não refazem o cruzamento.
2. **Protege** dados pessoais, com uma pergunta antes de cada análise: manter, mascarar, pseudonimizar ou remover.
3. **Higieniza** a base com regras escolhidas pelo usuário e registra cada ajuste. Quando a base tem preço unitário e quantidade, cria `valor_total_calculado` (preço × quantidade) para o faturamento não ficar subestimado. Linhas malformadas do CSV, como aspas sem fechar, ficam fora da leitura e são contadas na tela e na auditoria.
   Os problemas mais comuns de dados brutos são tratados, cada um com opção para desligar e só contagens no registro:
   - **Espaços e acentos:** espaços invisíveis (sem quebra, de largura zero) e repetidos no meio do texto; acentos quebrados por codificação errada ("SÃ£o" volta a ser "São").
   - **Valores vazios disfarçados:** N/A, null, erros do Excel (#N/D, #VALOR!, #DIV/0!), "(em branco)".
   - **Números com símbolos:** R$ 1.234,56, 12,5% e negativos contábeis como (1.234,56) e 1.234,56-.
   - **Conversão tolerante:** até 0,5% de valores sem número (como "erro") ou de datas que não existem (31/02) viram vazios e são contados, em vez de a coluna inteira ficar como texto. Códigos com letras e números continuam texto.
   - **Datas:** também aaaa/mm/dd, dd.mm.aaaa, aaaammdd (quando o nome da coluna diz que é data) e formatos misturados na mesma coluna. Datas-sentinela como 01/01/1900 e 31/12/9999 viram ausentes.
   - **Grafias da mesma categoria:** "SAO PAULO" e "Sao Paulo" viram a grafia mais comum ("São Paulo"). Só a grafia minoritária muda: duas grafias com frequência parecida podem ser coisas diferentes e ficam como estão.
   - **Linhas:** linhas totalmente vazias e cabeçalhos repetidos no meio dos dados (arquivos colados) saem da base. O dossiê concilia essas retiradas com a fonte.
4. **Apresenta** a base higienizada, com colunas, preenchimento, resumo e possibilidades, e **ressalta** os pontos mais relevantes por regras estatísticas. O analista escolhe o foco e pode montar cruzamentos próprios.
5. **Analisa** com painéis em SQL visível, editável e com hash de cada resultado. Cada indicador mostra a grandeza (R$, pedidos, dias, %) e o que mede, e um painel de correlação de Spearman mostra quais medidas andam juntas. Também mostra:
   - **comparação** dos 3 meses mais recentes com os mesmos meses do ano anterior, ou com os 3 meses anteriores quando a base tem menos de 15 meses;
   - **margem de erro** de 95% em médias e taxas, e aviso nos grupos com menos de 30 registros;
   - **curva ABC** de produtos ou categorias e **segmentos de clientes** por recência, frequência e valor (RFM);
   - **projeção de 3 meses** por tendência linear, com faixa de previsão de 95%. Com 30 meses ou mais, a regra sazonal (mesmo mês do ano anterior, corrigido pelo crescimento) compete com a reta em previsões feitas a partir dos últimos 6 meses; ela só entra se errar pelo menos 10% menos, e a faixa vem do erro real dessas previsões;
   - **temas nos comentários**, com as palavras que o analista escolhe. A busca ignora acentos e aceita pequenos erros de digitação: palavras de 4 a 7 letras aceitam 1 diferença, de 8 ou mais aceitam 2, sempre com a primeira letra igual. `atras*` encontra atraso, atrasou e atrasado, e uma expressão como `nao chegou` exige as palavras juntas e nessa ordem. Um painel mostra as grafias encontradas, para o analista conferir.
6. **Apresenta** um dashboard interativo com modo apresentação, que verifica novos dados a cada 15 minutos. Cada indicador pode ter uma **meta com semáforo** (verde na meta, amarelo dentro da tolerância, vermelho fora). Quando a atualização traz dados novos, os **alertas** apontam o indicador que saiu ou voltou para a meta e as variações de 10% ou mais (2 pontos nos percentuais).
7. **Entrega** relatórios PDF e Word com a marca do Safe Analytics e do cliente (o logo é enquadrado na tela, com zoom, posição e corte das bordas vazias, na mesma área que aparece no painel e no relatório), e a base higienizada com dicionário de dados, na pasta ou no servidor escolhido, com avisos de segurança. Também exporta o painel para encaminhar junto com o relatório:
   - **Painel em HTML:** um arquivo único que abre em qualquer navegador, sem instalar nada e sem internet. Leva gráficos, indicadores, metas e conclusões daquela versão dos dados, mas não a base nem o SQL. Os filtros ficam de fora.
   - **Pacote para Power BI:** um .zip com a base higienizada em Parquet, o dicionário, a consulta do Power Query, as medidas em DAX equivalentes aos indicadores (mesmo período e mesmas exclusões), os valores de referência para conferir e o painel em HTML.
   - **Resumo executivo em PDF ou Word:** só a capa, os indicadores e as conclusões, cada uma com o gráfico que a sustenta, para encaminhar ao gestor. O relatório completo continua com o analista.

   A pasta de destino pode ser digitada, escolhida na lista ou na janela **Procurar pasta...** do próprio Windows.

   Antes da apresentação, o analista **limpa e ajusta o painel**:
   - **Remove** gráficos e indicadores repetidos ou que não servem, com motivo opcional. Os removidos ficam em "Painéis removidos" e podem ser restaurados no mesmo lugar. Se uma conclusão do resumo usa o painel removido, a tela oferece retirá-la junto.
   - **Retira conclusões** do resumo executivo e as devolve quando quiser.
   - **Reescreve** o título e a explicação de cada gráfico e indicador e os textos de cada conclusão. O texto próprio vale no painel, nos relatórios e no painel exportado, e sobrevive à atualização dos dados. Quando os dados mudam depois da edição, a marca "confira os números" aparece e a conferência antes da entrega avisa.
   - **Vê os painéis que se repetem**: o programa aponta o gráfico com a mesma consulta, o mesmo resultado, o mesmo título ou os mesmos números em outra escala (como a soma e o percentual da soma), e o Pareto que repete a curva ABC. A conferência antes da entrega também avisa.
   - **Organiza**: muda a ordem dos gráficos (↑ ↓, sem recalcular), agrupa em seções como Vendas, Entrega e Clientes, e escreve um comentário do analista abaixo de cada gráfico. Seções e comentários vão para o PDF, o Word e o painel exportado.
   - **Renomeia valores** para a apresentação, como `cama_mesa_banho` para "Cama, mesa e banho", com sugestão automática. Muda só o que aparece: consultas, hashes e dados continuam com os valores originais.

   Cada conclusão do resumo executivo tem um gráfico que a sustenta, inclusive a concentração de vendedores e os cancelamentos, e também em bases sem valor de venda. Os pontos de foco deixam de fora o que é óbvio por construção: colunas que repetem a mesma informação (correlação de 0,95 ou mais, ou o valor calculado contra o preço e a quantidade), grupos de valor fixo (débito sempre tem 1 parcela) e colunas equivalentes (nome, número e código do mesmo candidato). Valores extremos em várias medidas viram um ponto só. Quando a base tem frete, o indicador se chama "Faturamento no período (sem frete)".
8. **Responde perguntas** sobre o peso de cada fator descontando os demais (regressão múltipla validada), comparação, causas prováveis, evolução, mudança entre períodos, combinações, relação, concentração, retorno e meses atípicos, com evidência, SQL visível e próximas perguntas, sem IA. Cada resposta segue a régua de um analista sênior:
   - **Comparar grupos:** médias pelo teste de Alexander-Govern (não supõe variâncias iguais), medianas por Kruskal-Wallis e taxas pelo qui-quadrado, com intervalo de 95% de cada grupo, teste par a par com correção de Holm (Dunn nas medianas) e os grupos que não se distinguem do primeiro colocado. Na soma, diz se o líder ganha por volume ou por valor por registro. Na média, avisa quando valores extremos puxam o resultado e sugere comparar pela mediana; quando todos os grupos empatam, diz que a medida não os separa.
   - **Evolução:** Mann-Kendall com correção de autocorrelação; com 24 meses ou mais e sazonalidade confirmada, o Mann-Kendall sazonal compara cada mês com o mesmo mês dos outros anos. Aponta a mudança de patamar (teste de Pettitt) e diz quando a alta ou a queda foi um degrau, e não um movimento contínuo. O gráfico traz a linha de tendência. Uma inclinação que não passa no teste é apresentada como estimativa sem confirmação, e não como variação típica.
   - **Por que mudou:** compara os meses recentes com os mesmos meses do ano anterior e diz se a mudança supera a oscilação normal (teste t de Welch), com o intervalo de 95% da mudança.
   - **O que mais explica:** a mesma régua para categorias e medidas (variância explicada por categoria ou por dez faixas, o que capta relações em U), teste F e correção de Benjamini-Hochberg para muitas colunas. Colunas que são a própria medida com outro nome (como `valorsalariofixo` para `salario`) ficam fora.
   - **Relação:** intervalo de 95% da correlação, aviso de relação em curva, inclinação prática (quanto uma medida muda por unidade da outra) e leitura do controle por grupo.
   - **Onde está o problema:** cada combinação contra o resto (Welch) com Benjamini-Hochberg, e se o desvio é próprio da combinação ou só a soma dos efeitos das duas colunas.
   - **Concentração:** Gini, HHI e curva de Pareto. **Retorno:** intervalo de Wilson e comparação entre safras trimestrais.
   - **Meses atípicos:** o esperado de cada mês segue a tendência e a época do ano (quando a sazonalidade é confirmada), totais pelo ritmo por dia, e o gráfico mostra realizado e esperado.
   - **Peso de cada fator:** validação cruzada em 5 partes, erros-padrão robustos (HC3), intervalo de cada efeito, correção para várias colunas, alerta de colinearidade (VIF) e retirada de colunas que repetem outra. Com mais colunas do que o modelo comporta, ficam as que mais explicam a medida sozinhas, e não as primeiras da base. Avisa quando poucos registros extremos dominam o erro.
   - **Resumo executivo:** a correlação mais forte traz o intervalo de 95%; o tema que puxa a nota para baixo só vira conclusão se a diferença passar no teste de Welch; os clientes de alto valor sem retorno são comparados com o intervalo típico entre duas compras de quem volta; a tendência do negócio desconta a sazonalidade, e a projeção usa a regra sazonal quando ela erra pelo menos 10% menos que a reta em previsões feitas a partir do passado.
   Também tem modelos clássicos de ciência de dados, todos determinísticos (a mesma base dá a mesma resposta) e explicados em português:
   - **Previsão com sazonalidade:** Holt-Winters, Holt, tendência linear e repetição do ano anterior (ou do último mês, com menos de 2 anos de histórico) competem num teste com os últimos meses, que o modelo não vê; ganha o de menor erro, e a resposta mostra o erro de cada um, o erro escalado (MASE) e a faixa provável dos próximos 6 meses, medida em previsões feitas a partir do passado (origem móvel), com a % de vezes em que o valor real caiu dentro dela. Com menos de 24 meses ou MASE acima de 1, a resposta avisa que a previsão é só ordem de grandeza.
   - **Lei de Benford:** primeiro e dois primeiros dígitos, com o desvio médio de Nigrini, os prefixos em excesso (como valores logo abaixo de um limite de aprovação) e o valor mais repetido.
   - **Registros atípicos:** cada registro comparado com o próprio grupo pela mediana e pelo desvio absoluto mediano (ou pelo desvio absoluto médio, quando mais da metade dos valores é igual), em escala logarítmica quando os valores são muito assimétricos.
   - **Chance de um evento:** regressão logística com validação cruzada em 5 partes: AUC, calibração (Brier e Hosmer-Lemeshow), quanto dos eventos os 10% de maior chance concentram, e a mudança na chance de cada característica com intervalo de 95% e correção para várias colunas.
   - **Perfis parecidos:** k-means com o número de grupos escolhido pela silhueta, estabilidade conferida em duas metades da base (índice de Rand ajustado), o que mais separa os perfis e a categoria mais comum em cada um.
   - **Comprados juntos:** pares de itens com suporte, confiança e lift, e teste de acaso com correção de Benjamini-Hochberg por todos os pares comparados.
   - **Tempo de permanência:** curva de Kaplan-Meier, que trata quem ainda está ativo, intervalo de Greenwood e teste log-rank para comparar grupos.
   - **Funil de etapas:** de 2 a 8 etapas, cada uma uma condição (como `event_type = cart` ou "data de entrega preenchida"). Cada etapa conta só quem passou por todas as anteriores, por registro ou por quem acompanhar (sessão, cliente, pedido). Mostra a % da etapa anterior, a maior perda, quantos chegaram a uma etapa pulando as anteriores e, ao comparar grupos, a conversão de cada um com teste qui-quadrado, e o intervalo de 95% de cada conversão. O programa sugere as etapas quando a base tem uma coluna de evento ou várias datas de andamento. A ordem no tempo não é conferida.

   Na chance de um evento, a coluna que separa o evento quase sem erro (como a situação "cancelada" para prever cancelamento) sai do modelo, e a resposta avisa.

   **Gráficos:** além de barras, colunas, linha, área, histograma, rosca e tabela, há dispersão com linha de tendência, mapa de calor, caixa (distribuição por grupo), Pareto, cascata, curva em degraus, colunas com o valor esperado, mosaico, funil e **mapa do Brasil** por estado ou município. O mapa aparece quando o resultado traz siglas ou nomes de UF, código numérico de UF (em coluna com nome de UF) ou código IBGE de município de 6 ou 7 dígitos, com ao menos 5 áreas e 90% dos rótulos reconhecidos; o que não é área (como "ZZ", exterior) fica fora e é contado. A malha do IBGE (estados e 5.570 municípios, cerca de 440 KB) vai dentro do pacote: nada é baixado durante o uso, e o painel em HTML leva só a parte da malha que usa. O programa só oferece os que representam corretamente aquele resultado, e o PDF e o Word desenham o mesmo gráfico da tela.
9. **Audita** com um dossiê técnico: conciliação com a fonte, linhagem, integridade, testes estatísticos, robustez, reprodução, amostra para teste, checklist e registro do parecer do revisor. Quando um painel não repete o resultado guardado, o dossiê diz qual painel, a causa provável (resultado guardado desatualizado, consulta instável ou resultado cortado no limite de linhas), quantas linhas mudaram e como corrigir. Para o caso mais comum, o botão **Atualizar a análise e gerar de novo** resolve.

## Para cada nível de experiência

O seletor de nível, no topo da tela, ajusta o que aparece:

- **Guiado**, para quem não é analista: esconde SQL, hashes e auditoria. Mostra um cartão de **Próximo passo** e um **?** que explica termos como mediana, margem de erro e curva ABC.
- **Analista**, o padrão: inclui criar painéis, comparar dois recortes, ver o que mudou entre versões dos dados e usar uma análise como modelo.
- **Avançado**: inclui baixar o SQL de todos os painéis num script DuckDB, com o período em variáveis para repetir em outro intervalo.

A jornada ajuda a evitar os erros mais comuns:

1. **Prévia** das primeiras linhas antes de executar, com dados pessoais mascarados. Avisa sobre linhas repetidas, cabeçalho fora da primeira linha e abas do Excel.
2. **Confirmação LGPD** antes de manter dados pessoais sem máscara.
3. **Pergunta do negócio**, que abre o relatório e destaca os pontos de foco ligados a ela.
4. **Confirmação do significado das colunas** logo depois da execução. Avisa sobre preço unitário com quantidade, colunas candidatas em dobro, data de outra etapa e meses deixados fora. Ali também se escolhe o período à mão.
5. **Conferência antes de entregar**: colunas confirmadas, período, painéis com erro, grupos pequenos, dados pessoais, respostas desatualizadas e painéis alterados à mão.
6. **Justificativas** ao mudar colunas ou período, ao alterar ou excluir painéis e ao retirar conclusões. Elas vão para o relatório, em "Decisões do analista". A trilha de auditoria guarda só o tipo da decisão.

## Idioma da análise

**O que é:** ao criar uma análise, você escolhe o idioma dela. A escolha fica gravada na análise, não
no programa: duas análises no mesmo cofre podem estar em idiomas diferentes, e regerar uma não muda a
outra. Hoje há **português (Brasil)** e **inglês (Estados Unidos)**.

<!-- inicio da secao derivada de idiomas: gerada por scripts/secao_de_idiomas.py -->

**O que sai em inglês hoje:** o **resumo executivo** — o documento de uma página para o gestor —, em PDF e em Word.

**O que ainda não sai em inglês:**

- O relatório completo.
- O dossiê de auditoria.
- A interface do programa.
- O painel exportado e o pacote para Power BI.
- O texto dentro dos gráficos.
- Os nomes de coluna que o programa não reconhece.

<!-- fim da secao derivada de idiomas -->

<!-- As duas listas acima são DERIVADAS do catálogo e do inventário de texto do repositório, e comparadas por igualdade na suíte de testes: elas não são escritas à mão e não envelhecem sozinhas. Para regerá-las: python scripts/secao_de_idiomas.py --escrever -->

O resumo executivo em inglês inclui as conclusões de negócio, a análise por campo comum, a tabela de
indicadores, os limites da leitura, a capa, o rodapé e os nomes de coluna que o programa reconhece. Os
números e as datas seguem a convenção do idioma: `1,234.5` e `12/31/2026` em inglês, `1.234,5` e
`31/12/2026` em português. O ano nunca leva separador de milhar, em idioma nenhum.

**O que não muda de idioma nunca**, porque não é texto do programa:

- **O nome que você deu à análise** sai exatamente como você escreveu — e isso é de propósito. O nome
  é seu, não é texto do programa: se você chamar a análise de "Vendas Q4 Nordeste", é assim que ela
  aparece no relatório em inglês. Vale o mesmo para o nome da sua empresa, o seu nome como analista e
  o texto que você edita num título de painel ou no tema do documento.
- **Nomes de coluna que o programa não conhece.** Ele traduz os que reconhece (`price` → `Price`,
  `municipio` → `municipality`) e deixa como está o que você nomeou à sua maneira — pela mesma razão
  acima. Um nome como `valor_venda_media` pode sair meio em cada idioma ("Average of Valor venda"):
  a moldura é do programa, o nome da coluna é seu.

**Como a tradução foi conferida:** frase por frase, pelo dono do projeto, numa página que mostra cada
uma das 397 frases nos dois idiomas lado a lado com exemplos interpolados, mais os seis resumos
inteiros em imagem. O catálogo guarda a data da aprovação e o `sha256` do texto aprovado: **editar
qualquer frase depois disso reabre a revisão sozinha** e deixa a suíte vermelha até a nova forma ser
aprovada.

## Nomes e sigilo nas entregas

- **Dicionário de dados:** em Qualidade dos dados, **Carregar dicionário de dados** lê o dicionário oficial que acompanha a base (Excel ou CSV, sem layout fixo, como o do ENEM) e usa as descrições como nomes das colunas. Muda só o que é exibido.
- **Proteção de grupos pequenos:** grupos com poucos registros podem identificar pessoas. Com a proteção ligada (3, 5, 10 ou 20 registros), PDF, Word, resumo e painel exportado ocultam os números desses grupos e dizem quantas linhas foram ocultadas. A tela do analista continua completa.
- **Aviso antes de exportar:** colunas pessoais sem máscara (pelo nome ou mantidas pelo analista) e grupos com menos de 3 registros são apontados antes de gravar o arquivo.

## Para o uso real em equipe

- **Ficha técnica de cada resposta:** método, nível de significância, registros da base, do recorte e fora dele, n usado no cálculo, menor grupo, filtro em SQL, premissas, limites, peso amostral, número da pergunta, versão dos dados e hash da fonte. Vai também para o PDF e o Word.
- **Scripts reproduzíveis:** cada resposta baixa dois arquivos, para outra pessoa conferir fora do programa sobre a base exportada em Parquet. O **Python** (DuckDB e SciPy) refaz a contagem e o teste estatístico. O **SQL** (DuckDB) refaz a contagem do recorte, o gráfico e os números por grupo (n, média, mediana, desvio, intervalo e % do total), e roda em qualquer cliente DuckDB. Os dois mostram o número do programa ao lado. Não aparecem no nível Guiado.
- **Muitas perguntas na mesma base:** cada resposta é numerada. A partir da 10ª, a resposta lembra que, entre N testes a 5%, cerca de N × 0,05 dão "significativo" por acaso, e sugere confirmar o achado em outro período.
- **O hash do dossiê reproduz, e mudou de regra.** O dossiê de auditoria imprime o próprio `sha256` ("Hash deste dossiê") e a revisão do auditor fica presa a esse valor exato. Antes desta mudança o hash era calculado sobre o dossiê em precisão total, e um dos números que ele cobria — o qui-quadrado dos campos vazios — vem de soma em paralelo: os últimos dígitos mudam conforme a ordem em que as parcelas se somam, e o mesmo dossiê, calculado de novo, dava hash diferente. Medido em 40 gerações idênticas da mesma base: 3 divergências em 39 comparações, com dois valores distintos de hash. Agora o hash sai da forma canônica do dossiê (cada número arredondado para nove dígitos significativos **só para efeito do hash**; o dossiê guardado continua com o valor cheio, e quem recalcula fora do programa confere o número inteiro), e o mesmo dossiê dá sempre o mesmo hash.
  **O que muda para dossiê já emitido: nada.** O programa nunca recalcula o hash de um dossiê guardado — a revisão do auditor compara o que ela gravou com o campo gravado no dossiê —, então nenhum dossiê antigo passa a acusar divergência e o documento já entregue continua batendo com o cofre. Só quem **recalcular à mão** o hash de um dossiê gerado antes desta mudança vai obter outro valor, e isso é esperado. Para não ter de adivinhar qual regra usar, o dossiê passa a registrar a própria regra no campo `regra_do_hash`; dossiê **sem** esse campo é da regra antiga, a de precisão total. O campo fica fora do conteúdo que o hash cobre, porque um selo não pode cobrir a declaração sobre como ele mesmo é calculado, e não aparece em nenhum documento entregue.
- **Cópia de segurança do cofre:** um arquivo `.sabk` cifrado (o mesmo cofre, sem abrir nada), com o hash de cada parte conferido antes de gravar. A tela inicial lembra de fazer a cópia a cada 30 dias. A restauração só ocorre num programa sem cofre, confere os hashes e a senha antes de copiar, e recusa cópias alteradas.
- **Teste A/B e tamanho de amostra:** conversão (z de duas proporções, intervalo de Newcombe) ou média (Welch), com correção de Holm para várias variantes, aviso de divisão errada entre os grupos (qui-quadrado, p < 0,001) e o menor efeito que o teste conseguia ver. A calculadora diz quantos registros cada grupo precisa antes de começar (Fleiss, para conversão; t, para médias).
- **Pesos amostrais (pesquisas como PNAD e POF):** uma coluna com nome de peso (como `peso_amostral`, `fator_expansao`, `peso_final` ou `wgtp`, ou escolhida à mão) é usada nas médias, taxas, totais e contagens, que passam a estimar a população. Comparar, A/B, onde está o problema e peso de cada fator usam a variância linearizada (Taylor), o n efetivo de Kish e a regressão ponderada com HC3. A resposta avisa que estratos e conglomerados do plano amostral não entram, e que o erro real pode ser maior.
- **Preparar dados:** correção manual do tipo de uma coluna (número, inclusive no formato 1.234,56; data em vários formatos; texto; sim/não), retirada de duplicatas por uma regra (quais colunas formam a chave e se fica o primeiro ou o último por uma coluna de ordem) e colunas calculadas por fórmula (como `receita - custo` ou `dias_entre(pedido, entrega)`), com uma lista fechada de funções: nada além de contas e funções da lista é aceito. Cada mudança pede justificativa, vai para "Decisões do analista" e mostra só contagens (convertidos, falhas, duplicatas retiradas).
- **Corrigir dados:** para problemas que só quem conhece o negócio enxerga. A aba *Navegar* mostra os registros da base já tratada, 100 por página, com filtros e ordenação; ao clicar numa célula, a correção vira uma regra (só neste registro, achado pela chave do negócio, ou em todos os registros com o mesmo valor). A aba *Regras* tem quatro tipos: trocar valores de uma coluna (com a lista de valores e contagens, ou pares colados do Excel), definir um valor quando uma condição vale, corrigir um registro pela chave e excluir registros. As regras ficam no cofre e são refeitas a cada atualização, depois da proteção, da limpeza e da preparação; a base nunca sai do programa. Colunas com dados pessoais protegidos não podem ser corrigidas. Uma regra que deixa de achar registros nos dados novos é avisada na atualização guiada, e uma que não pode ser aplicada (coluna que sumiu, chave que passou a achar dois registros) é marcada sem parar a atualização. O dossiê traz a seção "Correções do analista" com o que cada regra faz e quantos registros alcançou, sem os valores, e a conciliação mostra as colunas corrigidas como "Explicado por correção".
- **Cruzamento com chave composta:** até 4 colunas por ligação (como loja e data), na prévia, no modelo e no cruzamento.
- **Atualização mensal guiada:** escolha o arquivo do mês novo. O programa confere se as colunas são as mesmas antes de trocar, refaz a análise e as até 40 perguntas guardadas, e mostra o que virou (deixou de ou passou a ser significativo), o que mudou de valor e o que falhou.
- **Aviso de tamanho:** na prévia, bases grandes mostram o tempo e a memória esperados neste computador e se o programa vai usar o disco, com sugestões para reduzir.

## Validação

O programa reproduziu 33 de 33 indicadores publicados em dois estudos com bases públicas, em tabelas de até 73,8 milhões de linhas. Na versão 0.12, foi testado também em 10 bases públicas de setores diferentes (trabalho, eleições, educação, saúde, energia, varejo, hotelaria, gasto público, mobilidade e avaliações), com os números conferidos contra os valores oficiais. Veja [VALIDACAO.md](VALIDACAO.md).

## Desempenho

A base é lida, protegida e higienizada uma vez. Montar painel, escolher o foco, filtrar, cruzar, perguntar e exportar reaproveitam essa base em memória. Só **Atualizar agora** e a verificação a cada 15 minutos leem a fonte de novo, e o perfil das colunas é reaproveitado quando os dados não mudaram. A base sai da memória depois de 10 minutos sem uso.

Teste de carga (`scripts/teste_desempenho.py --carga 5,20,50`), num notebook de 4 núcleos e 8 GB de RAM com menos de 1 GB livre, base de vendas com 8 colunas:

| Linhas | Primeira análise | Cada pergunta | Atualizar | Pico de memória |
|---|---|---|---|---|
| 5 milhões | 2,3 min | 8 s | 80 s | 1,1 GB |
| 20 milhões | 12,3 min (usando o disco) | 86 s | 5,4 min | 2,0 GB |
| 50 milhões | não terminou em 3,5 horas | – | – | – |

Com 50 milhões, a base precisa de cerca de 7 vezes a memória que o motor tem neste computador, e o Windows passa a trocar memória com o disco o tempo todo. Por isso a prévia mostra o aviso de tamanho: o tempo esperado, se o programa vai usar o disco e, em CSV ou Excel acima de 6 vezes a memória disponível, que a análise pode não terminar e que é melhor filtrar o período ou as colunas antes. Parquet e bancos de dados não passam pela leitura de texto e vão mais longe: a base de 42 milhões de linhas do funil, em Parquet, abriu em cerca de 15 minutos no mesmo computador. Com mais memória livre, o limite sobe na mesma proporção.

## Bancos de dados

| Banco | Situação do teste |
|---|---|
| PostgreSQL, MySQL, MariaDB, Firebird, SQL Server, Oracle | Testados em servidores reais descartáveis |
| SQLite | Testado |
| DuckDB | Implementado, com leitura de arquivo |
| ODBC | Implementado, depende de um driver já existente na máquina |

### A conexão com o servidor: o programa escolhe a postura, não o driver

Cada driver de banco tem um padrão diferente para criptografia, e nenhum deles é "criptografar ou
não": o padrão do driver de PostgreSQL é tentar criptografar **sem conferir o certificado**, e o de
MySQL é o mesmo. Por isso a escolha é do programa, e aparece na tela como três opções:

- **Exigir conexão criptografada e conferir o certificado do servidor** — o padrão. Confere a cadeia
  **e** o nome do servidor, e **levanta erro** se a conferência falhar: o programa nunca rebaixa a
  conexão sozinho. A âncora é a lista de certificados do Windows; quando o serviço usa uma
  autoridade própria (Amazon RDS, Cloud SQL e Redshift, por exemplo), informe o arquivo `.pem` dela
  no campo de certificado.
- **Exigir conexão criptografada sem conferir o certificado do servidor** — os dados vão
  embaralhados, mas não há como saber se o servidor que respondeu é mesmo o seu, e quem estiver no
  meio do caminho consegue ler o que passa.
- **Conexão sem criptografia** — sem proteção nenhuma no caminho.

A postura usada fica registrada no dossiê de auditoria, em toda conexão. **SQL Server não confere o
certificado**, porque o driver não tem parâmetro para isso; SQLite e DuckDB leem arquivo local, sem
canal de rede; em ODBC e Firebird o canal vem de fora do programa. O motivo de cada um está em
[SECURITY.md](SECURITY.md).

### Consulta própria num banco gerenciado: a proteção é por lista, e a lista é finita

Quando você escreve a própria consulta em vez de escolher uma tabela, ela passa por um validador que
só aceita uma leitura. Em **banco gerenciado** (Amazon RDS e Aurora, Azure Database, Cloud SQL e
AlloyDB, Oracle Autonomous Database) o serviço instala extensões cujas funções mandam o conteúdo da
consulta **para fora do banco** — para uma função de nuvem, para um bucket, para um contêiner de
blobs ou para um serviço de IA. O validador recusa essas funções pelo **nome qualificado**
(`esquema.função`, como `azure_openai.create_embeddings`), recusa as funções que controlam o próprio
servidor (como `pg_terminate_backend` e `set_config`) e recusa nome de tabela de **quatro partes**,
que no SQL Server lê de outro servidor por servidor vinculado. Nome de três partes
(`banco.esquema.tabela`) continua valendo.

**A lista mora em `src/safe_analytics/sqlguard.py`**, em `FUNCOES_GERENCIADAS`, com a fonte na
documentação do serviço ao lado de cada entrada e a condição de entrada escrita acima dela.

**O limite, dito antes que você descubra sozinho:** proteção por lista é **finita**. O serviço pode
publicar uma extensão nova amanhã, e ela passa até que a entrada seja acrescentada. Pior: uma função
definida pelo cliente pode ter **qualquer nome** — no Redshift, `CREATE EXTERNAL FUNCTION` liga um
nome escolhido por quem a cria a uma função Lambda —, e nenhuma lista de nomes prevê um nome
arbitrário. Por isso **a testemunha que não depende da lista é o dossiê**, que continua trazendo o
**SQL executado** de cada painel e de cada resposta: quem revisa lê a consulta que rodou, mesmo que
a lista não a tenha reconhecido. Na dúvida entre barrar e deixar passar, o validador **barra** — uma
consulta legítima recusada é um aviso que você contorna reescrevendo a consulta; uma fuga que passa
não aparece em lugar nenhum.

**A exceção dessa testemunha, e ela tem nome: SQL agendado.** O dossiê registra o SQL que *aquela*
consulta executou. Uma função de agendamento — `cron.schedule`, do `pg_cron`, que a Aurora e a Azure
oferecem — recebe outro comando SQL como texto e o executa **depois**, fora da consulta, fora da
sessão e fora do dossiê. Ela é a única classe que derruba não só a lista, mas também a testemunha de
última instância, e por isso está barrada por nome. O limite que fica: se um serviço publicar **outra**
extensão de agendamento, ela passa até que a entrada seja acrescentada, e dessa vez o dossiê não
cobre a falha. Se o seu banco tem agendador no próprio servidor, trate o dossiê como prova do que a
análise leu, e não como prova de tudo o que o servidor executou.

**Os namespaces de fornecedor não são barrados por família**, e isso é decisão medida, não descuido.
`aws_`, `azure_` e `google_` não são nomes reservados em banco nenhum — o PostgreSQL só reserva
`pg_` —, então um esquema `aws_billing` ou uma função `aws_custo_mensal` seus são legítimos e
continuam passando. A lista nomeia os esquemas de cada extensão um a um, com a fonte ao lado.

## Usar a versão portátil

1. Copie a pasta `SafeAnalytics-0.22.0` inteira para um drive em NTFS ou exFAT.
2. Abra `SafeAnalytics.exe`.
3. Crie ou digite a senha do cofre. Ela não pode ser recuperada.
4. Para sair, clique em **Encerrar** e aguarde a janela fechar antes de remover o drive.

### Atualizar para uma versão nova

1. No programa antigo, faça uma **cópia de segurança do cofre** (tela inicial).
2. Copie a pasta da versão nova ao lado da antiga e abra o `SafeAnalytics.exe` novo.
3. Na tela da senha, escolha **Trazer da versão anterior** e indique a pasta do programa antigo. O cofre é copiado e conferido; o original não é alterado.
4. Depois de conferir as análises, a pasta antiga pode ser apagada. Para outro computador, use **Restaurar um backup** com o arquivo `.sabk`.

O pacote traz `Tutorial - Cruzar arquivos.html` e a pasta `Exemplo`, com dados fictícios para praticar. Se a política da empresa bloquear o `.exe`, use `Iniciar pelo prompt (alternativo).bat`.

## Desenvolvimento

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
git config core.hooksPath .githooks
cd frontend; npm ci; npm run build; cd ..
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\build_portable.py
```

A interface compilada em `src/safe_analytics/web` entra no pacote pela opção `artifacts` do hatchling; sem o build o programa instala e responde 'Interface não compilada'.

`scripts\test_bancos.py` testa os conectores em contêineres Docker descartáveis com dados sintéticos.

Testes além da suíte, todos com dados sintéticos:

- `scripts\e2e.py`: jornada na tela, no Edge sem janela (cofre, cruzamento com sugestão, grafias, modelo, dicionário, painel, proteção de grupos e perguntas com os gráficos avançados). Reprova se a página pedir qualquer coisa fora do computador.
- `scripts\teste_pacote_limpo.py <pacote>`: copia o pacote para uma pasta com acentos, roda com o ambiente zerado e a rede bloqueada, faz a jornada inteira e sobe o servidor.
- `scripts\teste_sandbox.ps1 -Pacote <pacote>`: o mesmo dentro do Windows Sandbox sem rede, mais o duplo clique no `.exe` (exige o recurso do Windows ativado).
- `scripts\teste_desempenho.py`: bases de milhões de linhas com limite de tempo por etapa.
- `tests\test_sigilo.py` (na suíte): a jornada inteira com a rede bloqueada; qualquer tentativa de conexão externa reprova.

## Arquitetura

```text
Fonte → Motor DuckDB isolado → Proteção → Higienização → Painéis SQL → API local → Dashboard
                                                ↓              ↓
                                       Base + dicionário   Relatórios e auditoria
```

Veja também [SECURITY.md](SECURITY.md).
