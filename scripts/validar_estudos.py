"""Roda estudos publicos pelo Safe Analytics e compara com os numeros ja publicados.

Imprime apenas agregados. Uso: validar_estudos.py <pasta de trabalho> anac reclamacoes cnpj_base ...

As pastas dos estudos saem de `SAFE_ANALYTICS_DADOS` (ver `scripts/pastas_locais.py`), uma pasta por
estudo dentro da raiz. Sem a variavel, o script PARA com a mensagem dizendo o que definir -- caminho
absoluto de maquina nao entra num repositorio que vai a publico, e este arquivo carregava dois.

E a resolucao acontece DENTRO de `main`, nao no nivel do modulo: variavel lida no topo faria
`import validar_estudos` falhar em maquina que nao a tem, e quebraria qualquer coisa que so queira
importar o arquivo -- a propria suite inclusive.
"""

from __future__ import annotations

import json
import secrets
import sys
import time
from pathlib import Path

from safe_analytics.service import Service
from safe_analytics.vault import Vault

from pastas_locais import PastaNaoInformada, dentro_da_raiz

# As pastas dos dois estudos, por NOME, dentro da raiz dos dados locais. Nome de pasta descritivo
# nao e caminho de maquina; a raiz vem da variavel de ambiente, resolvida dentro de `main`.
ESTUDO_ANAC = ("Estudo_Voos_ANAC", "dados", "brutos")
ESTUDO_CNPJ = ("Estudo_Sobrevivencia_CNPJ", "dados", "processados")
NO_CLEANING = {key: False for key in ("padronizar_nomes", "aparar_espacos", "vazios_para_nulo", "placeholders_para_nulo", "converter_tipos")}

STRICT = "try_strptime({}, '%Y-%m-%d %H:%M:%S')"  # mesma leitura estrita da carga do estudo


def flight_checks(parse: str, expected: dict) -> list:
    time_columns = ", ".join(f"{parse.format(c)} AS {alias}" for c, alias in (
        ("partida_prevista", "pp"), ("partida_real", "pr"), ("chegada_prevista", "cp"), ("chegada_real", "cr")))
    scope = (f"WITH b AS (SELECT *, {time_columns} FROM dados), "
             "e AS (SELECT *, date_diff('second', pp, pr) / 60.0 AS atraso, date_diff('second', cp, cr) / 60.0 AS atraso_chegada FROM b "
             "WHERE codigo_tipo_linha = 'N' AND pp >= TIMESTAMP '2024-09-01' AND pp < TIMESTAMP '2026-09-01'), "
             "r AS (SELECT *, abs(atraso) >= 1350 AND (abs(atraso) % 1440 < 90 OR abs(atraso) % 1440 > 1350) AS erro FROM e WHERE situacao_voo <> 'CANCELADO') ")

    def pct(condition: str, table: str = "e") -> str:
        return f"{scope}SELECT round(100.0 * count(*) FILTER ({condition}) / count(*), 1) AS valor FROM {table}"

    queries = {
        "Linhas no VRA": "SELECT count(*) AS valor FROM dados",
        "Tipo de linha N": "SELECT count(*) AS valor FROM dados WHERE codigo_tipo_linha = 'N'",
        "Sem horário previsto": f"SELECT count(*) AS valor FROM dados WHERE {parse.format('partida_prevista')} IS NULL",
        "Voos no escopo": f"{scope}SELECT count(*) AS valor FROM e",
        "Realizados": f"{scope}SELECT count(*) AS valor FROM r",
        "Cancelados": f"{scope}SELECT count(*) AS valor FROM e WHERE situacao_voo = 'CANCELADO'",
        "Atraso na partida (%)": pct("atraso > 30", "r WHERE NOT erro"),
        "Atraso na chegada (%)": pct("atraso_chegada > 30", "r WHERE NOT erro"),
        "Partida antecipada (%)": pct("atraso < 0", "r"),
        "Cancelamento (%)": pct("situacao_voo = 'CANCELADO'"),
    }
    if "Erros de data" in expected:
        queries.update({
            "Erros de data": f"{scope}SELECT count(*) AS valor FROM r WHERE erro",
            "Atraso acima de 24 h": f"{scope}SELECT count(*) AS valor FROM r WHERE atraso > 1440",
            "Partida 2 h antes": f"{scope}SELECT count(*) AS valor FROM r WHERE atraso < -120",
            "Participação Azul (%)": pct("icao_empresa_aerea = 'AZU'"),
            "Participação LATAM (%)": pct("icao_empresa_aerea = 'TAM'"),
            "Participação Gol (%)": pct("icao_empresa_aerea = 'GLO'"),
        })
    return [(label, queries[label], value) for label, value in expected.items()]


