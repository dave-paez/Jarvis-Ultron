"""Trabajar en la ventana de otro programa (Teams, Outlook) sin sacar al usuario de Jarvis.

Teams no deja leer los chats sin pulsar sus botones, y al pulsarlos (aunque sea por accesibilidad) Windows
lo trae al frente. Entonces:
  1. mientras dura el trabajo, el HUD no se achica al modo mini (no fue el usuario quien cambió de ventana);
  2. al terminar, la ventana que estaba al frente (Jarvis) vuelve al frente.

Uso:   with segundo_plano.trabajando():   ...pulsar botones de Teams...
"""
import ctypes
import threading
import time
from contextlib import contextmanager

_user32 = ctypes.windll.user32
_candado = threading.Lock()
_activos = 0
_libre_desde = 0.0
MARGEN = 2.0  # segundos después de terminar en que tampoco se achica (el aviso de "perdió el foco" llega tarde)

def ocupado():
    """¿Jarvis está trabajando en otra ventana? (el HUD no debe pasar a modo mini por eso)."""
    with _candado:
        return _activos > 0 or time.time() < _libre_desde

def _al_frente(hwnd):
    """Pone la ventana al frente. Windows no deja que un programa en segundo plano le quite el foco a otro:
    se 'engancha' un instante al hilo de la ventana que lo tiene, que sí puede cederlo."""
    if not hwnd or not _user32.IsWindow(hwnd) or _user32.GetForegroundWindow() == hwnd:
        return
    actual = _user32.GetWindowThreadProcessId(_user32.GetForegroundWindow(), None)
    propio = ctypes.windll.kernel32.GetCurrentThreadId()
    enganchado = actual and actual != propio and _user32.AttachThreadInput(propio, actual, True)
    try:
        _user32.BringWindowToTop(hwnd)
        _user32.SetForegroundWindow(hwnd)
    finally:
        if enganchado:
            _user32.AttachThreadInput(propio, actual, False)

@contextmanager
def trabajando():
    global _activos, _libre_desde
    antes = _user32.GetForegroundWindow()
    with _candado:
        _activos += 1
    try:
        yield
    finally:
        try:
            _al_frente(antes)
        except Exception:
            pass  # devolver el foco es cortesía: si Windows no deja, el resultado igual sirve
        with _candado:
            _activos -= 1
            _libre_desde = time.time() + MARGEN
