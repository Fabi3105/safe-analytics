# Safe Analytics

Software portátil para analisar dados sigilosos de empresas. Roda a partir de um drive externo, sem instalar nada no computador, sem IA e sem enviar dados para fora da máquina.

## O que faz

1. **Conecta** a arquivos (CSV, TSV, TXT, Excel, Parquet, JSON) ou bancos de dados, sempre em leitura.
2. **Protege** dados pessoais, com uma pergunta antes de cada análise: manter, mascarar, pseudonimizar ou remover.
3. **Higieniza** a base com regras escolhidas pelo usuário e registra cada ajuste.
4. **Ressalta** os pontos mais relevantes da base, por regras estatísticas, para o analista escolher o foco.
5. **Analisa** com painéis em SQL visível, editável e com hash de cada resultado.
6. **Apresenta** um dashboard interativo com modo apresentação, que verifica novos dados a cada 15 minutos.
7. **Entrega** relatórios PDF e Word com a marca do Safe Analytics e do cliente, e a base higienizada com dicionário de dados.

## Validação

O programa reproduziu 33 de 33 indicadores publicados em dois estudos com bases públicas, em tabelas de até 73,8 milhões de linhas. Veja [VALIDACAO.md](VALIDACAO.md).

## Bancos de dados

| Banco | Situação do teste |
|---|---|
| PostgreSQL, MySQL, MariaDB, Firebird, SQL Server | Testados em servidores reais descartáveis |
| SQLite | Testado |
| DuckDB | Implementado, com leitura de arquivo |
| Oracle | Implementado, **ainda não testado em servidor real** |
| ODBC | Implementado, depende de um driver já existente na máquina |

## Usar a versão portátil

1. Copie a pasta `SafeAnalytics` para um drive em NTFS ou exFAT.
2. Abra `Abrir Safe Analytics.bat`.
3. Crie ou digite a senha do cofre. Ela não pode ser recuperada.
4. Para sair, clique em **Encerrar** e aguarde a janela fechar antes de remover o drive.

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