def studies(anac: Path, cnpj: Path) -> dict:
    """Os estudos, com as pastas RECEBIDAS: nada aqui e resolvido em tempo de importe."""
    return {
        "anac": {
            # Definicao do estudo: horarios com fracao de segundo ficam vazios, como na carga original.
            "fonte": {"tipo": "arquivo", "caminho": str(anac), "padrao": "VRA_*.csv", "linhas_ignoradas": 1},
            "higienizacao": {"converter_tipos": False},
            "checks": flight_checks(STRICT, {
                "Linhas no VRA": 2016781, "Tipo de linha N": 1609160, "Sem horário previsto": 181860, "Voos no escopo": 1570951,
                "Realizados": 1540099, "Cancelados": 30852, "Erros de data": 126, "Atraso acima de 24 h": 15, "Partida 2 h antes": 134,
                "Atraso na partida (%)": 7.9, "Atraso na chegada (%)": 7.8, "Partida antecipada (%)": 56.1, "Cancelamento (%)": 2.0,
                "Participação Azul (%)": 35.6, "Participação LATAM (%)": 33.6, "Participação Gol (%)": 28.2,
            }),
        },
        "anac_corrigido": {
            # Higienizacao padrao do produto. A referencia aqui e a medicao independente por SQL direto nos brutos.
            "fonte": {"tipo": "arquivo", "caminho": str(anac), "padrao": "VRA_*.csv", "linhas_ignoradas": 1},
            "higienizacao": None,
            "checks": flight_checks("{}", {
                "Linhas no VRA": 2016781, "Tipo de linha N": 1609160, "Sem horário previsto": 57247, "Voos no escopo": 1580343,
                "Realizados": 1548607, "Cancelados": 31736, "Atraso na partida (%)": 7.9, "Atraso na chegada (%)": 7.9,
                "Partida antecipada (%)": 56.1, "Cancelamento (%)": 2.0,
            }),
        },
        "reclamacoes": {
            "fonte": {"tipo": "arquivo", "caminho": str(anac), "padrao": "dadosconsumidor*.csv", "linhas_ignoradas": 1}, "higienizacao": None,
            "checks": [
                ("Reclamações", "SELECT count(*) AS valor FROM dados", 193935),
                ("Reclamações 2024", "SELECT count(*) AS valor FROM dados WHERE substr(data_abertura::VARCHAR, 1, 4) = '2024'", 90595),
                ("Reclamações 2025", "SELECT count(*) AS valor FROM dados WHERE substr(data_abertura::VARCHAR, 1, 4) = '2025'", 103340),
                ("Sem código classificador", "SELECT count(*) AS valor FROM dados WHERE codigo_classificador_anac IS NULL", 3952),
                ("Sem nota (%)", "SELECT round(100.0 * count(*) FILTER (nota_do_consumidor IS NULL) / count(*), 1) AS valor FROM dados", 49.2),
                ("Azul, LATAM e Gol (%)", "SELECT round(100.0 * count(*) FILTER (nome_fantasia IN ('Azul Linhas Aéreas', 'Latam Airlines (Tam)', 'Gol Linhas Aéreas')) / count(*), 1) AS valor FROM dados", 81.8),
            ],
        },
        "cnpj_base": {
            "fonte": {"tipo": "arquivo", "caminho": str(cnpj / "base"), "padrao": "*.parquet"}, "higienizacao": NO_CLEANING,
            "checks": [
                ("Empresas", "SELECT count(*) AS valor FROM dados", 70517438),
                ("Natureza empresarial (%)", "SELECT round(100.0 * count(*) FILTER (natureza_juridica BETWEEN 2000 AND 2999) / count(*), 1) AS valor FROM dados", 91.4),
                ("Pessoa física com CNPJ (%)", "SELECT round(100.0 * count(*) FILTER (natureza_juridica BETWEEN 4000 AND 4999) / count(*), 1) AS valor FROM dados", 5.4),
                ("Sem fins lucrativos (%)", "SELECT round(100.0 * count(*) FILTER (natureza_juridica BETWEEN 3000 AND 3999) / count(*), 1) AS valor FROM dados", 3.1),
                ("Já foram MEI (milhões)", "SELECT round(count(*) FILTER (data_opcao_mei IS NOT NULL) / 1e6, 1) AS valor FROM dados", 37.4),
                ("Com dívida ativa (milhões)", "SELECT round(count(*) FILTER (n_inscricoes_pgfn > 0) / 1e6, 2) AS valor FROM dados", 6.77),
            ],
        },
        "cnpj_estab": {"fonte": {"tipo": "arquivo", "caminho": str(cnpj / "estab"), "padrao": "*.parquet"}, "higienizacao": NO_CLEANING,
                       "checks": [("Estabelecimentos", "SELECT count(*) AS valor FROM dados", 73809379)]},
        "cnpj_empresas": {"fonte": {"tipo": "arquivo", "caminho": str(cnpj / "empresas"), "padrao": "*.parquet"}, "higienizacao": NO_CLEANING,
                          "checks": [("Empresas (tabela)", "SELECT count(*) AS valor FROM dados", 70517438)]},
        "cnpj_simples": {"fonte": {"tipo": "arquivo", "caminho": str(cnpj / "simples"), "padrao": "*.parquet"}, "higienizacao": NO_CLEANING,
                         "checks": [("Optantes Simples/MEI", "SELECT count(*) AS valor FROM dados", 50806102)]},
        "cnpj_socios": {"fonte": {"tipo": "arquivo", "caminho": str(cnpj / "socios"), "padrao": "*.parquet"}, "higienizacao": NO_CLEANING,
                        "checks": [("Vínculos de sócios", "SELECT count(*) AS valor FROM dados", 28495961)]},
        "cnpj_pgfn": {"fonte": {"tipo": "arquivo", "caminho": str(cnpj / "pgfn"), "padrao": "*.parquet"}, "higienizacao": NO_CLEANING,
                      "checks": [("Inscrições na dívida ativa", "SELECT count(*) AS valor FROM dados", 32339322)]},
    }


