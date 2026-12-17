"""Roda o teste de tela (frontend/e2e/jornada.mjs) com dados sinteticos e mostra o resultado de cada etapa.

Uso:  .venv\\Scripts\\python.exe scripts\\e2e.py [pasta do pacote portatil]
Com a pasta do pacote, a tela testada e a do pacote, com o Python dele.
Precisa do Edge instalado e de `npm install` em frontend. Compile a interface antes (npm run build).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def caminho_curto(caminho: Path) -> str:
    """Caminho para mostrar na tela, sem o nome de usuario da maquina.

    A pasta de trabalho do e2e e criada dentro da pasta temporaria do sistema, e no Windows ela fica
    debaixo do perfil do usuario. Imprimir o caminho absoluto da falha jogava o nome de quem rodou na
    saida do terminal -- mesma classe de vazamento que a saida do produto nao admite. Aqui so sai o
    trecho relativo a pasta temporaria; se o arquivo estiver fora dela, sai so o nome.
    """
    try:
        return caminho.resolve().relative_to(Path(tempfile.gettempdir()).resolve()).as_posix()
    except ValueError:
        return caminho.name
sys.path.insert(0, str(ROOT / "scripts"))
from teste_pacote_limpo import sinteticos  # noqa: E402


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="e2e-"))
    dados = work / "dados"
    dados.mkdir()
    sinteticos(dados)
    node = shutil.which("node")
    if not node:
        print("Node nao encontrado.")
        return 2
    env = {**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")}
    python = sys.executable
    if len(sys.argv) > 1:
        # Pasta do pacote portatil: a tela testada e a do pacote, com o Python dele.
        python = str(Path(sys.argv[1]).resolve() / "runtime/python/python.exe")
        env.pop("PYTHONPATH")
        print("testando o pacote:", Path(sys.argv[1]).name)
    run = subprocess.run([node, str(ROOT / "frontend/e2e/jornada.mjs"), python, str(work), str(dados)], cwd=str(ROOT / "frontend"),
                         env=env, capture_output=True, text=True, encoding="utf-8", timeout=1800)
    line = next((item for item in reversed(run.stdout.strip().splitlines()) if item.startswith("{")), None)
    if not line:
        print("o teste nao terminou:", (run.stderr.strip().splitlines() or ["sem mensagem"])[-1][:300])
        return 1
    result = json.loads(line)
    failed = [item for item in result["etapas"] if not item["ok"]]
    for item in result["etapas"]:
        print(f"  {'ok' if item['ok'] else 'FALHOU'}: {item['etapa']}" + (f" ({item['segundos']} s)" if item["ok"] else f" -> {item['erro']}"))
    print("erros de tela:", len(result["erros_de_tela"]), result["erros_de_tela"][:3])
    print("pedidos para fora do computador:", len(result["pedidos_externos"]), result["pedidos_externos"][:3])
    # DEZENOVE desde a PR C: entrou o passo da analise em `en-US`, que escolhe o idioma na tela e
    # confere pelo VALOR BRUTO de `GET /api/analises/{id}` que foi isso que ficou gravado.
    expected = 19
    approved = not failed and len(result["etapas"]) == expected and not result["erros_de_tela"] and not result["pedidos_externos"]
    if not approved and (work / "e2e-falha.png").exists():
        print("imagem da falha (dentro da pasta temporaria do sistema):", caminho_curto(work / "e2e-falha.png"))
    else:
        shutil.rmtree(work, ignore_errors=True)
    print("RESULTADO:", "APROVADO" if approved else "REPROVADO")
    return 0 if approved else 1


if __name__ == "__main__":
    sys.exit(main())
