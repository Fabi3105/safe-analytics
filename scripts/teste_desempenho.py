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


def gerar(pasta: Path, linhas: int, so_vendas: bool = False) -> dict:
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
    if so_vendas:
        return {"vendas": str(vendas)}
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


class Pico:
    """Mede o pico de memoria do processo enquanto uma etapa roda (amostra a cada 0,2 s)."""

    def __init__(self):
        import psutil
        import threading
        self.processo, self.maximo, self._parar = psutil.Process(), 0, threading.Event()
        self._thread = threading.Thread(target=self._rodar, daemon=True)

    def _rodar(self):
        while not self._parar.is_set():
            self.maximo = max(self.maximo, self.processo.memory_info().rss)
            time.sleep(0.2)

    def __enter__(self):
        self.maximo = self.processo.memory_info().rss
        self._thread.start()
        return self

    def __exit__(self, *_erro):
        self._parar.set()
        self._thread.join()


def carga(tamanhos: list[int]) -> int:
    """Teste de carga: analise de um arquivo de vendas com 5, 20 e 50 milhoes de linhas.

    Mede tempo e pico de memoria da analise, de uma pergunta e da atualizacao. Os numeros servem para
    calibrar o aviso de tamanho que o programa mostra antes de abrir uma base grande (capacidade.py)."""
    import psutil
    livre_gb = psutil.virtual_memory().available / 1024 ** 3
    print(f"memoria livre no inicio: {livre_gb:.1f} GB | nucleos: {psutil.cpu_count()}", flush=True)
    falhas = []
    for linhas in tamanhos:
        base = Path(tempfile.mkdtemp(prefix="carga-"))
        servico = Service(base / "ws")
        servico.vault = Vault.create(servico.workspace, "frase-de-desempenho-1")
        servico.save_identity({"analista": "Teste", "empresa": "Carga"})
        try:
            inicio = time.time()
            caminho = gerar(base, linhas, so_vendas=True)["vendas"]
            tamanho_gb = Path(caminho).stat().st_size / 1024 ** 3
            print(f"{linhas:,} linhas geradas em {time.time() - inicio:.0f} s ({tamanho_gb:.2f} GB em disco)".replace(",", "."), flush=True)
            with Pico() as pico:
                inicio = time.time()
                doc = servico.create("Vendas", {"tipo": "arquivo", "caminho": caminho}, {})
                analise = time.time() - inicio
            with Pico() as pico_pergunta:
                inicio = time.time()
                servico.ask(doc["id"], {"tipo": "comparar", "medida": {"funcao": "media", "coluna": "nota"}, "grupo": "regiao"})
                pergunta = time.time() - inicio
            servico._close_ready()
            with Pico() as pico_atualizar:
                inicio = time.time()
                servico.refresh(doc["id"])
                atualizar = time.time() - inicio
            milhoes = linhas / 1_000_000
            memoria = max(pico.maximo, pico_pergunta.maximo, pico_atualizar.maximo) / 1024 ** 3
            print(f"  analise: {analise:.0f} s ({analise / milhoes:.1f} s por milhao) | pergunta: {pergunta:.1f} s | atualizar: {atualizar:.0f} s | "
                  f"pico de memoria: {memoria:.2f} GB ({memoria / milhoes * 1024:.0f} MB por milhao)", flush=True)
            if analise > LIMITES["analise_arquivo"] * milhoes:
                falhas.append(f"{linhas} linhas lento")
        except Exception as erro:  # registra so o tipo: a mensagem do motor pode citar valores
            print(f"  FALHOU com {linhas:,} linhas: {type(erro).__name__}".replace(",", "."), flush=True)
            falhas.append(f"{linhas} linhas falhou")
        finally:
            servico.shutdown()
            shutil.rmtree(base, ignore_errors=True)
    print("RESULTADO:", "APROVADO" if not falhas else "REPROVADO em " + ", ".join(falhas))
    return 0 if not falhas else 1


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--linhas", type=int, default=3_000_000)
    parser.add_argument("--carga", default="", help="tamanhos em milhoes separados por virgula, como 5,20,50")
    args = parser.parse_args()
    if args.carga:
        return carga([int(float(item) * 1_000_000) for item in args.carga.split(",") if item.strip()])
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
        if dossie["reprodutibilidade"]["contagem_codigo"]["divergente"]:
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