def run(service: Service, name: str, study: dict) -> list[dict]:
    panels = [{"id": f"c{index}", "titulo": check[0], "tipo": "indicador", "sql": check[1]} for index, check in enumerate(study["checks"])]
    start = time.perf_counter()
    doc = service.create(name, study["fonte"], {}, study["higienizacao"], panels)
    seconds = time.perf_counter() - start
    rows = []
    for panel, (label, _sql, expected) in zip(panels, study["checks"]):
        result = doc["resultado"]["paineis"][panel["id"]]
        value = result["linhas"][0][0] if not result["erro"] and result["linhas"] else None
        rows.append({"estudo": name, "indicador": label, "referencia": expected, "software": value, "erro": result["erro"], "confere": value == expected})
    print(f"\n{name}: {sum(r['confere'] for r in rows)}/{len(rows)} conferem em {seconds:.0f} s", flush=True)
    for row in rows:
        print(f"  {'OK ' if row['confere'] else 'DIF'} {row['indicador']}: referência={row['referencia']} software={row['software']} {row['erro'] or ''}", flush=True)
    return rows


def main() -> int:
    base = Path(sys.argv[1])
    try:
        anac = dentro_da_raiz(ESTUDO_ANAC[0]).joinpath(*ESTUDO_ANAC[1:])
        cnpj = dentro_da_raiz(ESTUDO_CNPJ[0]).joinpath(*ESTUDO_CNPJ[1:])
    except PastaNaoInformada as erro:
        print(f"validar_estudos: {erro}", file=sys.stderr)
        print("Uso:  validar_estudos.py <pasta de trabalho> <estudo> ...", file=sys.stderr)
        return 2
    disponiveis = studies(anac, cnpj)
    service = Service(base / "workspace")
    service.vault = Vault.create(service.workspace, secrets.token_urlsafe(24))
    results, failed = [], 0
    for name in sys.argv[2:]:
        try:
            results += run(service, name, disponiveis[name])
        except Exception as error:
            failed += 1
            print(f"\nFALHA {name}: {type(error).__name__}", flush=True)
    (base / "comparacao.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if failed or not all(r["confere"] for r in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
