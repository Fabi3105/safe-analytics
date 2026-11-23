"""Gera a base de exemplo do tutorial. Todos os dados sao ficticios e reproduziveis."""

from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

REGIOES = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]
PESOS_REGIAO = [8, 18, 10, 46, 18]
SEGMENTOS = ["Varejo", "Atacado", "Corporativo"]
CATEGORIAS = {"Alimentos": 22.0, "Bebidas": 14.0, "Limpeza": 18.0, "Higiene": 26.0, "Papelaria": 9.0}


def _br(value: float) -> str:
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar(destino: Path, clientes: int = 400, produtos: int = 40, vendas_mes: int = 500) -> None:
    rng = random.Random(2026)
    (destino / "vendas").mkdir(parents=True, exist_ok=True)

    regiao_cliente: dict[int, str] = {}
    linhas = ["codigo_cliente,nome_cliente,email,regiao,segmento"]
    for numero in range(1, clientes + 1):
        regiao = rng.choices(REGIOES, PESOS_REGIAO)[0]
        regiao_cliente[numero] = regiao
        linhas.append(f"{numero},Cliente Ficticio {numero:04d},cliente{numero:04d}@exemplo.invalid,{regiao},{rng.choice(SEGMENTOS)}")
    (destino / "clientes.csv").write_text("\n".join(linhas) + "\n", encoding="utf-8")

    livro = Workbook()
    aba = livro.active
    aba.title = "produtos"
    aba.append(["Codigo Produto", "produto", "categoria", "custo_unitario"])
    precos: dict[str, float] = {}
    nomes = list(CATEGORIAS)
    for numero in range(1, produtos + 1):
        categoria = nomes[numero % len(nomes)]
        custo = round(CATEGORIAS[categoria] * rng.uniform(0.6, 1.5), 2)
        codigo = f"P{numero:03d}"
        precos[codigo] = custo
        aba.append([codigo, f"Produto {numero:03d}", categoria, custo])
    livro.save(destino / "produtos.xlsx")

    venda = 0
    codigos = list(precos)
    for mes in range(1, 13):
        inicio = date(2025, mes, 1)
        dias = ((date(2025 + mes // 12, mes % 12 + 1, 1)) - inicio).days
        saida = ["id_venda;codigo_cliente;codigo_produto;data_venda;quantidade;valor_total"]
        for _ in range(int(vendas_mes * (1 + mes * 0.03))):
            venda += 1
            # Cerca de 2% das vendas citam um cliente que nao esta no cadastro, de proposito.
            cliente = rng.randint(clientes + 1, clientes + 30) if rng.random() < 0.02 else rng.randint(1, clientes)
            produto = rng.choice(codigos)
            quantidade = rng.randint(1, 12)
            fator = 1.9 if regiao_cliente.get(cliente) == "Sudeste" else 1.4
            valor = quantidade * precos[produto] * fator * rng.uniform(0.9, 1.1)
            texto_produto = produto.lower() if rng.random() < 0.15 else f" {produto} " if rng.random() < 0.1 else produto
            texto_valor = "N/A" if rng.random() < 0.01 else _br(valor)
            dia = inicio + timedelta(days=rng.randrange(dias))
            saida.append(f"{venda};C-{cliente:05d};{texto_produto};{dia:%d/%m/%Y};{quantidade};{texto_valor}")
        (destino / "vendas" / f"vendas_2025_{mes:02d}.csv").write_text("\n".join(saida) + "\n", encoding="utf-8")

    (destino / "LEIA-ME.txt").write_text(
        "Base de exemplo do tutorial. Todos os nomes, codigos e valores sao ficticios.\r\n", encoding="utf-8")


if __name__ == "__main__":
    gerar(Path(sys.argv[1]))
