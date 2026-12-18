"""API local. Aceita apenas 127.0.0.1, com sessao de uso unico."""

from __future__ import annotations

import os
import secrets
import string
from pathlib import Path
from typing import Any, Callable

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response

from . import mapas, mensagens, progresso, seletor
from .connectors import SUPPORTED
from .correcoes import RuleError
from .databases import PosturaIndisponivel
from .service import Service
from .sqlguard import UnsafeSQL
from .vault import WrongPassword

COOKIE = "safe_analytics_sessao"
WEB_DIR = Path(__file__).parent / "web"
BACKGROUND = {"/api/presenca", "/api/estado"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _guard(call: Callable, *args, **kwargs):
    """Traduz erros sem repassar mensagens do motor, que podem citar dados."""
    try:
        return call(*args, **kwargs)
    except WrongPassword as error:
        raise HTTPException(401, str(error)) from error
    except PermissionError as error:
        raise HTTPException(403, str(error)) from error
    except KeyError as error:
        raise HTTPException(404, "Não encontrado.") from error
    except (UnsafeSQL, FileExistsError) as error:
        raise HTTPException(400, str(error)) from error
    except FileNotFoundError as error:
        raise HTTPException(400, "Arquivo não encontrado.") from error
    except RuleError as error:
        # Mensagens das regras de correcao: citam colunas e contagens, nunca valores.
        raise HTTPException(400, str(error)[:300]) from error
    except PosturaIndisponivel as error:
        # CHEGA INTEIRA, e de proposito: o texto desta classe e montado so da tabela `CANAL` e dos
        # rotulos do produto, nunca de dado nem de mensagem de motor, entao o motivo do corte de 90
        # caracteres logo abaixo nao se aplica a ela. MEDIDO: o motivo tem varias centenas de
        # caracteres e chegava ao analista como "Dados inválidos." -- o produto sabia e nao dizia.
        raise HTTPException(400, str(error)) from error
    except ValueError as error:
        message = str(error) if len(str(error)) < 90 and type(error) is ValueError else "Dados inválidos."
        raise HTTPException(400, message) from error
    except HTTPException:
        raise
    except Exception as error:
        raise HTTPException(500, f"Não foi possível concluir ({type(error).__name__}).") from error


def create_app(
    service: Service, login_token: str, port: int, on_exit: Callable[[], None] | None = None,
    on_presence: Callable[[], None] | None = None,
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    session = secrets.token_urlsafe(32)
    state: dict[str, Any] = {"token": login_token}
    hosts = {f"127.0.0.1:{port}", "testserver"}
    origins = {f"http://127.0.0.1:{port}", "http://testserver"}

    @app.middleware("http")
    async def security(request: Request, call_next):
        if request.headers.get("host") not in hosts:
            return JSONResponse({"detail": "Host não permitido."}, 403)
        if request.method not in SAFE_METHODS and request.headers.get("origin") not in origins:
            return JSONResponse({"detail": "Origem não permitida."}, 403)
        public = request.url.path == "/entrar"
        if not public and not secrets.compare_digest(request.cookies.get(COOKIE, ""), session):
            return JSONResponse({"detail": "Sessão inválida. Abra o programa pelo atalho."}, 401)
        # Pedidos automaticos de fundo nao contam como uso: o cofre fecha se o analista se afastar.
        if request.url.path not in BACKGROUND and not request.url.path.startswith(("/api/progresso/", "/assets/")) and not request.url.path.endswith("/versao"):
            service.touch()
        handle = progresso.begin(request.headers.get("x-progresso"))
        try:
            response = await call_next(request)
        finally:
            progresso.end(handle)
        response.headers["Content-Security-Policy"] = CSP
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.get("/entrar")
    def login(t: str = ""):
        token = state["token"]
        if not token or not secrets.compare_digest(t, token):
            raise HTTPException(403, "Link expirado.")
        state["token"] = None
        response = RedirectResponse("/", 303)
        response.set_cookie(COOKIE, session, httponly=True, samesite="strict", path="/")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/progresso/{token}")
    def progress(token: str):
        if not progresso.TOKEN.match(token):
            raise HTTPException(400, "Identificador inválido.")
        return progresso.read(token)

    @app.post("/api/analises/{analysis_id}/cruzamentos")
    def crossing(analysis_id: str, spec: dict = Body(embed=True)):
        return _guard(service.add_crossing, analysis_id, spec)

    @app.get("/api/malha")
    def mesh(nivel: str, ufs: str = ""):
        """Malha do IBGE embutida no pacote. Nada sai do computador."""
        states = {code for code in ufs.split(",") if code in mapas.UF_SIGLAS}
        if nivel not in ("uf", "municipio") or (nivel == "municipio" and not states):
            raise HTTPException(400, "Nível de mapa inválido.")
        return mapas.subset(nivel, states)

    @app.get("/api/estado")
    def status():
        return {"cofre_existe": service.has_vault(), "desbloqueado": service.vault is not None, "identificado": service.identified,
                "bloqueado_por_inatividade": service.locked_idle}

    @app.post("/api/bloquear")
    def lock():
        service.lock_vault("manual")
        return {"ok": True}

    @app.get("/api/identificacao")
    def identity():
        return _guard(service.identity)

    @app.put("/api/identificacao")
    def save_identity(dados: dict = Body(embed=True)):
        return _guard(service.save_identity, dados)

    @app.put("/api/analises/{analysis_id}/identificacao")
    def analysis_identity(analysis_id: str, dados: dict = Body(embed=True)):
        return _guard(service.update_analysis_identity, analysis_id, dados)

    @app.get("/api/cofre/backup")
    def backup_status():
        return _guard(service.backup_status)

    @app.post("/api/cofre/backup")
    def create_backup(pasta: str = Body(embed=True)):
        return _guard(service.create_backup, pasta)

    @app.get("/api/cofre/backups")
    def list_backups(pasta: str):
        return _guard(service.list_backups, pasta)

    @app.post("/api/cofre/restaurar")
    def restore_backup(caminho: str = Body(), senha: str = Body()):
        return _guard(service.restore_backup, caminho, senha)

    @app.post("/api/cofre/importar")
    def import_previous(pasta: str = Body(), senha: str = Body()):
        return _guard(service.import_previous, pasta, senha)

    @app.post("/api/desbloquear")
    def unlock(senha: str = Body(embed=True)):
        _guard(service.unlock, senha)
        return {"ok": True}

    @app.get("/api/bancos")
    def databases():
        return service.database_types()

    @app.get("/api/arquivos")
    def browse(caminho: str = "", extensoes: str = ""):
        _guard(service.require_vault)
        allowed = {e.lower() for e in extensoes.split(",") if e} or SUPPORTED
        if not caminho:
            if os.name == "nt":
                drives = [f"{letter}:\\" for letter in string.ascii_uppercase[2:] if os.path.exists(f"{letter}:\\")]
            else:
                drives = ["/"]
            return {"caminho": "", "pai": None, "itens": [{"nome": d, "caminho": d, "pasta": True} for d in drives]}
        folder = Path(caminho)
        if not folder.is_dir():
            raise HTTPException(400, "Pasta não encontrada.")
        items = []
        try:
            for entry in sorted(os.scandir(folder), key=lambda e: (not e.is_dir(follow_symlinks=False), e.name.lower())):
                if entry.name.startswith((".", "$")):
                    continue
                is_dir = entry.is_dir(follow_symlinks=False)
                if is_dir or Path(entry.name).suffix.lower() in allowed:
                    items.append({"nome": entry.name, "caminho": entry.path, "pasta": is_dir, "tamanho": None if is_dir else entry.stat().st_size})
        except PermissionError as error:
            raise HTTPException(403, "Sem permissão para esta pasta.") from error
        parent = str(folder.parent) if folder.parent != folder else ""
        return {"caminho": str(folder), "pai": parent, "itens": items[:1000]}

    @app.post("/api/tabelas")
    def tables(conexao: dict = Body(embed=True)):
        return _guard(service.tables, conexao)

    @app.post("/api/cruzamento/colunas")
    def join_columns(tabela: dict = Body(embed=True)):
        return _guard(service.join_columns, tabela)

    @app.post("/api/cruzamento/previa")
    def join_preview(tabelas: list[dict] = Body(), ligacoes: list[dict] = Body()):
        return _guard(service.join_preview, tabelas, ligacoes)

    @app.post("/api/cruzamento/nivel/previa")
    def level_preview(tabelas: list[dict] = Body(), nivel: dict = Body()):
        return _guard(service.level_preview, tabelas, nivel)

    @app.put("/api/analises/{analysis_id}/sigilo")
    def small_groups(analysis_id: str, minimo: int = Body(embed=True)):
        return _guard(service.set_small_groups, analysis_id, minimo)

    @app.post("/api/analises/{analysis_id}/dicionario")
    def apply_dictionary(analysis_id: str, caminho: str = Body(embed=True)):
        return _guard(service.apply_dictionary, analysis_id, caminho)

    @app.delete("/api/analises/{analysis_id}/dicionario")
    def clear_dictionary(analysis_id: str):
        return _guard(service.clear_dictionary, analysis_id)

    @app.post("/api/cruzamento/nivel/sugerir")
    def level_suggestion(tabelas: list[dict] = Body(embed=True)):
        return _guard(service.level_suggestion, tabelas)

    @app.get("/api/cruzamento/modelos")
    def crossing_templates():
        return _guard(service.crossing_templates)

    @app.post("/api/cruzamento/modelos")
    def save_crossing_template(nome: str = Body(), modo: str = Body(), tabelas: list[dict] = Body(), nivel: dict | None = Body(None), ligacoes: list[dict] | None = Body(None)):
        return _guard(service.save_crossing_template, nome, modo, tabelas, nivel, ligacoes)

    @app.get("/api/cruzamento/modelos/{template_id}")
    def crossing_template(template_id: str):
        return _guard(service.crossing_template, template_id)

    @app.delete("/api/cruzamento/modelos/{template_id}")
    def delete_crossing_template(template_id: str):
        _guard(service.delete_crossing_template, template_id)
        return {"ok": True}

    @app.post("/api/cruzamento/modelos/{template_id}/conferir")
    def check_template_files(template_id: str, tabelas: list[dict] = Body(embed=True)):
        return _guard(service.check_template_files, template_id, tabelas)

    @app.post("/api/cruzamento/sugerir")
    def join_suggestion(arquivos: list[str] = Body(embed=True)):
        return _guard(service.join_suggestion, arquivos)

    @app.put("/api/analises/{analysis_id}/papeis")
    def roles(analysis_id: str, papeis: dict = Body(embed=True)):
        return _guard(service.update_roles, analysis_id, papeis)

    @app.post("/api/analises/{analysis_id}/painel")
    def export_dashboard(analysis_id: str, formato: str = Body(), destino: str | None = Body(default=None), nome: str | None = Body(default=None),
                         confirmado: bool = Body(default=False), sobrescrever: bool = Body(default=False)):
        return _guard(service.export_dashboard, analysis_id, formato, destino, nome, confirmado, sobrescrever)

    @app.post("/api/previa")
    def preview(fonte: dict = Body(embed=True)):
        return _guard(service.preview_source, fonte)

    @app.get("/api/preferencias")
    def preferences():
        return _guard(service.preferences)

    @app.put("/api/preferencias")
    def save_preferences(preferencias: dict = Body(embed=True)):
        return _guard(service.save_preferences, preferencias)

    @app.post("/api/analises/{analysis_id}/atualizacao/conferir")
    def check_new_source(analysis_id: str, fonte: dict = Body(embed=True)):
        return _guard(service.check_new_source, analysis_id, fonte)

    @app.post("/api/analises/{analysis_id}/atualizacao")
    def guided_update(analysis_id: str, fonte: dict | None = Body(default=None), confirmado: bool = Body(default=False)):
        return _guard(service.guided_update, analysis_id, fonte, confirmado)

    @app.put("/api/analises/{analysis_id}/preparo")
    def preparation(analysis_id: str, preparo: dict = Body(), justificativa: str | None = Body(default=None)):
        return _guard(service.update_preparation, analysis_id, preparo, justificativa)

    @app.put("/api/analises/{analysis_id}/objetivo")
    def objective(analysis_id: str, objetivo: str = Body(embed=True)):
        return _guard(service.set_objective, analysis_id, objetivo)

    @app.put("/api/analises/{analysis_id}/periodo")
    def period(analysis_id: str, periodo: dict | None = Body(default=None), justificativa: str | None = Body(default=None)):
        return _guard(service.set_period, analysis_id, periodo, justificativa)

    @app.get("/api/analises/{analysis_id}/conferencia")
    def checklist(analysis_id: str):
        return _guard(service.checklist, analysis_id)

    @app.get("/api/analises/{analysis_id}/sql")
    def sql_bundle(analysis_id: str):
        return _guard(service.sql_bundle, analysis_id)

    @app.get("/api/analises/{analysis_id}/diferencas")
    def differences(analysis_id: str, versao: int | None = None):
        return _guard(service.differences, analysis_id, versao)

    @app.post("/api/analises/{analysis_id}/comparar")
    def compare(analysis_id: str, coluna: str = Body(), a: str = Body(), b: str = Body()):
        return _guard(service.compare_cuts, analysis_id, coluna, a, b)

    @app.put("/api/analises/{analysis_id}/metas")
    def targets(analysis_id: str, metas: dict = Body(embed=True)):
        return _guard(service.update_targets, analysis_id, metas)

    @app.put("/api/analises/{analysis_id}/termos")
    def terms(analysis_id: str, temas: list = Body(embed=True)):
        return _guard(service.update_terms, analysis_id, temas)

    @app.post("/api/analises/{analysis_id}/alertas/lidos")
    def read_alerts(analysis_id: str):
        return _guard(service.read_alerts, analysis_id)

    @app.put("/api/analises/{analysis_id}/rotulos")
    def labels(analysis_id: str, rotulos: dict[str, str] = Body(embed=True)):
        return _guard(service.update_labels, analysis_id, rotulos)

    @app.get("/api/analises/{analysis_id}/perguntas")
    def questions(analysis_id: str):
        return _guard(service.questions, analysis_id)

    @app.post("/api/analises/{analysis_id}/perguntas/interpretar")
    def interpret_question(analysis_id: str, texto: str = Body(embed=True)):
        return _guard(service.interpret_question, analysis_id, texto)

    @app.post("/api/analises/{analysis_id}/perguntas")
    def ask(analysis_id: str, spec: dict = Body(embed=True)):
        return _guard(service.ask, analysis_id, spec)

    @app.patch("/api/analises/{analysis_id}/perguntas/{question_id}")
    def update_question(analysis_id: str, question_id: str, no_relatorio: bool = Body(embed=True)):
        return _guard(service.update_question, analysis_id, question_id, no_relatorio)

    @app.delete("/api/analises/{analysis_id}/perguntas/{question_id}")
    def delete_question(analysis_id: str, question_id: str):
        _guard(service.delete_question, analysis_id, question_id)
        return {"ok": True}

    @app.get("/api/analises/{analysis_id}/perguntas/{question_id}/script")
    def question_script(analysis_id: str, question_id: str, formato: str = "python"):
        return _guard(service.question_script, analysis_id, question_id, formato)

    @app.post("/api/analises/{analysis_id}/perguntas/{question_id}/painel")
    def question_panel(analysis_id: str, question_id: str):
        return _guard(service.question_to_panel, analysis_id, question_id)

    @app.post("/api/amostra")
    def sample_size(parametros: dict = Body(embed=True)):
        from .amostra import calculator
        return _guard(calculator, parametros)

    @app.get("/api/presenca")
    async def presence():
        if on_presence:
            on_presence()
        return {"ok": True}

    @app.post("/api/privacidade")
    def privacy(fonte: dict = Body(embed=True)):
        return _guard(service.suggest_privacy, fonte)

    @app.get("/api/analises")
    def analyses():
        return _guard(service.list_analyses)

    @app.get("/api/idiomas")
    def languages():
        """Os idiomas que a criacao de analise aceita. DERIVADO dos catalogos em disco, nunca escrito.

        Lista escrita a mao aqui envelheceria calada: o dia em que `en-US` ficasse completo, a API
        continuaria recusando. `mensagens.IDIOMAS_DISPONIVEIS` sai dos arquivos de `catalogo/`, cuja
        lista de pendentes da superficie do resumo esta vazia. Sem rede: arquivo local.
        """
        return {"idiomas": list(mensagens.IDIOMAS_DISPONIVEIS), "padrao": mensagens.IDIOMA_PADRAO}

    @app.post("/api/analises")
    def create(nome: str = Body(), fonte: dict = Body(), decisoes: dict[str, str] = Body(), higienizacao: dict | None = Body(default=None),
               objetivo: str | None = Body(default=None), modelo: str | None = Body(default=None),
               idioma: str | None = Body(default=None)):
        if not service.identified:
            raise HTTPException(400, "Preencha a identificação antes de criar a análise.")
        return _guard(service.create, nome, fonte, decisoes, higienizacao, None, objetivo, modelo, idioma)

    @app.post("/api/analises/{analysis_id}/foco")
    def choose_focus(analysis_id: str, ids: list[str] = Body(embed=True)):
        return _guard(service.choose_focus, analysis_id, ids)

    @app.post("/api/analises/{analysis_id}/base")
    def export_base(analysis_id: str, formato: str = Body(), destino: str | None = Body(default=None), nome: str | None = Body(default=None),
                    confirmado: bool = Body(default=False), sobrescrever: bool = Body(default=False)):
        return _guard(service.export_base, analysis_id, formato, destino, nome, confirmado, sobrescrever)

    @app.post("/api/analises/{analysis_id}/destino")
    def destination(analysis_id: str, pasta: str = Body(), tipo: str = Body(), formato: str = Body(), nome: str | None = Body(default=None)):
        return _guard(service.destination_check, analysis_id, pasta, tipo, formato, nome)

    @app.get("/api/destino/padrao")
    def default_destination():
        return _guard(service.default_destination)

    @app.post("/api/pastas")
    def new_folder(pai: str = Body(), nome: str = Body()):
        return _guard(service.new_folder, pai, nome)

    @app.put("/api/analises/{analysis_id}/textos/{alvo}/{item_id}")
    def own_texts(analysis_id: str, alvo: str, item_id: str, campos: dict | None = Body(default=None, embed=True)):
        return _guard(service.update_texts, analysis_id, alvo, item_id, campos)

    @app.put("/api/analises/{analysis_id}/paineis/ordem")
    def panel_order(analysis_id: str, ids: list[str] = Body(embed=True)):
        return _guard(service.reorder_panels, analysis_id, ids)

    @app.put("/api/analises/{analysis_id}/correcoes")
    def corrections(analysis_id: str, regras: list[dict] = Body(), justificativa: str | None = Body(default=None)):
        return _guard(service.update_corrections, analysis_id, regras, justificativa)

    @app.post("/api/analises/{analysis_id}/registros")
    def browse(analysis_id: str, filtros: list[dict] | None = Body(default=None), ordem: dict | None = Body(default=None), pagina: int = Body(default=0)):
        return _guard(service.browse, analysis_id, filtros, ordem, pagina)

    @app.post("/api/analises/{analysis_id}/valores-coluna")
    def column_values(analysis_id: str, coluna: str = Body(), busca: str | None = Body(default=None)):
        return _guard(service.column_values, analysis_id, coluna, busca)

    @app.get("/api/analises/{analysis_id}/valores")
    def list_values(analysis_id: str, coluna: str):
        return _guard(service.list_values, analysis_id, coluna)

    @app.put("/api/analises/{analysis_id}/rotulos-valores")
    def value_labels(analysis_id: str, coluna: str = Body(), rotulos: dict = Body()):
        return _guard(service.update_value_labels, analysis_id, coluna, rotulos)

    @app.put("/api/analises/{analysis_id}/conclusoes/ocultas")
    def hide_conclusions(analysis_id: str, ocultas: list[str] = Body(), justificativa: str | None = Body(default=None)):
        return _guard(service.hide_conclusions, analysis_id, ocultas, justificativa)

    @app.post("/api/pastas/escolher")
    def pick_folder(inicial: str | None = Body(default=None, embed=True)):
        """Abre a janela de pastas do Windows. Devolve so o caminho escolhido, ou nada se cancelar."""
        try:
            return {"pasta": seletor.choose_folder(inicial or None)}
        except RuntimeError as error:
            raise HTTPException(400, str(error)) from error

    @app.patch("/api/analises/{analysis_id}/paineis/{panel_id}/visual")
    def panel_visual(analysis_id: str, panel_id: str, tipo: str = Body(), visual: dict = Body(default={})):
        return _guard(service.update_visual, analysis_id, panel_id, tipo, visual)

    @app.get("/api/analises/{analysis_id}")
    def detail(analysis_id: str):
        return _guard(service.get, analysis_id)

    @app.get("/api/analises/{analysis_id}/versao")
    def version(analysis_id: str):
        return _guard(service.version, analysis_id)

    @app.post("/api/analises/{analysis_id}/atualizar")
    def refresh(analysis_id: str, senha: str | None = Body(default=None, embed=True)):
        return _guard(service.refresh, analysis_id, senha)

    @app.post("/api/analises/{analysis_id}/filtrar")
    def filtered(analysis_id: str, filtros: dict[str, str] = Body(embed=True)):
        return _guard(service.filtered, analysis_id, filtros)

    @app.put("/api/analises/{analysis_id}/paineis")
    def panels(analysis_id: str, paineis: list[dict] = Body(), justificativa: str | None = Body(default=None)):
        return _guard(service.update_panels, analysis_id, paineis, justificativa)

    @app.delete("/api/analises/{analysis_id}")
    def remove(analysis_id: str):
        _guard(service.delete, analysis_id)
        return {"ok": True}

    @app.post("/api/analises/{analysis_id}/relatorio")
    def report(analysis_id: str, formato: str = Body(), destino: str | None = Body(default=None), nome: str | None = Body(default=None),
               confirmado: bool = Body(default=False), sobrescrever: bool = Body(default=False), resumo: bool = Body(default=False)):
        return _guard(service.build_report, analysis_id, formato, destino, nome, confirmado, sobrescrever, resumo)

    @app.get("/api/tema")
    def theme():
        return _guard(service.public_theme)

    @app.put("/api/tema")
    def save_theme(alteracoes: dict = Body(embed=True)):
        return _guard(service.save_theme, alteracoes)

    @app.get("/api/auditoria")
    def audit():
        return _guard(service.audit_overview)

    @app.get("/api/auditoria/{analysis_id}")
    def dossier(analysis_id: str):
        return {"dossie": _guard(service.get_dossier, analysis_id)}

    @app.post("/api/auditoria/{analysis_id}")
    def generate_dossier(analysis_id: str):
        return {"dossie": _guard(service.generate_dossier, analysis_id)}

    @app.put("/api/auditoria/{analysis_id}/revisao")
    def save_review(analysis_id: str, revisor: str = Body(), decisao: str = Body(), comentario: str = Body(default="")):
        return {"dossie": _guard(service.save_review, analysis_id, revisor, decisao, comentario)}

    @app.post("/api/auditoria/{analysis_id}/exportar")
    def export_dossier(analysis_id: str, formato: str = Body(), destino: str | None = Body(default=None), nome: str | None = Body(default=None),
                       confirmado: bool = Body(default=False), sobrescrever: bool = Body(default=False)):
        return _guard(service.export_dossier, analysis_id, formato, destino, nome, confirmado, sobrescrever)

    @app.post("/api/encerrar")
    def stop():
        service.shutdown()
        if on_exit:
            on_exit()
        return {"ok": True}

    @app.get("/{path:path}")
    def static(path: str):
        target = (WEB_DIR / path).resolve()
        if path and target.is_file() and target.is_relative_to(WEB_DIR.resolve()):
            return FileResponse(target)
        index = WEB_DIR / "index.html"
        if index.exists():
            return FileResponse(index)
        return Response("Interface não compilada.", media_type="text/plain", status_code=503)

    return app
