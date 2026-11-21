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

## O que esta validação cobre

- Leitura de várias partes, contagens, filtros, cálculos de atraso e proporções.
- Para a ANAC, a reprodução completa do escopo do estudo a partir dos arquivos brutos.
- Para o CNPJ, totais de linhas e indicadores agregados sobre as tabelas já processadas pelo estudo.

## O que ela não cobre

- Os modelos e as análises avançadas dos estudos, como a nota de dívida do CNPJ.
- A tabela SCR do estudo CNPJ.
- SQL Server e Oracle em servidor real.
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
