"""Detecta dados pessoais e aplica a decisao tomada antes de cada analise."""

from __future__ import annotations

import re
import unicodedata

from .connectors import VIEW_NAME, Source

ACTIONS = {"manter", "mascarar", "pseudonimizar", "remover"}
NAME_RULES = [
    ("CPF", r"(^|_)(cpf|cpfcnpj|cpf_cnpj|cnpjcpf|cnpj_cpf)($|_)", "pseudonimizar"),
    ("CNPJ", r"(^|_)cnpj($|_)", "pseudonimizar"),
    ("Documento", r"(^|_)(rg|cnh|pis|pasep|nis|passaporte|titulo_eleitor)($|_)", "pseudonimizar"),
    ("E-mail", r"(^|_)e?_?mail($|_)", "mascarar"),
    ("Telefone", r"(^|_)(telefone|fone|celular|whatsapp|phone)($|_)", "mascarar"),
    # Vem antes de "Nome": pseudonimizar preserva a contagem de pessoas distintas.
    ("Código de pessoa", r"(^|_)(id|cod|codigo|matricula)_(cliente|funcionario|colaborador|paciente|pessoa|usuario)($|_)|(^|_)(customer|client|cliente|user|usuario|employee|funcionario|patient|paciente|member|associado)_(unique_)?(id|cod|codigo|key|number|no)($|_)", "pseudonimizar"),
    ("Nome", r"(^|_)(nome|name|nom|cliente|funcionario|colaborador|paciente|responsavel|razao_social|titular|portador|beneficiario|favorecido|proprietario)($|_)", "mascarar"),
    ("Endereço", r"(^|_)(endereco|logradouro|address|rua|cep|complemento)($|_)", "mascarar"),
    ("Nascimento", r"(^|_)(nascimento|birth|dt_nasc|data_nasc)($|_)", "remover"),
    ("Financeiro", r"(^|_)(cartao|card|iban|conta_bancaria|agencia|pix)($|_)", "remover"),
    ("Salário", r"(^|_)(salario|remuneracao|salary)($|_)", "manter"),
    ("Dado sensível", r"(^|_)(religiao|raca|etnia|orientacao_sexual|saude|diagnostico|biometria)($|_)", "remover"),
]
NOT_PERSON = re.compile(r"(^|_)(products?|produtos?|categoria|category|marca|brand|item|itens|loja|store|filial|cidade|city|estado|state|departamento|setor"
                        r"|orgao|orgaos|unidade|gestora|ministerio|secretaria|municipio|empresa|companhia|agencia|instituicao|hotel|hospital|escola"
                        r"|votavel|ue|local|regiao|region|pais|country|distribuidora|agente|estacao|usina|empreendimento)($|_)")
PERSON = re.compile(r"(^|_)(cliente|customer|funcionario|colaborador|paciente|responsavel|pessoa|usuario|user|contato|contact|titular|portador|beneficiario|favorecido|proprietario)($|_)")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE = re.compile(r"^\+?(55)?\s*\(?\d{2}\)?\s*9?\d{4}[-\s]?\d{4}$")


def _norm(name: str) -> str:
    # Separa camelCase antes de baixar a caixa: NomTitularEmpreendimento vira nom_titular_empreendimento.
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", text).lower()
    return re.sub(r"[^a-z0-9]+", "_", text).strip("_")


def _rule_matches(label: str, pattern: str, normalized: str) -> bool:
    """Nome de produto ou categoria nao e nome de pessoa. Na duvida, a coluna continua sinalizada."""
    if not re.search(pattern, normalized):
        return False
    return not (label == "Nome" and NOT_PERSON.search(normalized) and not PERSON.search(normalized))


def _check_digits(digits: str, weights: list[int]) -> int:
    rest = sum(int(d) * w for d, w in zip(digits, weights)) % 11
    return 0 if rest < 2 else 11 - rest


