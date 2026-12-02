"""Teste do pacote portatil como se fosse um computador limpo, sem internet. So dados sinteticos.

Uso:  .venv\\Scripts\\python.exe scripts\\teste_pacote_limpo.py dist\\SafeAnalytics-0.15.0

1. Copia o pacote para uma pasta temporaria com espacos e acentos (como "E:\\Análises do Cliente").
2. Roda o Python do proprio pacote com o ambiente zerado: PATH so com o Windows, pastas de usuario
   novas e vazias, sem variaveis de Python. Nada do Python de desenvolvimento e usado.
3. Bloqueia a rede dentro do processo: qualquer tentativa de sair do computador reprova o teste.
4. Faz a jornada: cofre, analise, pergunta, relatorios, resumo, dossie, exportacoes e cruzamento por campo comum.
5. Sobe o servidor do pacote e confere a tela de entrada e a interface.
Imprime so contagens e resultados de conferencia, nunca valores.
"""

from __future__ import annotations

import argparse
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

JORNADA = r'''
import socket, sys, json
from pathlib import Path
LOCAL = {"127.0.0.1", "::1", "localhost"}
tentativas = []
_c, _g = socket.socket.connect, socket.getaddrinfo
def connect(self, address):
    host = address[0] if isinstance(address, tuple) else str(address)
    if self.family in (socket.AF_INET, socket.AF_INET6) and host not in LOCAL:
        tentativas.append(host); raise OSError("rede bloqueada")
    return _c(self, address)
def getaddrinfo(host, *a, **k):
    if host not in LOCAL and host is not None:
        tentativas.append(host); raise OSError("rede bloqueada")
    return _g(host, *a, **k)
socket.socket.connect, socket.getaddrinfo = connect, getaddrinfo

import safe_analytics
from safe_analytics.service import Service
from safe_analytics.vault import Vault
dados, saida, ws = (Path(p) for p in sys.argv[1:4])
etapas = {}
def etapa(nome, funcao):
    try:
        funcao(); etapas[nome] = "ok"
    except Exception as erro:  # o tipo do erro basta; a mensagem pode citar valores
        etapas[nome] = "FALHOU: " + type(erro).__name__
s = Service(ws)
s.vault = Vault.create(ws, "frase-do-teste-limpo-123")
s.save_identity({"analista": "Teste", "empresa": "Pacote limpo"})
doc = {}
def criar():
    doc.update(s.create("Vendas", {"tipo": "arquivo", "caminho": str(dados / "vendas.csv")}, {"cliente": "pseudonimizar"}))
etapa("analise", criar)
if doc:
    i = doc["id"]
    etapa("pergunta", lambda: s.ask(i, s.questions(i)["sugestoes"][0]["spec"]))
    for f in ("pdf", "docx"):
        etapa(f"relatorio {f}", lambda f=f: s.build_report(i, f, str(saida), "rel_" + f, confirmado=True))
        etapa(f"resumo {f}", lambda f=f: s.build_report(i, f, str(saida), "resumo_" + f, confirmado=True, resumo=True))
    etapa("dossie", lambda: s.generate_dossier(i))
    etapa("dossie pdf", lambda: s.export_dossier(i, "pdf", str(saida), "dossie", confirmado=True))
    etapa("base parquet", lambda: s.export_base(i, "parquet", str(saida), "base", confirmado=True))
    etapa("base excel", lambda: s.export_base(i, "xlsx", str(saida), "base_xlsx", confirmado=True))
    etapa("painel html", lambda: s.export_dashboard(i, "html", str(saida), "painel", confirmado=True))
    etapa("power bi", lambda: s.export_dashboard(i, "powerbi", str(saida), "powerbi", confirmado=True))
tabelas = [{"apelido": n, "caminho": str(dados / f"{n}.csv")} for n in ("emprego", "energia", "eleicao")]
nivel = {"nome": "municipio", "fontes": [
    {"apelido": "emprego", "colunas": ["municipio"], "normalizacao": "ibge6"},
    {"apelido": "energia", "colunas": ["CodMunicipioIbge"], "normalizacao": "ibge6", "rotulos": {"nome": "NomMunicipio", "uf": "SigUF"}},
    {"apelido": "eleicao", "colunas": ["NM_MUNICIPIO", "SG_UF"], "normalizacao": "nome", "abrir": {"coluna": "NM_VOTAVEL", "medida": "QT_VOTOS"},
     "traducao": {"fonte": "energia", "colunas": ["NomMunicipio", "SigUF"], "para": "CodMunicipioIbge", "normalizacao_para": "ibge6"}}]}
nd = {}
etapa("cruzamento por campo comum", lambda: nd.update(s.create("Municipios", {"tipo": "cruzamento", "tabelas": tabelas, "nivel": nivel}, {})))
if nd:
    etapa("dossie do cruzamento", lambda: s.generate_dossier(nd["id"]))
s.shutdown()
print(json.dumps({"versao": safe_analytics.__version__, "etapas": etapas, "tentativas_de_rede": len(tentativas),
                  "arquivos_gerados": len(list(saida.iterdir()))}))
'''


