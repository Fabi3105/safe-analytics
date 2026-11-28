"""Janela "Selecionar pasta" do proprio Windows, aberta pelo servidor local.

O navegador nao revela o caminho de uma pasta escolhida, por isso quem abre a janela e o
processo do Safe Analytics, que roda na mesma maquina. Usa so APIs do Windows (COM via ctypes):
nada e instalado e nada sai do computador.
"""

from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes

_LOCK = threading.Lock()

FOS_PICKFOLDERS = 0x20
FOS_FORCEFILESYSTEM = 0x40
FOS_PATHMUSTEXIST = 0x800
SIGDN_FILESYSPATH = 0x80058000
CANCELLED = 0x800704C7 - (1 << 32)
WS_EX_TOPMOST = 0x8
WS_EX_TOOLWINDOW = 0x80
WS_POPUP = 0x80000000


class _GUID(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]

    def __init__(self, text: str):
        import uuid
        raw = uuid.UUID(text).bytes_le
        super().__init__()
        ctypes.memmove(ctypes.byref(self), raw, 16)


CLSID_FILE_OPEN = "{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"
IID_FILE_OPEN = "{D57C7288-D4AD-4768-BE02-9D969532D960}"
IID_SHELL_ITEM = "{43826D1E-E718-42EE-BC55-A1E261C37BFE}"


def _method(pointer: ctypes.c_void_p, index: int, *argtypes):
    """Funcao `index` da tabela virtual de um objeto COM."""
    table = ctypes.cast(pointer, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    prototype = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)
    function = prototype(table[index])
    return lambda *args: function(pointer, *args)


def _release(pointer) -> None:
    if pointer:
        _method(pointer, 2)()


def available() -> bool:
    return sys.platform == "win32"


def choose_folder(initial: str | None = None, title: str = "Escolha a pasta de destino") -> str | None:
    """Abre a janela e devolve a pasta escolhida, ou None se o usuario cancelar."""
    if not available():
        raise RuntimeError("A janela de pastas só existe no Windows. Digite o caminho ou navegue pela lista.")
    if not _LOCK.acquire(blocking=False):
        raise RuntimeError("A janela de escolha de pasta já está aberta. Procure por ela na barra de tarefas.")
    try:
        result: dict = {}
        # COM precisa de uma thread propria em modo STA; a do servidor pode estar em outro modo.
        worker = threading.Thread(target=_run, args=(initial, title, result), daemon=True)
        worker.start()
        worker.join()
        if "erro" in result:
            raise RuntimeError(result["erro"])
        return result.get("pasta")
    finally:
        _LOCK.release()


def _run(initial: str | None, title: str, result: dict) -> None:
    ole32, shell32, user32 = ctypes.windll.ole32, ctypes.windll.shell32, ctypes.windll.user32
    ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
    dialog = ctypes.c_void_p()
    owner = None
    try:
        hr = ole32.CoCreateInstance(ctypes.byref(_GUID(CLSID_FILE_OPEN)), None, 1, ctypes.byref(_GUID(IID_FILE_OPEN)), ctypes.byref(dialog))
        if hr < 0:
            result["erro"] = "Não foi possível abrir a janela de pastas do Windows."
            return
        options = wintypes.DWORD()
        _method(dialog, 10, ctypes.POINTER(wintypes.DWORD))(ctypes.byref(options))
        _method(dialog, 9, wintypes.DWORD)(options.value | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST)
        _method(dialog, 17, wintypes.LPCWSTR)(title)
        _method(dialog, 18, wintypes.LPCWSTR)("Usar esta pasta")
        if initial:
            folder = ctypes.c_void_p()
            shell32.SHCreateItemFromParsingName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            if shell32.SHCreateItemFromParsingName(initial, None, ctypes.byref(_GUID(IID_SHELL_ITEM)), ctypes.byref(folder)) >= 0:
                _method(dialog, 12, ctypes.c_void_p)(folder)
                _release(folder)
        # Dona invisivel e sempre por cima: sem ela a janela pode abrir atras do navegador.
        user32.CreateWindowExW.restype = wintypes.HWND
        user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        width, height = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        owner = user32.CreateWindowExW(WS_EX_TOPMOST | WS_EX_TOOLWINDOW, "STATIC", "Safe Analytics", WS_POPUP, width // 2, height // 3, 0, 0, None, None, None, None)
        if owner:
            user32.SetForegroundWindow(owner)
        hr = _method(dialog, 3, wintypes.HWND)(owner)
        if hr == CANCELLED:
            return
        if hr < 0:
            result["erro"] = "A janela de pastas do Windows falhou. Digite o caminho ou navegue pela lista."
            return
        item = ctypes.c_void_p()
        if _method(dialog, 20, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(item)) < 0:
            return
        name = ctypes.c_wchar_p()
        try:
            if _method(item, 5, ctypes.c_uint, ctypes.POINTER(ctypes.c_wchar_p))(SIGDN_FILESYSPATH, ctypes.byref(name)) >= 0 and name.value:
                result["pasta"] = name.value
                ole32.CoTaskMemFree(name)
        finally:
            _release(item)
    except OSError:
        result["erro"] = "A janela de pastas do Windows falhou. Digite o caminho ou navegue pela lista."
    finally:
        _release(dialog)
        if owner:
            user32.DestroyWindow(owner)
        ole32.CoUninitialize()
