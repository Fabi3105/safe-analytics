"""Exporta o dossie de auditoria em PDF e Word, a partir de uma unica estrutura de conteudo."""

from __future__ import annotations

import base64
import io
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import formato
from . import mensagens
from .brand import BLUE, CYAN, NAME, NAVY, mark_png
from .identidade import CAMPO_DE_DIVERGENCIA, conta_como, frase_de_contagem, frase_de_divergencia, para_documento
from .databases import ROTULO_DE_POSTURA
from .rotulos_auditoria import DECISAO

ACTIONS = {"mascarar": "Mascarada", "pseudonimizar": "Pseudonimizada", "remover": "Removida"}


# ------------------------------------------------------------------------------------------------
# A PORTA DE TRAS DO TEXTO GRAVADO, e ela e obrigatoria.
#
# O dossie GRAVA o texto de cada criterio, item de checklist, achado, dimensao de aptidao, causa de
# divergencia e evento de trilha. Desde esta PR ele grava tambem o par `{chave, args}` ao lado, sob
# `mensagens`. Quem imprime renderiza DO IRMAO, no idioma da analise -- e cai no texto gravado quando
# nao ha irmao, que e o caso de todo dossie emitido antes desta versao.
#
# RENDERIZAR SO DO IRMAO FECHARIA A PORTA: o dossie e SELADO (`hash_do_dossie` cobre os bytes
# gravados), entao um dossie antigo nao pode ser reescrito para ganhar o irmao sem quebrar o selo da
# revisao que o auditor ja assinou. Gerar dossie novo e ato do auditor, nunca efeito de upgrade --
# e ate que ele o faca, o documento tem de continuar saindo com o portugues que esta no cofre.
#
# E O QUE NAO PASSA POR AQUI: campo de ENUM. Ele continua saindo por `identidade.para_documento`, que
# resolve pelo CODIGO e imprime o aviso quando o valor gravado nao e reconhecido. Rotear enum pelo
# irmao desfaria o passo 4 -- o irmao e texto, e o codigo e identidade.
# ------------------------------------------------------------------------------------------------
def _texto(item, campo: str, idioma: str):
    """O texto de um campo gravado: do irmao quando ele existe, do cofre quando nao existe."""
    if not isinstance(item, dict):
        return item
    spec = (item.get(mensagens.CAMPO_DO_IRMAO) or {}).get(campo)
    return item.get(campo) if spec is None else mensagens.render(spec, idioma)


def _textos(item, campo: str, idioma: str) -> list:
    """O mesmo, para campo gravado de LISTA (`ressalvas` de um achado, `motivos` de um parecer)."""
    if not isinstance(item, dict):
        return []
    specs = (item.get(mensagens.CAMPO_DO_IRMAO) or {}).get(campo)
    if specs is None:
        return item.get(campo) or []
    return [mensagens.render(spec, idioma) for spec in specs]


def assinatura(idioma: str = formato.IDIOMA_PADRAO) -> str:
    """A assinatura do rodape, pela chave `marca.assinatura` -- a mesma que o relatorio ja usa.

    Ate `d5180c8` o dossie imprimia a constante `brand.SIGNATURE`, congelada em portugues, enquanto o
    relatorio ja resolvia a mesma frase pela chave desde a PR D. Dois rodapes para a mesma assinatura
    e como o PDF do relatorio e o do dossie passam a discordar no passo em que um deles for traduzido.
    """
    return mensagens.t("marca.assinatura", idioma, dado_produto=NAME)


def num(value, digits: int = 2) -> str:
    if value is None:
        return "–"
    if isinstance(value, bool):
        return "Sim" if value else "Não"
    if isinstance(value, int):
        return formato.inteiro(value)
    return formato.numero(value, digits)


def p_value(value) -> str:
    if value is None:
        return "Não se aplica"
    return "< 0,001" if value < 0.001 else num(value, 3)


def _interval(item: dict) -> str:
    interval = item.get("intervalo")
    if not interval:
        return "Não se aplica"
    if interval.get("unidade", "").startswith(("participação", "proporç")) or interval.get("unidade") == "proporcao":
        return f"{num(interval['inferior'] * 100, 1)}% a {num(interval['superior'] * 100, 1)}% ({interval['unidade']})"
    return f"{num(interval['inferior'])} a {num(interval['superior'])} ({interval['unidade']})"


def _statistic(item: dict) -> str:
    stat = item.get("estatistica")
    if not stat:
        return "Não se aplica"
    extra = f", gl = {stat['gl']}" if stat.get("gl") is not None else ""
    return f"{stat['nome']} = {num(stat['valor'], 3)}{extra}"


