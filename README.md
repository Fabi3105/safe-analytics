# Safe Analytics

Software portátil para analisar dados sigilosos de empresas. Roda a partir de um drive externo, sem instalar nada no computador, sem IA e sem enviar dados para fora da máquina.

## O que faz

1. **Conecta** a arquivos (CSV, TSV, TXT, Excel, Parquet, JSON) ou bancos de dados, inclusive todas as abas de um Excel empilhadas, quando cada aba é um período, sempre em leitura, e **cruza várias fontes** por colunas-chave, medindo cobertura e multiplicação de linhas antes de executar.
   - **Por chave:** uma fonte principal e as que a completam, como pedidos, itens e clientes do mesmo sistema.
   - **Por um campo comum:** fontes de órgãos ou sistemas diferentes, como emprego (MTE), energia (ANEEL), saúde, educação (INEP) e eleição (TSE), ligadas por município, CNPJ ou mês. Cada fonte é levada a esse nível antes de juntar (soma e média das medidas, percentual dos indicadores 0/1, contagem de registros), então nenhuma linha é multiplicada mesmo quando nenhuma fonte tem uma linha por município. As chaves podem ter formatos diferentes: código IBGE de 6 ou 7 dígitos, só números, ou nome sem acento com a UF. Uma fonte sem o mesmo código é ligada pela tradução de outra (o TSE pelo nome e UF, usando a ANEEL, que traz código e nome). Também filtra linhas (só o 2º turno), abre uma medida em % por categoria (votos por candidato) e divide os totais por um denominador (por mil eleitores). A verificação mostra a cobertura de cada fonte antes de executar. A análise compara as fontes entre si: correlação só entre medidas de fontes diferentes, ranking, mediana por UF, e o aviso de que correlação entre lugares não descreve pessoas. **Sugerir automaticamente** reconhece o campo comum pelo formato dos valores (código IBGE, nome do município com UF, CNPJ) e já monta a tradução. Nomes que não acharam o cadastro aparecem com a grafia mais parecida na mesma UF, e só as equivalências aceitas pelo analista entram. Cada relação é comparada também **dentro da mesma UF**, para separar o que é diferença entre estados do que acontece em cada lugar. A configuração pode ser salva como **modelo de cruzamento** e reaproveitada no mês seguinte com **Trocar arquivo**, e a base resumida fica guardada cifrada no cofre: reabrir a análise e gerar o dossiê não refazem o cruzamento.
