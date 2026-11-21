# Safe Analytics

Software local para analisar dados sigilosos de empresas. Conecta a arquivos e bancos de dados, analisa, apresenta dashboards e gera relatórios, sem IA e sem enviar dados para fora da máquina.

## Estado atual

| Etapa | Situação |
|---|---|
| Leitura de CSV, TSV, TXT, Excel, Parquet e JSON | Pronto |
| Perfil e qualidade dos dados | Pronto |
| Trilha de auditoria com verificação de integridade | Pronto |
| Bloqueio de dados e credenciais no Git | Pronto |
| Bancos de dados (PostgreSQL, MySQL, SQL Server, Oracle, SQLite) | Próximo |
| Pipelines de análise personalizáveis | Planejado |
| Dashboard interativo com atualização automática | Planejado |
| Relatórios PDF e Word | Planejado |
| Modo servidor com login e perfis | Planejado |

## Instalação

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
git config core.hooksPath .githooks
```

## Uso

```powershell
.\.venv\Scripts\safe-analytics.exe perfil caminho\do\arquivo.csv
.\.venv\Scripts\safe-analytics.exe verificar-auditoria
```

O terminal mostra apenas contagens. O perfil completo, que contém valores dos dados, fica em `workspace/perfis/`, pasta ignorada pelo Git.

## Arquitetura planejada

```text
Fontes → Conectores → Motor DuckDB isolado → Pipelines → API local → Dashboard
                                                  ↓
                                     Auditoria e relatórios
```

- **Análise:** Python, DuckDB e Polars, com processamento de dados maiores que a memória.
- **Interface:** React servido por FastAPI em `127.0.0.1`, sem CDN nem recursos externos.
- **Personalização:** cada análise é um arquivo YAML/SQL versionável, visível para o analista.

Veja também [SECURITY.md](SECURITY.md).
