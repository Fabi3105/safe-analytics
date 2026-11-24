# Safe Analytics

Software portátil para analisar dados sigilosos de empresas. Roda a partir de um drive externo, sem instalar nada no computador, sem IA e sem enviar dados para fora da máquina.

## O que faz

1. **Conecta** a arquivos (CSV, TSV, TXT, Excel, Parquet, JSON) ou bancos de dados, sempre em leitura, e **cruza várias fontes** por colunas-chave, medindo cobertura e multiplicação de linhas antes de executar.
2. **Protege** dados pessoais, com uma pergunta antes de cada análise: manter, mascarar, pseudonimizar ou remover.
3. **Higieniza** a base com regras escolhidas pelo usuário e registra cada ajuste.
4. **Apresenta** a base higienizada, com colunas, preenchimento, resumo e possibilidades, e **ressalta** os pontos mais relevantes por regras estatísticas. O analista escolhe o foco e pode montar cruzamentos próprios.
5. **Analisa** com painéis em SQL visível, editável e com hash de cada resultado. Cada indicador mostra a grandeza (R$, pedidos, dias, %) e o que mede, e um painel de correlação de Spearman mostra quais medidas andam juntas.
6. **Apresenta** um dashboard interativo com modo apresentação, que verifica novos dados a cada 15 minutos.
7. **Entrega** relatórios PDF e Word com a marca do Safe Analytics e do cliente, e a base higienizada com dicionário de dados, na pasta ou no servidor escolhido, com avisos de segurança.
8. **Responde perguntas** sobre o peso de cada fator descontando os demais (regressão múltipla validada), comparação, causas prováveis, evolução, mudança entre períodos, combinações, relação, concentração, retorno e meses atípicos, com evidência, SQL visível e próximas perguntas, sem IA.
9. **Audita** com um dossiê técnico: conciliação com a fonte, linhagem, integridade, testes estatísticos, robustez, reprodução, amostra para teste, checklist e registro do parecer do revisor.

## Validação

O programa reproduziu 33 de 33 indicadores publicados em dois estudos com bases públicas, em tabelas de até 73,8 milhões de linhas. Veja [VALIDACAO.md](VALIDACAO.md).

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

1. Copie a pasta `SafeAnalytics-0.8` inteira para um drive em NTFS ou exFAT.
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

## Arquitetura

```text
Fonte → Motor DuckDB isolado → Proteção → Higienização → Painéis SQL → API local → Dashboard
                                                ↓              ↓
                                       Base + dicionário   Relatórios e auditoria
```

Veja também [SECURITY.md](SECURITY.md).