2. **Protege** dados pessoais, com uma pergunta antes de cada análise: manter, mascarar, pseudonimizar ou remover.
3. **Higieniza** a base com regras escolhidas pelo usuário e registra cada ajuste. Quando a base tem preço unitário e quantidade, cria `valor_total_calculado` (preço × quantidade) para o faturamento não ficar subestimado. Linhas malformadas do CSV, como aspas sem fechar, ficam fora da leitura e são contadas na tela e na auditoria.
4. **Apresenta** a base higienizada, com colunas, preenchimento, resumo e possibilidades, e **ressalta** os pontos mais relevantes por regras estatísticas. O analista escolhe o foco e pode montar cruzamentos próprios.
5. **Analisa** com painéis em SQL visível, editável e com hash de cada resultado. Cada indicador mostra a grandeza (R$, pedidos, dias, %) e o que mede, e um painel de correlação de Spearman mostra quais medidas andam juntas. Também mostra:
   - **comparação** dos 3 meses mais recentes com os mesmos meses do ano anterior, ou com os 3 meses anteriores quando a base tem menos de 15 meses;
   - **margem de erro** de 95% em médias e taxas, e aviso nos grupos com menos de 30 registros;
   - **curva ABC** de produtos ou categorias e **segmentos de clientes** por recência, frequência e valor (RFM);
   - **projeção de 3 meses** por tendência linear, com faixa de previsão de 95%;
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
8. **Responde perguntas** sobre o peso de cada fator descontando os demais (regressão múltipla validada), comparação, causas prováveis, evolução, mudança entre períodos, combinações, relação, concentração, retorno e meses atípicos, com evidência, SQL visível e próximas perguntas, sem IA. Também tem modelos clássicos de ciência de dados, todos determinísticos (a mesma base dá a mesma resposta) e explicados em português:
   - **Previsão com sazonalidade:** Holt-Winters, Holt, tendência linear e repetição do ano anterior competem num teste com os últimos meses, que o modelo não vê; ganha o de menor erro, e a resposta mostra o erro de cada um e a faixa provável dos próximos 6 meses.
   - **Lei de Benford:** primeiro e dois primeiros dígitos, com o desvio médio de Nigrini, os prefixos em excesso (como valores logo abaixo de um limite de aprovação) e o valor mais repetido.
   - **Registros atípicos:** cada registro comparado com o próprio grupo pela mediana e pelo desvio absoluto mediano, em escala logarítmica quando os valores são muito assimétricos.
   - **Chance de um evento:** regressão logística validada em 20% dos dados separados, com AUC e a mudança na chance de cada característica, mantidas as demais.
   - **Perfis parecidos:** k-means com o número de grupos escolhido pela silhueta, e o que distingue cada perfil.
   - **Comprados juntos:** pares de itens com suporte, confiança e lift, e teste de acaso do par principal.
   - **Tempo de permanência:** curva de Kaplan-Meier, que trata quem ainda está ativo, e teste log-rank para comparar grupos.
   - **Funil de etapas:** de 2 a 8 etapas, cada uma uma condição (como `event_type = cart` ou "data de entrega preenchida"). Cada etapa conta só quem passou por todas as anteriores, por registro ou por quem acompanhar (sessão, cliente, pedido). Mostra a % da etapa anterior, a maior perda, quantos chegaram a uma etapa pulando as anteriores e, ao comparar grupos, a conversão de cada um com teste qui-quadrado. O programa sugere as etapas quando a base tem uma coluna de evento ou várias datas de andamento. A ordem no tempo não é conferida.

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

## Nomes e sigilo nas entregas

- **Dicionário de dados:** em Qualidade dos dados, **Carregar dicionário de dados** lê o dicionário oficial que acompanha a base (Excel ou CSV, sem layout fixo, como o do ENEM) e usa as descrições como nomes das colunas. Muda só o que é exibido.
- **Proteção de grupos pequenos:** grupos com poucos registros podem identificar pessoas. Com a proteção ligada (3, 5, 10 ou 20 registros), PDF, Word, resumo e painel exportado ocultam os números desses grupos e dizem quantas linhas foram ocultadas. A tela do analista continua completa.
- **Aviso antes de exportar:** colunas pessoais sem máscara (pelo nome ou mantidas pelo analista) e grupos com menos de 3 registros são apontados antes de gravar o arquivo.

## Validação

O programa reproduziu 33 de 33 indicadores publicados em dois estudos com bases públicas, em tabelas de até 73,8 milhões de linhas. Na versão 0.12, foi testado também em 10 bases públicas de setores diferentes (trabalho, eleições, educação, saúde, energia, varejo, hotelaria, gasto público, mobilidade e avaliações), com os números conferidos contra os valores oficiais. Veja [VALIDACAO.md](VALIDACAO.md).

## Desempenho

A base é lida, protegida e higienizada uma vez. Montar painel, escolher o foco, filtrar, cruzar, perguntar e exportar reaproveitam essa base em memória. Só **Atualizar agora** e a verificação a cada 15 minutos leem a fonte de novo, e o perfil das colunas é reaproveitado quando os dados não mudaram. A base sai da memória depois de 10 minutos sem uso.

## Bancos de dados

| Banco | Situação do teste |
|---|---|
| PostgreSQL, MySQL, MariaDB, Firebird, SQL Server, Oracle | Testados em servidores reais descartáveis |
| SQLite | Testado |
| DuckDB | Implementado, com leitura de arquivo |
| ODBC | Implementado, depende de um driver já existente na máquina |

## Usar a versão portátil

1. Copie a pasta `SafeAnalytics-0.18.0` inteira para um drive em NTFS ou exFAT.
2. Abra `SafeAnalytics.exe`.
3. Crie ou digite a senha do cofre. Ela não pode ser recuperada.
4. Para sair, clique em **Encerrar** e aguarde a janela fechar antes de remover o drive.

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