def sinteticos(pasta: Path) -> None:
    rng = random.Random(11)
    linhas = ["pedido;cliente;data;regiao;produto;preco;quantidade;nota;uf"]
    ufs = ["SP", "MG", "RJ", "BA", "PR", "RS", "PE", "GO"]  # sem sorteio: nao muda as demais colunas
    for n in range(3000):
        dia = f"2025-{1 + n % 12:02d}-{1 + n % 28:02d}"
        linhas.append(f"p{n};c{rng.randint(1, 900)};{dia};{rng.choice(['Sul', 'Norte', 'Leste'])};prod{rng.randint(1, 30)};"
                      f"{rng.uniform(10, 500):.2f};{rng.randint(1, 5)};{rng.randint(1, 5)};{ufs[n % len(ufs)]}")
    (pasta / "vendas.csv").write_text("\n".join(linhas), encoding="utf-8")
    cidades = [(f"35{n:04d}0", f"Cidade {n}", rng.choice(["SP", "MG"])) for n in range(60)]
    (pasta / "emprego.csv").write_text("municipio;saldomovimentacao;salario\n" + "\n".join(
        f"{c[:6]};{rng.choice([1, -1])};{rng.uniform(1400, 6000):.2f}" for c, _n, _u in cidades for _ in range(rng.randint(5, 40))), encoding="utf-8")
    # Dicionario de dados no formato livre dos orgaos publicos: titulo, tipo e descricao.
    (pasta / "dicionario.csv").write_text("Dicionario de variaveis;;\nVARIAVEL;TIPO;DESCRICAO\nsaldomovimentacao;Num;Saldo de admissoes menos desligamentos\n"
                                          "salario;Num;Salario mensal do vinculo\nMdaPotenciaInstaladaKW;Num;Potencia instalada em kW\n", encoding="utf-8")
    # Segundo mes do emprego, com as mesmas colunas: serve para testar a troca de arquivo num modelo salvo.
    (pasta / "emprego_mes2.csv").write_text("municipio;saldomovimentacao;salario\n" + "\n".join(
        f"{c[:6]};{rng.choice([1, -1])};{rng.uniform(1400, 6000):.2f}" for c, _n, _u in cidades for _ in range(rng.randint(5, 40))), encoding="utf-8")
    (pasta / "energia.csv").write_text("CodMunicipioIbge;NomMunicipio;SigUF;MdaPotenciaInstaladaKW\n" + "\n".join(
        f"{c};{n};{u};{rng.uniform(1, 20):.2f}".replace(".", ",") for c, n, u in cidades for _ in range(3)), encoding="utf-8")
    (pasta / "eleicao.csv").write_text("NM_MUNICIPIO;SG_UF;NM_VOTAVEL;QT_VOTOS\n" + "\n".join(
        f"{(n.upper() if n != 'Cidade 7' else 'CIDADDE 7')};{u};{v};{rng.randint(50, 900)}" for _c, n, u in cidades for v in ("ANA", "BRUNO")), encoding="utf-8")  # um nome com grafia errada


