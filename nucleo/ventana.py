"""La ventana del HUD: pantalla completa ↔ mini (el chat pequeño, encima de todo, en la esquina).

Cuando el usuario se va a otra ventana (el error de Excel, un correo…), Jarvis se vuelve un chat pequeño
que queda a la vista, para hablarle sin salir de lo que está mirando. Con ⤢ vuelve a pantalla completa.

Por qué DevTools y no Windows: la pantalla completa de Edge no se deja achicar desde afuera (ni moverla,
ni F11 si la ventana no tiene el foco). Edge sí acepta la orden por su protocolo de DevTools, el mismo con
el que la skill de música maneja YouTube. El puerto lo elige Edge al azar (--remote-debugging-port=0), solo
escucha en este PC y Edge rechaza las conexiones que vienen de páginas web."""
import ctypes
import json
import threading
import urllib.request
from ctypes import wintypes

import psutil
import websocket

from nucleo import identidad

ANCHO, ALTO, MARGEN = 430, 640, 12  # tamaño del modo mini (en píxeles de Windows al 100 %)
TITULO = tuple(p["nombre"] for p in identidad.PERFILES.values())  # el título cambia en vivo con el asistente

class _Monitor(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("monitor", wintypes.RECT), ("trabajo", wintypes.RECT),
                ("flags", wintypes.DWORD)]

_user32 = ctypes.WinDLL("user32", use_last_error=True)
_user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_int, ctypes.c_uint]
_user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
_user32.MonitorFromWindow.restype = wintypes.HANDLE
_user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Monitor)]
_user32.GetDpiForWindow.argtypes = [wintypes.HWND]
_user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
_user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
ENCIMA, NORMAL = wintypes.HWND(-1), wintypes.HWND(-2)
SIN_MOVER = 0x0001 | 0x0002 | 0x0010  # NOSIZE | NOMOVE | NOACTIVATE

class Ventana:
    def __init__(self, perfil, puerto_web):
        self.perfil = perfil          # carpeta del perfil de Edge del HUD
        self.puerto_web = puerto_web  # el del servidor de Jarvis: así se reconoce la pestaña del HUD
        self.candado = threading.Lock()

    def preparar(self):
        """Antes de abrir Edge: borra el puerto de la vez anterior (si no, se leería uno viejo)."""
        (self.perfil / "DevToolsActivePort").unlink(missing_ok=True)

    def argumentos(self):
        return ["--remote-debugging-port=0"]

    # ---------- DevTools ----------
    def _cdp(self, *ordenes):
        """Envía órdenes (método, parámetros) a Edge; devuelve el resultado de la última."""
        puerto = (self.perfil / "DevToolsActivePort").read_text().split()[0]
        version = json.load(urllib.request.urlopen(f"http://127.0.0.1:{puerto}/json/version", timeout=3))
        ws = websocket.create_connection(version["webSocketDebuggerUrl"], suppress_origin=True, timeout=5)
        try:
            for i, (metodo, params) in enumerate(ordenes, 1):
                ws.send(json.dumps({"id": i, "method": metodo, "params": params}))
                while (r := json.loads(ws.recv())).get("id") != i:
                    pass
                if "error" in r:
                    raise RuntimeError(r["error"].get("message", "error de DevTools"))
            return r.get("result", {})
        finally:
            ws.close()

    def _id_ventana(self):
        destinos = self._cdp(("Target.getTargets", {}))["targetInfos"]
        hud = next(d for d in destinos if d["type"] == "page" and f":{self.puerto_web}/" in d["url"])
        return self._cdp(("Browser.getWindowForTarget", {"targetId": hud["targetId"]}))["windowId"]

    # ---------- Windows ----------
    def _hwnd(self):
        """La ventana del HUD (no la de la música ni una pestaña del usuario con el mismo título)."""
        import win32gui
        import win32process
        mios = {p.pid for p in psutil.process_iter(["name", "cmdline"])
                if (p.info["name"] or "").lower() == "msedge.exe"
                and str(self.perfil) in " ".join(p.info["cmdline"] or [])}
        hallada = []

        def ver(hwnd, _):
            if (win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd).startswith(TITULO)
                    and win32process.GetWindowThreadProcessId(hwnd)[1] in mios):
                hallada.append(hwnd)
        win32gui.EnumWindows(ver, None)
        return hallada[0] if hallada else None

    def _esquina(self, hwnd):
        """Dónde va el modo mini: abajo a la derecha del área de trabajo (sin tapar la barra de tareas)."""
        anterior = _user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))  # medidas reales de la pantalla
        try:
            info = _Monitor(cb=ctypes.sizeof(_Monitor))
            _user32.GetMonitorInfoW(_user32.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
            escala = (_user32.GetDpiForWindow(hwnd) or 96) / 96
        finally:
            _user32.SetThreadDpiAwarenessContext(anterior)
        t = info.trabajo  # Edge recibe las medidas sin escala (con zoom de Windows al 125 %, 1 = 1,25 píxeles)
        return {"left": int(t.right / escala) - ANCHO - MARGEN, "top": int(t.bottom / escala) - ALTO - MARGEN,
                "width": ANCHO, "height": ALTO}

    # ---------- lo que pide la pantalla ----------
    def achicar(self):
        with self.candado:
            hwnd, ventana = self._hwnd(), self._id_ventana()
            # primero salir de la pantalla completa; luego el tamaño (Edge no acepta las dos cosas juntas)
            self._cdp(("Browser.setWindowBounds", {"windowId": ventana, "bounds": {"windowState": "normal"}}),
                      ("Browser.setWindowBounds", {"windowId": ventana, "bounds": self._esquina(hwnd)}))
            if hwnd:
                _user32.SetWindowPos(hwnd, ENCIMA, 0, 0, 0, 0, SIN_MOVER)  # que no lo tape lo que está mirando

    def agrandar(self):
        with self.candado:
            if hwnd := self._hwnd():
                _user32.SetWindowPos(hwnd, NORMAL, 0, 0, 0, 0, SIN_MOVER)
            ventana = self._id_ventana()
            self._cdp(("Browser.setWindowBounds", {"windowId": ventana, "bounds": {"windowState": "fullscreen"}}))
