# Validação contra estudos publicados

O Safe Analytics foi executado sobre as bases públicas de dois estudos anteriores. Os resultados foram comparados com os números já publicados nesses estudos.

**Resultado: 33 de 33 indicadores conferem.**

| Base | Linhas | Indicadores | Conferem | Tempo |
|---|---:|---:|---:|---:|
| ANAC, voos (VRA) | 2.016.781 | 16 | 16 | 81 s |
| ANAC, reclamações | 193.935 | 6 | 6 | 164 s |
| CNPJ, base consolidada | 70.517.438 | 6 | 6 | 192 s |
| CNPJ, estabelecimentos | 73.809.379 | 1 | 1 | 120 s |
| CNPJ, empresas | 70.517.438 | 1 | 1 | 43 s |
| CNPJ, Simples e MEI | 50.806.102 | 1 | 1 | 49 s |
| CNPJ, dívida ativa | 32.339.322 | 1 | 1 | 38 s |
| CNPJ, sócios | 28.495.961 | 1 | 1 | 33 s |

Os tempos foram medidos em um computador com 4 núcleos e 7,8 GB de RAM, com outros programas abertos. Eles variam com a memória livre e são maiores em um pen drive.

## Leitura de negócio com a base Olist (versão 0.5)

Os 9 arquivos públicos foram selecionados juntos. O programa detectou as relações, ligou 7 arquivos, deixou fora a geolocalização e a tradução de categorias, que não têm coluna-chave em comum, e manteve 99.441 pedidos, sem multiplicar linhas. O período completo identificado foi de janeiro de 2017 a agosto de 2018, o mesmo do estudo.

| Indicador | Estudo | Safe Analytics |
|---|---:|---:|
| Pedidos efetivos | 97.905 | 97.905 |
| Vendas sem frete | 13.449.530 | 13.449.529,68 |
| Frete sobre vendas | 16,6% | 16,6% |
| Prazo mediano de entrega | 10 dias | 10 dias |
| Entregas com atraso | 6,8% | 6,8% |
| Nota média | 4,12 | 4,12 |
| Nota no prazo | 4,29 | 4,29 |
| Nota com atraso | 2,27 | 2,27 |
| Participação dos 10% maiores vendedores | 67% | 67,3% |

As conclusões automáticas coincidem com os achados centrais do estudo sobre atraso e nota, estagnação em 2018, baixa recompra e concentração em vendedores. Análises específicas do estudo, como classificação de comentários, retenção de lojistas e calibração de prazo, não são reproduzidas pelas regras automáticas.

## Perguntar aos dados em temas diferentes (versão 0.6)

O módulo de perguntas foi executado em bases públicas de quatro temas, sem regras específicas para nenhum deles.

| Tema | Base | Pergunta | Estudo | Safe Analytics |
|---|---|---|---:|---:|
| E-commerce | Olist | Lojistas sem venda nos 3 últimos meses | 55% | 54,4% |
| Imóveis | Anúncios da Serra Gaúcha | Mediana do m² de apartamento em Gramado | 16.134 | 16.134,50 |
| Imóveis | Anúncios da Serra Gaúcha | Mediana do m² de apartamento em Caxias do Sul | 6.127 | 6.127 |
| Combustíveis | Coletas de GLP da ANP no RS | Evolução do preço, sem somar preços | Sem gabarito numérico | Alta de 0,5% ao mês |
| Mercado municipal | 497 municípios do RS | Fatores e relações entre medidas | Sem gabarito numérico | Respondido |

Na versão 0.7, o modelo multivariado da nota da Olist explicou 22,3% da variação em dados separados para validação. O atraso na entrega foi o fator de maior peso: de 8 a 14 dias de atraso, a nota cai 2,14 pontos em relação às entregas no prazo, mantidos os demais fatores. Isso é coerente com a diferença simples do estudo, de 4,29 para 2,27.

Na versão 0.8, a correlação de Spearman entre a nota e o atraso foi medida de três formas na Olist:

| Medida de atraso | Spearman |
|---|---:|
| Dias de atraso, com entrega antecipada negativa | -0,18 |
| Dias além do prazo, com entrega antecipada igual a zero | -0,30 |
| Entrega atrasada, sim ou não | -0,31 |

O programa usa as duas últimas. Contar a antecipação como atraso negativo dilui a relação, pois antecipar 10 ou 20 dias não muda a nota. A correlação é moderada porque só 6,8% das entregas atrasam: a diferença entre os grupos é grande (4,29 contra 2,27), mas atinge poucos pedidos. Agrupado por faixa de atraso, o atraso explica 17% da variação da nota.

## Aprofundamentos da versão 0.9 na base Olist

Cada número abaixo foi conferido por uma consulta independente, escrita fora das regras do programa.

| Recurso | Resultado do programa | Conferência |
|---|---|---|
| Faturamento de jun a ago/2018 | R$ 2.590.169,90 | R$ 2.590.169,90 |
| Comparação dos 3 meses recentes | Pedidos +64,6% e faturamento +73,8% contra jun a ago/2017 | Mesmas janelas |
| Margem de erro (95%) | Nota 4,12 ± 0,01, atraso 6,8% ± 0,16 p.p., ticket R$ 137,37 ± 1,31 | Fórmulas usuais de média e proporção |
| Curva ABC de produtos | Classe A: 8.275 de 31.499 produtos (26,3%) fazem 80% do faturamento | 8.275 em Python |
| Segmentos RFM | 20,8% dos clientes compraram uma vez, gastaram muito e somem há cerca de 288 dias. Eles somam 43,5% do faturamento | Coerente com a recompra de 3,0% |
| Projeção de set a nov/2018 | Perto de R$ 996 mil por mês, entre R$ 662 mil e R$ 1,35 milhão | A faixa larga reflete a oscilação de 2017 |

Os temas dos comentários foram testados com palavras escolhidas pelo analista:

| Tema | Comentários | Nota média |
|---|---:|---:|
| Elogio (otimo, excelente, recomendo, perfeito) | 25,1% | 4,66 |
| Não recebeu (nao recebi, nao chegou, nao entregue) | 6,8% | 1,47 |
| Atraso (atras\*, demor\*) | 3,8% | 2,58 |
| Produto errado (errado, diferente) | 2,5% | 2,04 |
| Defeito ou avaria | 2,3% | 2,36 |

A nota média de todos os comentários é 3,72. O primeiro teste mostrou três ajustes necessários, já corrigidos:

- **Primeira letra.** "Perfeito" encontrava "defeito" (2 letras de diferença). Agora a primeira letra precisa ser igual.
- **Expressões.** "Nao entregue" aceitava as duas palavras em qualquer lugar do comentário. Agora elas precisam estar juntas e em ordem. Com isso, "Não recebeu" caiu de 13,4% para 6,8% dos comentários, e a nota média do tema caiu de 1,90 para 1,47.
- **Palavras ambíguas.** "Prazo" apareceu em 8.132 comentários, a maioria elogios como "chegou antes do prazo". O painel de palavras encontradas mostra esse tipo de engano para o analista corrigir os temas.

## Exportação do painel (versão 0.11)

- **Painel em HTML:** o arquivo exportado da Olist tem 742 KB. Aberto direto do disco, sem servidor e com a rede desligada, mostrou indicadores, gráficos e conclusões, com 0 erros e 0 requisições externas.
- **Pacote para Power BI:** cada medida DAX foi reproduzida em SQL sobre o `base.parquet` do pacote. Pedidos (97.905), faturamento (13.449.529,68), clientes (94.703), nota (4,12), atraso (6,8%), prazo mediano (10 dias) e recompra (3,0%) coincidem com os indicadores do programa.
- **O que falta:** as medidas não foram executadas dentro do Power BI Desktop, que não está disponível neste ambiente. A sintaxe DAX ainda precisa dessa conferência.

## Dez bases públicas de setores diferentes (versão 0.12)