def _cleaning_extras(cleaning: dict) -> str:
    """Correcoes da limpeza alem das basicas, so quando aconteceram."""
    parts = []
    if cleaning.get("acentos_corrigidos"):
        parts.append(f"{num(cleaning['acentos_corrigidos'])} valores com acentos quebrados corrigidos")
    if cleaning.get("grafias_unificadas"):
        parts.append(f"{num(cleaning['grafias_unificadas'])} valores com grafias diferentes unificados em {num(cleaning.get('grupos_de_grafias'))} grupos")
    if cleaning.get("datas_sentinela"):
        parts.append(f"{num(cleaning['datas_sentinela'])} datas-sentinela (como 01/01/1900) tratadas como ausentes")
    if cleaning.get("linhas_vazias_removidas"):
        parts.append(f"{num(cleaning['linhas_vazias_removidas'])} linhas totalmente vazias removidas")
    if cleaning.get("cabecalhos_repetidos_removidos"):
        parts.append(f"{num(cleaning['cabecalhos_repetidos_removidos'])} cabeçalhos repetidos no meio dos dados removidos")
    return (" Também: " + "; ".join(parts) + ".") if parts else ""


def blocks(dossier: dict, idioma: str = formato.IDIOMA_PADRAO) -> list[tuple]:
    """Conteudo em ordem de leitura do auditor: conclusao, base, resultados e como reproduzir."""
    opinion, scope, fit = dossier["parecer"], dossier["escopo"], dossier["aptidao"]
    out: list[tuple] = [("h1", "1. Síntese para o auditor")]
    # Todo campo de enum deste modulo sai por `para_documento`: o documento nao pode saber menos
    # que a tela. Valor gravado que nenhuma tabela reconhece e impresso COM o aviso, e nao limpo,
    # como se tivesse sido entendido.
    out.append(("verdict", para_documento(opinion, "situacao", idioma)))
    out.append(("bullets", _textos(opinion, "motivos", idioma)))
    out.append(("table", [["Indicador", "Resultado"],
                          ["Aptidão dos dados", f"{num(opinion['aptidao'], 1)} de 100 ({para_documento(fit, 'faixa', idioma)})"],
                          ["Achados com relevância alta ou moderada", f"{opinion['achados_relevantes']} de {opinion['achados_total']}"],
                          ["Painéis reproduzidos a partir da fonte", f"{opinion['reproduzidos']} de {opinion['paineis']}"],
                          ["Trilha de auditoria", "Íntegra" if opinion["trilha_integra"] else "Alterada"]], [9, 8]))
    # Lido por codigo, nunca pela chave em portugues: o dicionario `checklist` existe so como
    # formato gravado no cofre, e `checklist_codigo` e o irmao que o programa le.
    #
    # A frase sai por `frase_de_contagem`, que diz o TOTAL e imprime a chave da marca quando ela
    # existe. A versao anterior somava so as quatro chaves conhecidas e nao dava o total: num
    # checklist de 20 com um item nao reconhecido ela dizia 19, sem dizer 19 de que.
    out.append(("p", "Checklist: " + frase_de_contagem(
        opinion["checklist_codigo"], "checklist",
        {"conforme": "conformes", "atencao": "em atenção", "nao_conforme": "não conformes", "nao_aplicavel": "não aplicáveis"},
        len(dossier.get("checklist") or []))))
    # Divergencia entre o que esta GRAVADO no cofre e o que foi recalculado na leitura. Fica na
    # sintese, onde o auditor olha primeiro, porque e ela que diz que o numero mostrado nao e o que
    # foi assinado. Nomear so no dicionario seria o mesmo erro da frase do checklist.
    #
    # A FRASE E MONTADA EM `identidade`, campo por campo e com teto. A versao anterior interpolava
    # `str()` do dicionario lido do cofre -- `Gravado: {'ACHADO AUTORAL ...': 99, 'conforme': 1}` --,
    # em *repr* de Python e sem limite de tamanho: o escape fecha injecao, mas forma e tamanho do
    # que chega ao documento do cliente eram decididos pelo conteudo do cofre, nao por nos.
    for divergencia in dossier.get(CAMPO_DE_DIVERGENCIA) or []:
        out.append(("p", frase_de_divergencia(divergencia)))
    out.append(("p", "Esta síntese aplica critérios objetivos, descritos na seção 13. Ela apoia o julgamento do auditor e não substitui uma opinião de auditoria."))
    points = dossier.get("pontos", [])
    out.append(("h2", "Pontos de auditoria"))
    if points:
        out.append(("table", [["Sev.", "Ponto", "Evidência", "Risco", "Recomendação"]]
                           + [[para_documento(p, "severidade", idioma), _texto(p, "ponto", idioma), p["evidencia"],
                               _texto(p, "risco", idioma), _texto(p, "recomendacao", idioma)] for p in points], [1.2, 3.8, 4.4, 3.8, 3.8]))
    else:
        out.append(("p", "Nenhum ponto em aberto."))

    out.append(("h1", "2. Checklist do auditor"))
    out.append(("table", [["Área", "Pergunta", "Situação", "Evidência", "Seção"]]
                       + [[_texto(c, "area", idioma), _texto(c, "pergunta", idioma), para_documento(c, "checklist", idioma),
                           c["evidencia"], c["secao"]] for c in dossier.get("checklist", [])], [2, 5.2, 2, 6.6, 1.2]))

    out.append(("h1", "3. Escopo e relevância da análise"))
    period = scope.get("periodo")
    out.append(("p", f"A análise cobre {num(scope['linhas'])} registros e {scope['colunas']} colunas" +
                (f", de {period['inicio']} a {period['fim']} ({period['meses']} meses, pela coluna {period['coluna']})." if period else ", sem coluna de data para definir o período.")))
    out.append(("table", [["Critério", "Resultado", "Avaliação", "Por que importa"]]
                       + [[_texto(c, "criterio", idioma), _texto(c, "resultado", idioma), para_documento(c, "avaliacao", idioma),
                           _texto(c, "porque", idioma)] for c in dossier["criterios_analise"]], [3.6, 4.2, 2.2, 7]))

    out.append(("h1", "4. Linhagem e conciliação"))
    out.append(("h2", "Inventário das fontes"))
    inventory = [[s["fonte"], f["arquivo"], num(f["bytes"]), f["modificado_em"].replace("T", " "), (f["sha256"] or "não calculado")[:20] + "…"] for s in dossier["linhagem"] for f in s["arquivos"]]
    # O `tipo` da fonte (`Arquivos`, `Banco <tipo>`) nao entra no inventario acima -- ele sai na
    # linha de codigo da consulta, logo abaixo -- e por isso ele nao e lido aqui.
    if inventory:
        out.append(("table", [["Fonte", "Arquivo", "Bytes", "Modificado (UTC)", "SHA-256"]] + inventory[:60], [2.4, 5, 2, 3.2, 4.4]))
    for s in dossier["linhagem"]:
        if s.get("consulta"):
            out.append(("code", f"{_texto(s, 'tipo', idioma)}: {s['fonte']}", _texto(s, "consulta", idioma)))
        # O canal ate o banco entra no dossie em TODA conexao, verificada ou nao: a testemunha e a
        # particao, nao o sinalizador do caso ruim. Fonte de arquivo nao tem canal e nao imprime linha.
        canal = s.get("canal")
        if canal:
            out.append(("p", f"Canal até o banco: {ROTULO_DE_POSTURA[canal['postura']]}. Certificado do servidor conferido: "
                             + ("sim, contra a " + canal["ancora"] + "." if canal["verificado"] else "não.")
                             + (" " + canal["observacao"] if not canal["governado_pelo_produto"] else "")))
    rec = dossier["conciliacao"]
    out.append(("h2", "Conciliação entre a fonte e a base analisada"))
    out.append(("p", f"Origem: {num(rec['linhas_origem'])} linhas. Duplicatas removidas: {num(rec['duplicatas_removidas'])}."
                     + (f" Linhas totalmente vazias removidas: {num(rec['linhas_vazias_removidas'])}." if rec.get("linhas_vazias_removidas") else "")
                     + (f" Cabeçalhos repetidos no meio dos dados removidos: {num(rec['cabecalhos_repetidos_removidos'])}." if rec.get("cabecalhos_repetidos_removidos") else "")
                     + (f" Registros excluídos por regra de correção do analista: {num(rec['linhas_excluidas_correcao'])}." if rec.get("linhas_excluidas_correcao") else "")
                     + f" Base analisada: {num(rec['linhas_final'])} linhas. Diferença não explicada: {num(rec['linhas_diferenca'])}."
                     + (f" Linhas malformadas do arquivo, fora da leitura: {num(rec['linhas_defeituosas'])}." if rec.get("linhas_defeituosas") else "")))
    if rec["materialidade"] is not None:
        out.append(("p", f"Materialidade de referência: {num(rec['materialidade'])}, equivalente a {num(rec['materialidade_pct'] * 100, 1)}% do total de {rec['base_materialidade']}. O auditor deve substituí-la pelo critério do trabalho."))
    out.append(("table", [["Coluna", "Preench. origem", "Tratados", "Preench. final", "Soma origem", "Soma final", "Diferença", "Situação"]]
                       + [[r["coluna"], num(r["origem_preenchidos"]), num(r["anulados"]), num(r["final_preenchidos"]), num(r["soma_origem"]), num(r["soma_final"]), num(r["diferenca"]),
                           _texto(r, "status", idioma)] for r in rec["colunas"]], [3.6, 1.7, 1.3, 1.7, 2.5, 2.5, 1.6, 2.1]))

    out.append(("h1", "5. Aptidão e integridade dos dados"))
    out.append(("table", [["Dimensão", "Nota", "Leitura"]]
                       + [[_texto(d, "nome", idioma), num(d["nota"], 1), _texto(d, "leitura", idioma)] for d in fit["dimensoes"]], [4.2, 1.8, 11]))
    integ = dossier["integridade"]
    if integ["chaves"]:
        out.append(("h2", "Chaves"))
        out.append(("table", [["Coluna", "Preenchidos", "Distintos", "Repetidos", "Vazios", "Leitura"]] + [[k["coluna"], num(k["preenchidos"]), num(k["distintos"]), num(k["repetidos"]), num(k["vazios"]), k["leitura"]] for k in integ["chaves"]], [4.2, 2, 2, 1.8, 1.4, 5.6]))
    business = integ["duplicadas_negocio"]
    out.append(("h2", "Duplicatas"))
    exact = integ["duplicadas_exatas"]
    out.append(("p", ("Duplicatas exatas não calculadas em base grande." if exact is None else f"Duplicatas exatas: {num(exact)}.") + (f" Linhas iguais ignorando {', '.join(business['ignorando'])}: {num(business['linhas'])} ({num(business['taxa'] * 100, 2)}%)." if business else "")))
    if integ["orfaos"]:
        out.append(("h2", "Registros órfãos no cruzamento"))
        out.append(("table", [["Ligação", "Sem correspondência", "Taxa", "Chaves repetidas"]] + [[o["ligacao"], num(o["sem_correspondencia"]), f"{num(o['taxa'] * 100, 2)}%", num(o["chaves_repetidas"])] for o in integ["orfaos"]], [7, 4, 3, 3]))
    period_check = integ["periodo"]
    if period_check:
        out.append(("h2", "Completude temporal"))
        out.append(("p", f"{period_check['meses_esperados']} meses esperados em {period_check['coluna']}. Ausentes: {', '.join(period_check['meses_ausentes']) or 'nenhum'}. Queda acima de 50%: {', '.join(period_check['meses_com_queda']) or 'nenhum'}. Datas futuras: {num(period_check['datas_futuras'])}."))
    if integ["vazios"]:
        out.append(("h2", "Padrão dos valores vazios"))
        out.append(("table", [["Coluna", "Vazios", "Agrupado por", "Valor-p", "V de Cramér", "Leitura"]] + [[m["coluna"], f"{num(m['taxa_vazios'] * 100, 1)}%", m["agrupado_por"], p_value(m["p"]), num(m["v_cramer"], 3), m["leitura"]] for m in integ["vazios"]], [4, 1.5, 3.4, 1.7, 1.7, 4.7]))
    if integ["negativos"]:
        out.append(("h2", "Valores negativos"))
        out.append(("table", [["Coluna", "Negativos", "Taxa"]] + [[n["coluna"], num(n["negativos"]), f"{num(n['taxa'] * 100, 2)}%"] for n in integ["negativos"]], [9, 4, 4]))
    if integ["benford"]:
        out.append(("h2", "Lei de Benford (primeiro dígito)"))
        out.append(("table", [["Coluna", "n", "MAD", "Valor-p", "Leitura"]] + [[b["coluna"], num(b.get("n")), num(b.get("mad"), 4), p_value(b.get("p")), b["leitura"]] for b in integ["benford"]], [5, 2.4, 2, 2.2, 5.4]))
        out.append(("p", "Limites de Nigrini para o MAD. Um desvio é indício para investigar e não prova erro ou fraude."))

    out.append(("h1", "6. Tratamento aplicado"))
    cleaning = dossier["tratamento"]["higienizacao"]
    if cleaning:
        out.append(("p", f"Entraram {num(cleaning.get('linhas_entrada'))} linhas e saíram {num(cleaning.get('linhas_saida'))}. Foram ajustados {num(cleaning.get('valores_ajustados'))} valores, "
                         f"{num(cleaning.get('valores_anulados'))} foram tratados como ausentes, {num(cleaning.get('colunas_convertidas'))} colunas mudaram de tipo e {num(cleaning.get('duplicatas_removidas'))} duplicatas foram removidas."
                         + _cleaning_extras(cleaning)))
    prepared = (cleaning or {}).get("preparo") or {}
    if prepared.get("tipos") or prepared.get("duplicatas") or prepared.get("calculadas"):
        out.append(("h2", "Preparação do analista"))
        rows = [["Etapa", "Detalhe", "Resultado"]]
        rows += [["Tipo corrigido", f"{t['coluna']} → {t['tipo']}" + (f" ({t['formato']})" if t.get("formato") else ""), f"{num(t['convertidos'])} convertidos, {num(t['falhas'])} sem conversão"] for t in prepared.get("tipos") or []]
        dedup = prepared.get("duplicatas")
        if dedup:
            rows.append(["Duplicatas por regra", f"chave: {', '.join(dedup.get('chaves') or [])}; mantém o {dedup.get('manter', 'primeiro')}", f"{num(dedup['removidas'])} de {num(dedup['linhas_antes'])} retiradas"])
        rows += [["Coluna calculada", f"{c['nome']} = {c['formula']}", f"{num(c['vazios'])} vazios em {num(c['linhas'])}"] for c in prepared.get("calculadas") or []]
        out.append(("table", rows, [3.4, 8, 5.6]))
        out.append(("p", "Aplicada depois da proteção de dados pessoais e da higienização, nesta ordem: tipos, duplicatas e colunas calculadas. As justificativas estão em \"Decisões do analista\"."))
    corrections = (cleaning or {}).get("correcoes") or {}
    if corrections.get("regras"):
        out.append(("h2", "Correções do analista"))
        rows = [["Regra", "Situação", "Registros afetados"]]
        for rule in corrections["regras"]:
            state = "Inativa" if not rule["ativa"] else "Não aplicada" if rule.get("erro") else "Sem efeito" if not rule["afetados"] else "Aplicada"
            rows.append([rule["descricao"], state, num(rule["afetados"])])
        out.append(("table", rows, [10, 3, 4]))
        out.append(("p", f"Aplicadas por último, sobre a base já protegida, limpa e preparada, na ordem da lista: {num(corrections.get('valores_alterados', 0))} valores alterados e "
                         f"{num(corrections.get('linhas_excluidas', 0))} registros excluídos. As regras ficam no cofre com os valores; este dossiê mostra só o que cada uma faz e quantos registros alcançou. "
                         "Colunas corrigidas aparecem na conciliação como \"Explicado por correção\"."))
    joins = dossier["tratamento"]["cruzamento"]
    if joins:
        out.append(("h2", "Cruzamento de fontes"))
        out.append(("table", [["Ligação", "Encontraram", "Cobertura", "Chaves repetidas"]] + [[f"{j['esquerda']} → {j['direita']}", f"{num(j['com_correspondencia'])} de {num(j['linhas_esquerda'])}", f"{num(j['taxa'] * 100, 1)}%", num(j["chaves_repetidas_direita"])] for j in joins], [6, 5, 3, 3]))
    protection = dossier["tratamento"]["protecao"]
    if protection:
        out.append(("h2", "Proteção de dados pessoais"))
        out.append(("table", [["Coluna", "Tratamento"]] + [[p["coluna"], ACTIONS.get(p["acao"], p["acao"])] for p in protection], [10, 7]))
    changed = [c for c in dossier["tratamento"]["colunas"] if c.get("ajustados") or c.get("tipo_original") != c.get("tipo_final") or c.get("observacao")]
    if changed:
        out.append(("h2", "Colunas alteradas"))
        out.append(("table", [["Coluna", "Tipo original", "Tipo final", "Ajustados", "Observação"]] + [[c.get("final") or c["original"], c["tipo_original"] or "Calculada",c.get("tipo_final") or "Removida", num(c.get("ajustados", 0)), c.get("observacao") or "–"] for c in changed[:40]], [4.6, 2.4, 2.8, 1.8, 5.4]))

    out.append(("h1", "7. Relevância dos resultados"))
    findings = dossier["resultados"]
    out.append(("table", [["Achado", "Foco", "Valor-p aj.", "Efeito", "Relevância"]] + [[f["titulo"], "Sim" if f["escolhido"] else "Não", p_value(f["p_ajustado"]), f"{f['efeito']['banda']} ({num(f['efeito']['valor'], 3)})", para_documento(f, "relevancia", idioma)] for f in findings], [7.4, 1.2, 2.2, 3.6, 2.6]))
    for index, item in enumerate(findings, start=1):
        out.append(("finding", f"7.{index} {item['titulo']}", [
            ["Achado", item["achado"]], ["Relevância", f"{para_documento(item, 'relevancia', idioma)} · {item['sustentacao']}"],
            ["Hipótese", _texto(item, "hipotese", idioma)], ["Método", _texto(item, "metodo", idioma)],
            ["Observações", f"{num(item['n'])}" + (f" de {num(item['n_total'])}" if item["n_total"] > item["n"] else "")], ["Estatística", _statistic(item)],
            ["Valor-p", f"{p_value(item['p'])} (ajustado: {p_value(item['p_ajustado'])})"], ["Tamanho de efeito", f"{item['efeito']['nome']}: {num(item['efeito']['valor'], 3)} ({item['efeito']['banda']})"],
            ["Intervalo de 95%", _interval(item)], ["Leitura", _texto(item, "leitura", idioma)],
            ["Ressalvas", " ".join(_textos(item, "ressalvas", idioma))],
        ]))

    out.append(("h1", "8. Base estatística e robustez"))
    if dossier["descritivas"]:
        out.append(("table", [["Medida", "n", "Média (IC 95%)", "Mediana (Q1 a Q3)", "Desvio", "Assimetria", "Usar"]] + [[d["coluna"], num(d["n"]), f"{num(d['media'])} ({num(d['ic_inferior'])} a {num(d['ic_superior'])})", f"{num(d['mediana'])} ({num(d['q1'])} a {num(d['q3'])})", num(d["desvio"]), num(d["assimetria"]), d["medida_recomendada"]] for d in dossier["descritivas"]], [3.6, 1.6, 4, 3.6, 1.6, 1.4, 1.4]))
        out.append(("p", "Quando a assimetria passa de 1 em valor absoluto, a mediana representa melhor o valor típico do que a média."))
    else:
        out.append(("p", "A base não tem medidas numéricas."))
    if dossier["sensibilidade"]:
        out.append(("h2", "Sensibilidade a valores extremos"))
        out.append(("table", [["Medida", "Extremos", "Média", "Média sem extremos", "Variação", "Leitura"]] + [[s["coluna"], num(s["extremos"]), num(s["media"]), num(s["media_sem_extremos"]), f"{num(s['variacao'] * 100, 1)}%", s["leitura"]] for s in dossier["sensibilidade"]], [4.6, 1.8, 2.6, 3, 1.8, 3.2]))
    if dossier["robustez"]:
        out.append(("h2", "Replicação dos achados em duas metades"))
        out.append(("table", [["Achado", "Resultado", "Detalhe"]] + [[r["titulo"], "Estável" if r["estavel"] else "Instável", r["detalhe"]] for r in dossier["robustez"]], [8, 2, 7]))

    out.append(("h1", "9. Reprodutibilidade e consultas manuais"))
    if dossier["alteracoes_manuais"]:
        out.append(("h2", "Painéis criados ou alterados pelo analista"))
        out.append(("table", [["Painel", "Origem"]] + [[m["titulo"], m["origem"]] for m in dossier["alteracoes_manuais"]], [11, 6]))
    reproduction = dossier["reprodutibilidade"]
    out.append(("p", ("A fonte é a mesma da última atualização. " if reproduction["fonte_inalterada"] else "A fonte mudou desde a última atualização. ") + "Cada painel foi recalculado e comparado ao resultado registrado."))
    # Na coluna de situacao, painel com valor gravado nao reconhecido diz isso ao auditor em vez de
    # mostrar so o texto que veio do cofre como se tivesse sido entendido.
    out.append(("table", [["Painel", "Situação", "Linhas", "SHA-256"]]
                       + [[r["titulo"], para_documento(r, "reproducao", idioma),
                           num(r["linhas"]), (r["sha256"] or "–")[:16] + "…"] for r in reproduction["paineis"]], [8, 3, 1.6, 4.4]))
    # Cada divergencia explicada: causa provavel, tamanho da diferenca e como corrigir.
    #
    # `conta_como` em vez de subscrito nu, por dois motivos medidos: o subscrito estourava
    # `KeyError` e tirava do auditor a reexportacao do dossie, e painel cujo valor gravado nao foi
    # reconhecido conta como divergente -- o pior caso do enum --, entao o paragrafo continua
    # entrando em vez de o documento sair calado sobre um painel que ninguem sabe o que e.
    for r in reproduction["paineis"]:
        g = r.get("diagnostico")
        if conta_como(r, "reproducao", "divergente") and g:
            out.append(("p", f"{r['titulo']}: {_texto(g, 'causa', idioma).lower()}. {_texto(g, 'explicacao', idioma)} Linhas guardadas: {num(g['linhas_guardadas'])}; "
                             f"linhas agora: {num(g['linhas_agora'])}; linhas diferentes: {num(g['linhas_diferentes'])}. Como corrigir: {_texto(g, 'correcao', idioma)}"))
    out.append(("h2", "Consultas para reprodução"))
    for row in reproduction["paineis"]:
        out.append(("code", row["titulo"], row["sql"]))
    env = dossier["ambiente"]
    out.append(("p", f"Hash da fonte: {scope['fonte_hash']}. Ambiente: Safe Analytics {env['safe_analytics']}, Python {env['python']}, DuckDB {env['duckdb']}, SciPy {env['scipy']}, NumPy {env['numpy']}."))

    out.append(("h1", "10. Amostra para teste de detalhe"))
    sample = dossier["amostra"]
    if sample["disponivel"]:
        out.append(("p", f"{sample['metodo']} Rastreie cada registro de {sample['coluna_chave']} até o documento de origem e confira {sample['coluna_valor']}."))
        out.append(("table", [["Registro", "Valor", "Motivo", "Conferido", "Observação"]] + [[i["registro"], num(i["valor"]), i["motivo"], "", ""] for i in sample["itens"]], [4, 3, 4.2, 1.8, 4]))
    else:
        out.append(("p", sample["motivo"]))

    out.append(("h1", "11. Ressalvas e trilha"))
    out.append(("bullets", dossier["ressalvas"] or ["Nenhuma ressalva adicional."]))
    trail = dossier["trilha"]
    out.append(("p", f"Trilha {'íntegra' if trail['integra'] else 'ALTERADA'}, com {num(trail['eventos_totais'])} eventos no cofre. Os eventos desta análise estão abaixo."))
    out.append(("table", [["Quando (UTC)", "Evento", "Detalhe", "Hash"]]
                       + [[e["quando"][:19].replace("T", " "), _texto(e, "evento", idioma), _texto(e, "detalhe", idioma),
                           e["hash"][:12] + "…"] for e in trail["eventos"][-60:]], [3.4, 4.2, 6.8, 2.6]))

    out.append(("h1", "12. Revisão do auditor"))
    review = dossier.get("revisao")
    if review:
        out.append(("table", [["Campo", "Registro"], ["Revisor", review["revisor"]], ["Decisão", para_documento(review, "decisao", idioma)], ["Data (UTC)", review["registrado_em"][:19].replace("T", " ")], ["Comentário", review["comentario"] or "–"], ["Hash do dossiê revisado", review["dossie_sha256"]]], [5, 12]))
    else:
        # Ficha para assinar a mao: so exibicao, e as tres decisoes saem do mapa, para o documento
        # nao discordar do resto do programa se um rotulo for renomeado.
        opcoes = "   ".join(f"( ) {rotulo}" for rotulo in DECISAO.values())
        out.append(("table", [["Campo", "Registro"], ["Revisor", ""], ["Decisão", opcoes], ["Data", ""], ["Comentário", ""], ["Assinatura", ""]], [5, 12]))
    if dossier.get("sha256"):
        out.append(("p", f"Hash deste dossiê: {dossier['sha256']}"))

    out.append(("h1", "13. Critérios e glossário"))
    out.append(("table", [["Termo", "Definição"]] + [[g["termo"], g["definicao"]] for g in dossier["glossario"]], [4.4, 12.6]))
    return out