def valid_cpf(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if len(digits) != 11 or len(set(digits)) == 1:
        return False
    return (_check_digits(digits[:9], list(range(10, 1, -1))) == int(digits[9])
            and _check_digits(digits[:10], list(range(11, 1, -1))) == int(digits[10]))


def valid_cnpj(value: str) -> bool:
    digits = re.sub(r"\D", "", value)
    if len(digits) != 14 or len(set(digits)) == 1:
        return False
    first = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return (_check_digits(digits[:12], first) == int(digits[12])
            and _check_digits(digits[:13], [6] + first) == int(digits[13]))


def _content_rule(values: list[str]) -> tuple[str, str] | None:
    if not values:
        return None
    for label, test, action in (
        ("CPF", valid_cpf, "pseudonimizar"),
        ("CNPJ", valid_cnpj, "pseudonimizar"),
        ("E-mail", EMAIL.match, "mascarar"),
        ("Telefone", PHONE.match, "mascarar"),
    ):
        if sum(1 for value in values if test(value.strip())) / len(values) >= 0.8:
            return label, action
    return None


SAMPLE_BLOCK = 20000


def detect_personal(source: Source, sample: int = 1000) -> list[dict]:
    """Retorna so nomes de colunas e categorias, nunca exemplos de valores.

    O conteudo e lido de um bloco inicial da base, copiado uma vez. Consultar a visao coluna por
    coluna relia o arquivo inteiro a cada vez quando a coluna tinha muitos vazios.
    """
    con = source.con
    con.execute(f"CREATE OR REPLACE TEMP TABLE _amostra_privacidade AS SELECT * FROM {VIEW_NAME} LIMIT {SAMPLE_BLOCK}")
    try:
        return _detect(con, sample)
    finally:
        con.execute("DROP TABLE IF EXISTS _amostra_privacidade")


def _detect(con, sample: int) -> list[dict]:
    result = []
    for entry in con.execute(f"DESCRIBE {VIEW_NAME}").fetchall():
        name, dtype = entry[0], entry[1]
        normalized = _norm(name)
        category, action, origin = None, "manter", None
        for label, pattern, suggested in NAME_RULES:
            if _rule_matches(label, pattern, normalized):
                category, action, origin = label, suggested, "nome da coluna"
                break
        if dtype == "VARCHAR" or dtype.startswith(("BIGINT", "HUGEINT", "UBIGINT")):
            quoted = '"' + name.replace('"', '""') + '"'
            rows = con.execute(
                f"SELECT {quoted}::VARCHAR FROM _amostra_privacidade WHERE {quoted} IS NOT NULL LIMIT {int(sample)}"
            ).fetchall()
            found = _content_rule([row[0] for row in rows])
            if found:
                category, action = found
                origin = "conteúdo da coluna"
        result.append({"coluna": name, "tipo": dtype, "categoria": category, "origem": origin, "sugestao": action})
    return result


def personal_columns(names: list[str]) -> list[str]:
    """Colunas cujo nome indica dado pessoal. Nao le nenhum valor."""
    return [name for name in names if any(_rule_matches(label, pattern, _norm(name)) for label, pattern, _action in NAME_RULES)]


def apply_privacy(source: Source, decisions: dict[str, str], key: str) -> dict:
    """Materializa a tabela protegida. O original deixa de existir no motor."""
    schema = [row[0] for row in source.con.execute(f"DESCRIBE {VIEW_NAME}").fetchall()]
    unknown = set(decisions) - set(schema)
    invalid = set(decisions.values()) - ACTIONS
    if invalid:
        raise ValueError("Acao de privacidade invalida.")
    changed = {col: act for col, act in decisions.items() if col not in unknown and act != "manter"}
    summary = {"mascarar": 0, "pseudonimizar": 0, "remover": 0}
    for action in changed.values():
        summary[action] += 1
    if not changed:
        return summary
    if len([c for c in schema if changed.get(c) != "remover"]) == 0:
        raise ValueError("A analise precisa manter ao menos uma coluna.")

    safe_key = key.replace("'", "''")
    expressions = []
    for name in schema:
        quoted = '"' + name.replace('"', '""') + '"'
        action = changed.get(name)
        if action == "remover":
            continue
        if action == "mascarar":
            expressions.append(f"CASE WHEN {quoted} IS NULL THEN NULL ELSE '***' || right({quoted}::VARCHAR, 2) END AS {quoted}")
        elif action == "pseudonimizar":
            expressions.append(f"CASE WHEN {quoted} IS NULL THEN NULL ELSE 'ID-' || substr(sha256('{safe_key}' || ':' || {quoted}::VARCHAR), 1, 16) END AS {quoted}")
        else:
            expressions.append(quoted)
    con = source.con
    kind = con.execute(f"SELECT table_type FROM information_schema.tables WHERE table_name = '{VIEW_NAME}'").fetchone()[0]
    con.execute(f"CREATE TABLE _protegida AS SELECT {', '.join(expressions)} FROM {VIEW_NAME}")
    con.execute(f"DROP {'VIEW' if kind == 'VIEW' else 'TABLE'} {VIEW_NAME}")
    con.execute(f"ALTER TABLE _protegida RENAME TO {VIEW_NAME}")
    return summary