As bases ficam na pasta apontada por `SAFE_ANALYTICS_DADOS` (ver `scripts/pastas_locais.py`), uma pasta por base, com `ORIGEM.txt` (fonte, link e licença) e `COMO_TESTAR.txt` (passo a passo e números esperados). Cada número do programa foi comparado com o valor publicado ou com uma consulta direta ao arquivo bruto, escrita fora das regras do programa.

| Setor | Base | Programa | Referência |
|---|---|---|---|
| Trabalho | Novo CAGED, jan/2024 | Saldo de 180.395 empregos; SP com 38.499 | 180.395, divulgado pelo MTE |
| Eleições | TSE, Presidente 2022 por seção | Lula 117.605.503 e Bolsonaro 109.278.699 nos dois turnos somados | 57.259.504 + 60.345.999 e 51.072.345 + 58.206.354, oficiais |
| Educação | ENEM 2023, INEP | 3.933.955 inscritos; matemática 630,8 na escola privada e 504,0 na pública | 3.933.955 inscritos, divulgado pelo INEP |
| Hotelaria | Hotel Booking Demand | Cancelamento de 41,7% no hotel urbano e 27,9% no resort | 41,73% e 27,76% no artigo (base inteira) |
| Varejo | Online Retail II, UCI | Faturamento de £ 9.314.079,92, 24.885 pedidos e 4.331 clientes (dez/2010 a nov/2011) | Iguais, calculados direto no Excel |
| Gasto público | Cartão de Pagamento do Governo Federal, 2024 | 143.849 transações, R$ 111.802.599,28 | Iguais, em consulta direta aos 12 arquivos |
| Mobilidade | Táxi amarelo de Nova York, jan/2024 | 2.964.624 viagens, período jan/2024 | 95.632 viagens por dia, contra 94.742 no relatório da TLC (0,9%) |
| Avaliações | B2W-Reviews01 | "Não recebeu" em 4,8% dos comentários, nota 1,36 | 4,5% e nota 1,33 em busca exata, sem tolerância a erros de digitação |
| Saúde | SRAG 2024, OpenDataSUS | 267.986 notificações, data do evento na notificação, SP com 68.946 | 267.986 notificações e 20.730 óbitos, em consulta direta |
| Energia | Geração distribuída, ANEEL | 4.745.211 linhas lidas, 4 malformadas fora, 55.096.967,78 kW | 4.745.211 linhas válidas, 4 malformadas e 55.097,0 MW |

### O que os testes encontraram e corrigiram