def build_audit_pdf(dossier: dict, output: Path, logo: str | None, footer: str,
                    idioma: str = formato.IDIOMA_PADRAO) -> Path:
    base = getSampleStyleSheet()
    navy = colors.HexColor(NAVY)
    title = ParagraphStyle("AT", parent=base["Title"], alignment=0, fontName="Helvetica-Bold", fontSize=24, leading=29, textColor=navy)
    h1 = ParagraphStyle("A1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15, spaceBefore=13, spaceAfter=7, textColor=colors.HexColor(BLUE))
    h2 = ParagraphStyle("A2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=10.5, spaceBefore=8, spaceAfter=4, textColor=navy)
    body = ParagraphStyle("AB", parent=base["BodyText"], fontName="Helvetica", fontSize=9.3, leading=13.4)
    cell = ParagraphStyle("AC", parent=body, fontSize=7.4, leading=9.3)
    mono = ParagraphStyle("AM", parent=body, fontName="Courier", fontSize=6.3, leading=8, wordWrap="CJK")
    verdict = ParagraphStyle("AV", parent=body, fontName="Helvetica-Bold", fontSize=14, leading=18, textColor=colors.white, backColor=navy, borderPadding=(8, 10, 8, 10), spaceBefore=6, spaceAfter=14)

    def grid(rows: list[list], widths: list[float], header: bool = True) -> Table:
        data = [[Paragraph(escape(str(value)), cell) for value in row] for row in rows]
        item = Table(data, colWidths=[w * cm for w in widths], repeatRows=1 if header else 0)
        style = [("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d9dde3")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9edf3")))
        else:
            style.append(("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f1f3f6")))
        item.setStyle(TableStyle(style))
        return item

    identity = dossier["identificacao"]
    story: list = [Spacer(1, 4.2 * cm), Paragraph("Dossiê de Auditoria", title), Paragraph(escape(identity["analise"]), h1)]
    credit = [f"Preparado para: {identity['empresa']}" if identity["empresa"] else "", "Analista: " + " · ".join(x for x in (identity["analista"], identity["cargo"], identity["contato"]) if x) if identity["analista"] else "",
              f"Dados de: {dossier['escopo']['dados_de'][:19].replace('T', ' ')} UTC · versão {dossier['versao_dados']}", f"Emitido em: {formato.data_hora(datetime.now(), idioma=idioma)}"]
    story += [Paragraph(escape(line), body) for line in credit if line] + [Spacer(1, 0.6 * cm)]
    first = True
    for block in blocks(dossier, idioma):
        kind = block[0]
        if kind == "h1":
            if not first and block[1].split(".")[0] in {"2", "7", "9", "13"}:
                story.append(PageBreak())
            first = False
            story.append(Paragraph(escape(block[1]), h1))
        elif kind == "h2":
            story.append(Paragraph(escape(block[1]), h2))
        elif kind == "p":
            story.append(Paragraph(escape(block[1]), body))
        elif kind == "verdict":
            story.append(Paragraph(escape(f"Situação da análise: {block[1]}"), verdict))
        elif kind == "bullets":
            story += [Paragraph("• " + escape(text), body) for text in block[1]]
        elif kind == "table":
            story += [grid(block[1], block[2]), Spacer(1, 0.25 * cm)]
        elif kind == "finding":
            story.append(KeepTogether([Paragraph(escape(block[1]), h2), grid(block[2], [3.4, 13.6], header=False), Spacer(1, 0.25 * cm)]))
        elif kind == "code":
            story.append(KeepTogether([Paragraph(escape(block[1]), ParagraphStyle("AK", parent=cell, fontName="Helvetica-Bold")), Paragraph(escape(block[2]), mono), Spacer(1, 0.14 * cm)]))

    def on_page(canvas, document):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#52514e"))
        canvas.drawImage(ImageReader(io.BytesIO(mark_png(128))), 2 * cm, 0.95 * cm, width=0.45 * cm, height=0.45 * cm, mask="auto")
        canvas.drawString(2.6 * cm, 1.1 * cm, assinatura(idioma))
        canvas.drawCentredString(A4[0] / 2, 1.1 * cm, footer or "Documento confidencial")
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Página {document.page}")
        canvas.restoreState()

    def on_cover(canvas, document):
        band = 4.6 * cm
        canvas.saveState()
        canvas.setFillColor(navy)
        canvas.rect(0, A4[1] - band, A4[0], band, stroke=0, fill=1)
        canvas.setFillColor(colors.HexColor(CYAN))
        canvas.rect(0, A4[1] - band - 0.09 * cm, A4[0], 0.09 * cm, stroke=0, fill=1)
        canvas.drawImage(ImageReader(io.BytesIO(mark_png(256, on_dark=True))), 2 * cm, A4[1] - 3.3 * cm, width=2 * cm, height=2 * cm, mask="auto")
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 20)
        canvas.drawString(4.3 * cm, A4[1] - 2.5 * cm, "Safe")
        offset = canvas.stringWidth("Safe ", "Helvetica-Bold", 20)
        canvas.setFont("Helvetica", 20)
        canvas.drawString(4.3 * cm + offset, A4[1] - 2.5 * cm, "Analytics")
        if logo:
            raw = base64.b64decode(logo)
            with Image.open(io.BytesIO(raw)) as picture:
                ratio = picture.height / picture.width
            height = min(2.2 * cm, 4.6 * cm * ratio)
            width = height / ratio
            x, y = A4[0] - 2 * cm - width, A4[1] - band / 2 - height / 2
            canvas.setFillColor(colors.white)
            canvas.roundRect(x - 0.25 * cm, y - 0.25 * cm, width + 0.5 * cm, height + 0.5 * cm, 4, stroke=0, fill=1)
            canvas.drawImage(ImageReader(io.BytesIO(raw)), x, y, width=width, height=height, mask="auto")
        canvas.restoreState()
        on_page(canvas, document)

    SimpleDocTemplate(str(output), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.9 * cm,
                      title=f"Dossiê de Auditoria: {identity['analise']}", author=identity["analista"]).build(story, onFirstPage=on_cover, onLaterPages=on_page)
    return output


def build_audit_docx(dossier: dict, output: Path, logo: str | None, footer: str,
                     idioma: str = formato.IDIOMA_PADRAO) -> Path:
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(10)
    for style, size, color in (("Title", 26, NAVY), ("Heading 1", 15, BLUE), ("Heading 2", 11.5, NAVY)):
        document.styles[style].font.name = "Calibri"
        document.styles[style].font.size = Pt(size)
        document.styles[style].font.color.rgb = RGBColor.from_string(color[1:].upper())

    def table(rows: list[list]) -> None:
        item = document.add_table(rows=len(rows), cols=len(rows[0]))
        item.style = "Table Grid"
        for r_index, row in enumerate(rows):
            for c_index, value in enumerate(row):
                target = item.cell(r_index, c_index)
                target.text = str(value)
                for paragraph in target.paragraphs:
                    for run in paragraph.runs:
                        run.font.size = Pt(8)
                        run.font.bold = r_index == 0

    masthead = document.add_table(rows=1, cols=2)
    run = masthead.cell(0, 0).paragraphs[0].add_run()
    run.add_picture(io.BytesIO(mark_png(256)), height=Cm(1.5))
    name = masthead.cell(0, 0).paragraphs[0].add_run("  Safe Analytics")
    name.font.size, name.font.bold, name.font.color.rgb = Pt(18), True, RGBColor.from_string(NAVY[1:].upper())
    if logo:
        client = masthead.cell(0, 1).paragraphs[0]
        client.alignment = 2
        client.add_run().add_picture(io.BytesIO(base64.b64decode(logo)), height=Cm(1.8))
    identity = dossier["identificacao"]
    document.add_heading("Dossiê de Auditoria", 0)
    document.add_heading(identity["analise"], 1)
    for line in (f"Preparado para: {identity['empresa']}" if identity["empresa"] else "", f"Analista: {identity['analista']}" if identity["analista"] else "", f"Emitido em: {formato.data_hora(datetime.now(), idioma=idioma)}"):
        if line:
            document.add_paragraph(line)
    for block in blocks(dossier, idioma):
        kind = block[0]
        if kind == "h1":
            document.add_heading(block[1], 1)
        elif kind == "h2":
            document.add_heading(block[1], 2)
        elif kind == "p":
            document.add_paragraph(block[1])
        elif kind == "verdict":
            paragraph = document.add_paragraph()
            verdict = paragraph.add_run(f"Situação da análise: {block[1]}")
            verdict.bold, verdict.font.size = True, Pt(14)
        elif kind == "bullets":
            for text in block[1]:
                document.add_paragraph(text, style="List Bullet")
        elif kind == "table":
            table(block[1])
            document.add_paragraph()
        elif kind == "finding":
            document.add_heading(block[1], 2)
            table(block[2])
            document.add_paragraph()
        elif kind == "code":
            label = document.add_paragraph().add_run(block[1])
            label.bold, label.font.size = True, Pt(8.5)
            code = document.add_paragraph().add_run(block[2])
            code.font.name, code.font.size = "Consolas", Pt(7.5)
    paragraph = section.footer.paragraphs[0]
    paragraph.add_run().add_picture(io.BytesIO(mark_png(128)), height=Cm(0.45))
    text = paragraph.add_run(f"  {assinatura(idioma)}  ·  {footer or 'Documento confidencial'}")
    text.font.size = Pt(8)
    document.core_properties.title = f"Dossiê de Auditoria: {identity['analise']}"
    document.core_properties.author = identity["analista"]
    document.save(output)
    return output