def ambiente_limpo(base: Path) -> dict:
    """So o Windows no PATH e pastas de usuario novas: nada herdado do computador de desenvolvimento."""
    windir = os.environ.get("SystemRoot", r"C:\Windows")
    perfil = base / "perfil"
    for pasta in ("AppData/Roaming", "AppData/Local", "Temp"):
        (perfil / pasta).mkdir(parents=True, exist_ok=True)
    return {"SystemRoot": windir, "windir": windir, "PATH": f"{windir}\\System32;{windir}", "USERPROFILE": str(perfil),
            "APPDATA": str(perfil / "AppData/Roaming"), "LOCALAPPDATA": str(perfil / "AppData/Local"),
            "TEMP": str(perfil / "Temp"), "TMP": str(perfil / "Temp"), "COMPUTERNAME": "LIMPO", "USERNAME": "teste",
            "NUMBER_OF_PROCESSORS": os.environ.get("NUMBER_OF_PROCESSORS", "4"), "PROCESSOR_ARCHITECTURE": "AMD64"}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pacote")
    parser.add_argument("--manter", action="store_true", help="nao apagar a copia ao final")
    args = parser.parse_args()
    origem = Path(args.pacote).resolve()
    if not (origem / "runtime/python/python.exe").exists():
        print("Pasta nao parece um pacote portatil.")
        return 2
    base = Path(tempfile.mkdtemp(prefix="pacote-limpo-"))
    destino = base / "Análises do Cliente" / origem.name
    falhas = []
    try:
        print("copiando o pacote (sem workspace e sem exportados)...", flush=True)
        shutil.copytree(origem, destino, ignore=shutil.ignore_patterns("workspace", "exportados"))
        # Integridade: a copia confere com o manifesto gravado no exe (rapida e completa).
        exe = destino / "SafeAnalytics.exe"
        if (destino / "runtime/manifesto.txt").exists():
            for modo in ("--conferir", "--verificar"):
                codigo = subprocess.run([str(exe), modo, "--silencioso"], timeout=300).returncode
                print(f"integridade {modo[2:]}: {'ok' if codigo == 0 else 'FALHOU'}")
                if codigo:
                    falhas.append(f"integridade {modo[2:]}")
        else:
            print("integridade: pacote sem manifesto (gerado antes da 0.16)")
        dados, saida, ws = base / "dados", base / "saida", destino / "workspace"
        dados.mkdir()
        saida.mkdir()
        sinteticos(dados)
        jornada = base / "jornada.py"
        jornada.write_text(JORNADA, encoding="utf-8")
        env = ambiente_limpo(base)
        python = destino / "runtime/python/python.exe"
        inicio = time.time()
        rodada = subprocess.run([str(python), "-B", "-X", "utf8", str(jornada), str(dados), str(saida), str(ws)],
                                env=env, cwd=str(destino), capture_output=True, text=True, encoding="utf-8", timeout=1800)
        linha = (rodada.stdout.strip().splitlines() or [""])[-1]
        print(f"jornada em {time.time() - inicio:.0f} s, codigo de saida {rodada.returncode}")
        if not linha.startswith("{"):
            # So o tipo do erro: o rastreamento pode citar valores, mas aqui os dados sao sinteticos.
            print("a jornada nao terminou:", (rodada.stderr.strip().splitlines() or ["sem mensagem"])[-1][:300])
            return 1
        import json
        resultado = json.loads(linha)
        print("versao:", resultado["versao"])
        for nome, situacao in resultado["etapas"].items():
            print(f"  {nome}: {situacao}")
            if situacao != "ok":
                falhas.append(nome)
        print("tentativas de rede:", resultado["tentativas_de_rede"], "| arquivos gerados:", resultado["arquivos_gerados"])
        if resultado["tentativas_de_rede"]:
            falhas.append("rede")

        print("subindo o servidor do pacote...", flush=True)
        servidor_ws = base / "ws_servidor"
        processo = subprocess.Popen([str(python), "-B", "-X", "utf8", "-m", "safe_analytics.app", "--workspace", str(servidor_ws), "--sem-janela"],
                                    env=env, cwd=str(destino), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8")
        try:
            endereco, limite = None, time.time() + 120
            while time.time() < limite and not endereco:
                texto = processo.stdout.readline()
                encontrado = re.search(r"http://127\.0\.0\.1:\d+/entrar\?t=\S+", texto or "")
                endereco = encontrado.group(0) if encontrado else None
                if processo.poll() is not None:
                    break
            if not endereco:
                falhas.append("servidor")
                print("  o servidor nao informou o endereco")
            else:
                abridor = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(), urllib.request.ProxyHandler({}))
                entrada = abridor.open(endereco, timeout=30)
                raiz = endereco.split("/entrar")[0]
                pagina = abridor.open(raiz + "/", timeout=30).read().decode("utf-8", errors="ignore")
                politica = entrada.headers.get("Content-Security-Policy", "")
                ok = entrada.status == 200 and "<title>Safe Analytics" in pagina and "connect-src 'self'" in politica
                print("  tela de entrada e interface:", "ok" if ok else "FALHOU")
                if not ok:
                    falhas.append("interface")
        finally:
            processo.kill()
            processo.wait(timeout=30)
    finally:
        if args.manter:
            print("copia mantida em", base)
        else:
            shutil.rmtree(base, ignore_errors=True)
    print("RESULTADO:", "APROVADO" if not falhas else "REPROVADO em " + ", ".join(falhas))
    return 0 if not falhas else 1


if __name__ == "__main__":
    sys.exit(main())