- **Preço unitário somado como faturamento.** No varejo, o programa somava só o preço e mostrava £ 2,36 milhões. Agora a higienização cria `valor_total_calculado` (preço × quantidade) e usa essa coluna como valor de venda. O analista pode desligar o cálculo.
- **Pergunta sobre cancelamento sem os cancelados.** A média de `is_canceled` por hotel dava 2%, porque as reservas canceladas ficavam fora. Quando a pergunta trata de cancelamento, devolução ou situação, os registros perdidos agora são mantidos, com um aviso.
- **Códigos somados como medidas.** UF, município, subclasse (CAGED), semana do ano e dia do mês (hotel) e prefixos como `TP_`, `CS_`, `CO_` e `NU_` (SRAG e ENEM) agora são categorias ou identificadores.
- **"Total de pedidos especiais" tomado como valor de venda.** "Total" sozinho, seguido de uma contagem, não é mais valor.
- **Valor com estornos descartado.** Com até 5% de negativos, a coluna de valor continua valendo, como no táxi, que tem 1,2%.
- **Datas erradas soltas esticando o período.** Um registro de 2009 numa base de 2024 fazia o período ir de jan/2009 a jan/2024, e o dossiê apontava 250 meses ausentes. Agora o período é jan/2024, e o dossiê conta as datas isoladas à parte.
- **Data ISO com "Z" lida como texto.** O formato `2024-01-03T00:00:00.000Z` agora vira data.
- **Linha malformada travando o arquivo.** Na ANEEL, 4 linhas com aspas sem fechar impediam a leitura de 4,7 milhões. Agora elas ficam fora e são contadas na tela e na conciliação da auditoria. A leitura tolerante é sequencial: em paralelo, o motor perdia 51.766 linhas boas sem avisar.
- **Consultas grandes falhando.** Qualquer consulta que passasse da memória falhava, porque a cifra dos temporários só funcionava para leitura. Veja SECURITY.md.
- **Lentidão.** A sugestão de proteção relia o arquivo por coluna, e levava 860 s no CAGED; agora leva 7 s. A higienização relia o CSV a cada consulta, e a hotelaria caiu de 234 s para 17 s. A conciliação do dossiê lê a fonte uma vez.
- **Falta de memória.** A higienização copiava a base inteira, e a SRAG, com 194 colunas, estourava com 1 GB livre. Agora ela altera a tabela coluna por coluna.
- **Temas fora do painel.** Em bases sem valor de venda, como avaliações, os temas pedidos pelo analista não apareciam no painel. Agora aparecem.
- **Data de geração do arquivo tomada como data do evento.** Na ANEEL e no TSE, a primeira coluna de data é igual em todas as linhas. Datas constantes não definem mais o período nem a série mensal.
- **Número com vírgula sem parte inteira.** A ANEEL grava ",50" para meio kW. A potência ficava como texto e agora vira número.
- **Dado pessoal em nome camelCase.** `NumCPFCNPJ` e `NomTitularEmpreendimento` (ANEEL) passavam sem proteção. Agora são sugeridos para pseudonimizar e mascarar.
- **Estado civil tomado como região.** No ENEM, `TP_ESTADO_CIVIL` virava "Estado ou região"; agora a UF da prova é usada.
- **Nomes de órgãos públicos mascarados como pessoas.** Órgão, unidade gestora, município, distribuidora e candidato deixaram de ser tratados como nome de pessoa.

As linhas sem gabarito confirmam que a pergunta funciona naquele tipo de base, mas não confirmam o valor. O texto livre é interpretado por regras e nem toda frase será entendida, por isso o analista confere os campos antes de executar.

## O que esta validação cobre

- Leitura de várias partes, contagens, filtros, cálculos de atraso e proporções.
- Para a ANAC, a reprodução completa do escopo do estudo a partir dos arquivos brutos.
- Para o CNPJ, totais de linhas e indicadores agregados sobre as tabelas já processadas pelo estudo.

## O que ela não cobre

- Os modelos e as análises avançadas dos estudos, como a nota de dívida do CNPJ.
- A tabela SCR do estudo CNPJ.
- Execução em um computador limpo e em um pen drive físico.

## Divergência encontrada no estudo da ANAC

A carga do estudo lia horários em formato estrito. Os 124.613 registros com horário terminado em `.100000000` ficaram vazios e foram contados como "sem horário previsto". Desses, 9.392 são voos domésticos regulares dentro do período.

| Indicador | Estudo | Com os horários recuperados |
|---|---:|---:|
| Voos no escopo | 1.570.951 | 1.580.343 |
| Realizados | 1.540.099 | 1.548.607 |
| Cancelados | 30.852 | 31.736 |
| Atraso na partida | 7,87% | 7,88% |
| Atraso na chegada | 7,84% | 7,86% |
| Partida antecipada | 56,13% | 56,11% |
| Cancelamento | 1,96% | 2,01% |

As taxas gerais quase não mudam. O efeito por companhia ainda não foi avaliado e pode ser maior nas empresas regionais, que concentram boa parte desses voos. A coluna "Com os horários recuperados" foi conferida por consulta direta aos arquivos brutos, sem referência externa.

## Como repetir

```powershell
.\.venv\Scripts\python.exe scripts\validar_estudos.py <pasta_de_trabalho> anac reclamacoes cnpj_base cnpj_estab cnpj_empresas cnpj_simples cnpj_socios cnpj_pgfn
```
