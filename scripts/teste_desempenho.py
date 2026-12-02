"""Teste de tempo com bases sinteticas grandes. Reprova se alguma etapa passar do limite.

Uso:  .venv\\Scripts\\python.exe scripts\\teste_desempenho.py [--linhas 3000000]

Mede: analise de um arquivo grande, cruzamento por campo comum de 3 fontes grandes, reabertura do
cruzamento (deve vir do cofre) e dossie. Os limites valem para um computador de 4 nucleos e 8 GB de RAM;
uma mudanca que deixe o programa muito mais lento aparece aqui antes de chegar ao usuario.
Imprime so tempos e contagens.
"""

from __future__ import annotations

import argparse
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from safe_analytics.service import Service  # noqa: E402
from safe_analytics.vault import Vault  # noqa: E402

# Segundos por milhao de linhas, com folga de cerca de 2x sobre o medido em 0.15.0 (3 milhoes: analise 59 s,
# cruzamento 18 s, reabertura pelo cofre 0 s, dossie 1 s).
LIMITES = {"analise_arquivo": 40, "cruzamento_nivel": 15, "reabrir_cruzamento": 5, "dossie_cruzamento": 10}


def gerar(pasta: Path, linhas: int) -> dict:
    """Escreve direto em blocos, sem guardar tudo na memoria."""
    rng = random.Random(7)
    cidades = [f"35{n:04d}" for n in range(600)]
    vendas = pasta / "vendas.csv"
    with vendas.open("w", encoding="utf-8") as arquivo:
        arquivo.write("pedido;cliente;data;regiao;produto;preco;quantidade;nota\n")
        for n in range(linhas):
            arquivo.write(f"p{n};c{rng.randint(1, 200000)};2025-{1 + n % 12:02d}-{1 + n % 28:02d};{rng.choice('NSLO')};prod{rng.randint(1, 300)};"
                          f"{rng.uniform(10, 500):.2f};{rng.randint(1, 5)};{rng.randint(1, 5)}\n")
    fontes = {}
    for nome, colunas in (("emprego", "municipio;saldo;salario"), ("energia", "CodMunicipioIbge;NomMunicipio;SigUF;potencia"), ("saude", "CO_MUN;idade")):
        caminho = pasta / f"{nome}.csv"
        with caminho.open("w", encoding="utf-8") as arquivo:
            arquivo.write(colunas + "\n")
            for n in range(linhas // 3):
                cidade = rng.choice(cidades)
                if nome == "emprego":
                    arquivo.write(f"{cidade};{rng.choice([1, -1])};{rng.uniform(1400, 9000):.2f}\n")
                elif nome == "energia":
                    arquivo.write(f"{cidade}0;Cidade {cidade};{'SP' if int(cidade) % 2 else 'MG'};{rng.uniform(1, 50):.2f}\n")
                else:
                    arquivo.write(f"{cidade};{rng.randint(0, 99)}\n")
        fontes[nome] = str(caminho)
    return {"vendas": str(vendas), **fontes}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--linhas", type=int, default=3_000_000)
    args = parser.parse_args()
    milhoes = args.linhas / 1_000_000
    base = Path(tempfile.mkdtemp(prefix="desempenho-"))
    tempos, falhas = {}, []
    servico = Service(base / "ws")
    servico.vault = Vault.create(servico.workspace, "frase-de-desempenho-1")
    servico.save_identity({"analista": "Teste", "empresa": "Desempenho"})
    try:
        inicio = time.time()
        arquivos = gerar(base, args.linhas)
        print(f"bases geradas em {time.time() - inicio:.0f} s ({args.linhas:,} linhas de vendas e {args.linhas // 3:,} por fonte)".replace(",", "."), flush=True)

        inicio = time.time()
        servico.create("Vendas", {"tipo": "arquivo", "caminho": arquivos["vendas"]}, {})
        tempos["analise_arquivo"] = (time.time() - inicio, LIMITES["analise_arquivo"] * milhoes)

        tabelas = [{"apelido": n, "caminho": arquivos[n]} for n in ("emprego", "energia", "saude")]
        nivel = {"nome": "municipio", "fontes": [
            {"apelido": "emprego", "colunas": ["municipio"], "normalizacao": "ibge6"},
            {"apelido": "energia", "colunas": ["CodMunicipioIbge"], "normalizacao": "ibge6", "rotulos": {"nome": "NomMunicipio", "uf": "SigUF"}},
            {"apelido": "saude", "colunas": ["CO_MUN"], "normalizacao": "ibge6"}]}
        inicio = time.time()
        doc = servico.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})
        tempos["cruzamento_nivel"] = (time.time() - inicio, LIMITES["cruzamento_nivel"] * milhoes)

        servico._close_ready()
        inicio = time.time()
        with servico._base(servico._load(doc["id"]), None):
            pass
        tempos["reabrir_cruzamento"] = (time.time() - inicio, LIMITES["reabrir_cruzamento"] * max(1.0, milhoes))

        servico._close_ready()
        inicio = time.time()
        dossie = servico.generate_dossier(doc["id"])
        tempos["dossie_cruzamento"] = (time.time() - inicio, LIMITES["dossie_cruzamento"] * milhoes)
        if dossie["reprodutibilidade"]["contagem"]["Divergente"]:
            falhas.append("dossie com painel divergente")
    finally:
        servico.shutdown()
        shutil.rmtree(base, ignore_errors=True)
    for etapa, (gasto, limite) in tempos.items():
        situacao = "ok" if gasto <= limite else "LENTO"
        print(f"  {etapa}: {gasto:.0f} s (limite {limite:.0f} s) {situacao}")
        if gasto > limite:
            falhas.append(etapa)
    print("RESULTADO:", "APROVADO" if not falhas else "REPROVADO em " + ", ".join(falhas))
    return 0 if not falhas else 1


if __name__ == "__main__":
    sys.exit(main())
