"""Jarvis de escritorio: ventana de chat. Ábrelo con doble clic en el acceso directo
o con:  pythonw app.py"""
import os
import queue
import re
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox

CARPETA = Path(__file__).parent
os.chdir(CARPETA)  # igual que al ejecutarlo desde la terminal (rutas relativas, memoria...)

from nucleo import brain  # noqa: E402
from nucleo.saludos import responder_llamado  # noqa: E402
from skills import SKILLS  # noqa: E402
from skills.sistema.scripts import sistema  # noqa: E402

FONDO, PANEL, BORDE = "#0a0f1a", "#101827", "#1c2a40"
CIAN, TEXTO, TENUE, NARANJA = "#00d4ff", "#d6e6f5", "#5c7a99", "#ffb347"


class App:
    def __init__(self, root):
        self.root = root
        self.cola = queue.Queue()  # mensajes del hilo de Jarvis hacia la ventana
        self.ocupado = False
        self.estado_base, self.puntos = "", 0

        root.title("J.A.R.V.I.S.")
        root.geometry("780x660")
        root.minsize(480, 420)
        root.configure(bg=FONDO)
        if (CARPETA / "recursos" / "jarvis.ico").exists():
            root.iconbitmap(CARPETA / "recursos" / "jarvis.ico")

        cabecera = tk.Frame(root, bg=FONDO)
        cabecera.pack(fill="x", padx=18, pady=(14, 6))
        tk.Label(cabecera, text="J.A.R.V.I.S.", bg=FONDO, fg=CIAN,
                 font=("Segoe UI", 20, "bold")).pack(side="left")
        tk.Label(cabecera, text="  Just A Rather Very Intelligent System", bg=FONDO, fg=TENUE,
                 font=("Segoe UI", 10)).pack(side="left", pady=(8, 0))

        # La zona de escribir se reserva primero (abajo); el chat ocupa el espacio que sobre.
        abajo = tk.Frame(root, bg=FONDO)
        abajo.pack(side="bottom", fill="x", padx=18, pady=(0, 16))
        self.entrada = tk.Text(abajo, height=3, width=1, bg=PANEL, fg=TEXTO, font=("Segoe UI", 11),
                               relief="flat", wrap="word", padx=12, pady=8,
                               insertbackground=CIAN, highlightthickness=1,
                               highlightbackground=BORDE, highlightcolor=CIAN)
        self.entrada.pack(side="left", fill="x", expand=True)
        self.boton = tk.Button(abajo, text="Enviar", command=self.enviar, bg=CIAN, fg=FONDO,
                               activebackground="#5fe3ff", relief="flat", padx=18,
                               font=("Segoe UI", 10, "bold"), cursor="hand2")
        self.boton.pack(side="left", fill="y", padx=(10, 0))
        self.entrada.bind("<Return>", self._enter)

        self.estado = tk.Label(root, text="", bg=FONDO, fg=TENUE, font=("Segoe UI", 9), anchor="w")
        self.estado.pack(side="bottom", fill="x", padx=20, pady=(6, 2))

        marco = tk.Frame(root, bg=BORDE, padx=1, pady=1)
        marco.pack(fill="both", expand=True, padx=18)
        self.chat = tk.Text(marco, height=1, bg=PANEL, fg=TEXTO, wrap="word", font=("Segoe UI", 11),
                            relief="flat", padx=16, pady=12, spacing3=4, state="disabled",
                            cursor="arrow", insertbackground=TEXTO)
        barra = tk.Scrollbar(marco, command=self.chat.yview)
        self.chat.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.chat.pack(side="left", fill="both", expand=True)
        self.chat.tag_configure("jarvis", foreground=CIAN, font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("tu", foreground=NARANJA, font=("Segoe UI", 10, "bold"))
        self.chat.tag_configure("hora", foreground=TENUE, font=("Segoe UI", 9))
        self.chat.tag_configure("negrita", font=("Segoe UI", 11, "bold"))
        self.chat.tag_configure("cursiva", font=("Segoe UI", 11, "italic"))
        self.chat.tag_configure("error", foreground="#ff6b6b")
        self.chat.tag_configure("vacio", foreground=TENUE, justify="center", font=("Segoe UI", 11))

        # Al abrir: Jarvis espera a que usted hable primero
        self.chat.configure(state="normal")
        self.chat.insert("end", "\n\n\nEscriba abajo para hablar con Jarvis.", "vacio")
        self.chat.configure(state="disabled")
        self.vacio = True
        root.after(200, self.entrada.focus_force)

        # Jarvis pide permisos y avisa con ventanas en lugar de la consola
        sistema.confirmar_con = self._confirmar_desde_hilo
        brain.aviso = lambda m: self.cola.put(("aviso", m))

        self.cargando = True  # puede escribir mientras tanto; solo se muestra el estado
        threading.Thread(target=self._precalentar, daemon=True).start()
        from skills.recordatorios.scripts import recordatorios
        recordatorios.iniciar(lambda texto: self.cola.put(("respuesta", texto)))
        root.after(100, self._revisar_cola)
        root.after(500, self._animar)

    # ---------- chat ----------

    def escribir(self, quien, texto, error=False):
        self.chat.configure(state="normal")
        if self.vacio:  # quita el mensaje "Escriba abajo..." con el primer mensaje
            self.chat.delete("1.0", "end")
            self.vacio = False
        if self.chat.index("end-1c") != "1.0":
            self.chat.insert("end", "\n")
        self.chat.insert("end", quien, "jarvis" if quien == "Jarvis" else "tu")
        self.chat.insert("end", f"  {datetime.now():%H:%M}\n", "hora")
        for parte in re.split(r"(\*\*.+?\*\*|\*[^*\n]+?\*)", texto):  # **negrita** y *cursiva*
            if error:
                self.chat.insert("end", parte, "error")
            elif parte.startswith("**") and parte.endswith("**") and len(parte) > 4:
                self.chat.insert("end", parte[2:-2], "negrita")
            elif parte.startswith("*") and parte.endswith("*") and len(parte) > 2:
                self.chat.insert("end", parte[1:-1], "cursiva")
            else:
                self.chat.insert("end", parte)
        self.chat.insert("end", "\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _enter(self, evento):
        if evento.state & 0x1:  # Shift+Enter: salto de línea
            return None
        self.enviar()
        return "break"

    def enviar(self):
        texto = self.entrada.get("1.0", "end").strip()
        if not texto or self.ocupado:
            return
        self.entrada.delete("1.0", "end")
        self.escribir("Usted", texto)
        if texto.lower().strip(" .¡!") == "salir":
            self.root.destroy()
            return
        if llamado := responder_llamado(texto):  # "¿estás despierto?" → respuesta al instante
            self.escribir("Jarvis", llamado)
            return
        self.trabajando("Pensando")
        threading.Thread(target=self._pensar, args=(texto,), daemon=True).start()

    # ---------- trabajo en segundo plano ----------

    def _pensar(self, texto):
        try:
            self.cola.put(("respuesta", brain.pensar(texto)))
        except Exception as e:
            self.cola.put(("error", f"Algo falló, señor: {e}"))

    def _precalentar(self):
        try:
            brain.precalentar()
            self.cola.put(("listo", None))
        except Exception as e:
            self.cola.put(("error", f"No pude conectar con Ollama. ¿Está abierto? ({e})"))

    def _confirmar_desde_hilo(self, accion):
        """Lo llama una skill desde el hilo de Jarvis: pide a la ventana un Sí/No y espera."""
        listo, resultado = threading.Event(), {}
        self.cola.put(("confirmar", (accion, listo, resultado)))
        listo.wait()
        return resultado["ok"]

    def _revisar_cola(self):
        while not self.cola.empty():
            tipo, dato = self.cola.get()
            if tipo == "respuesta":
                self.escribir("Jarvis", dato)
                self.libre()
            elif tipo == "error":
                self.cargando = False
                self.escribir("Jarvis", dato, error=True)
                self.libre()
            elif tipo == "listo":
                self.cargando = False
                if not self.ocupado:
                    self.libre()
            elif tipo == "aviso":
                skill = re.search(r"skill: (\w+)", dato)
                herramienta = SKILLS.get(skill.group(1)) if skill else None
                self.estado_base = herramienta["aviso"] if herramienta else "Trabajando"
            elif tipo == "confirmar":
                accion, listo, resultado = dato
                resultado["ok"] = messagebox.askyesno(
                    "Jarvis solicita permiso", f"Jarvis quiere:\n\n{accion}\n\n¿Lo permite?",
                    parent=self.root)
                listo.set()
        self.root.after(100, self._revisar_cola)

    # ---------- estado ----------

    def trabajando(self, que):
        self.ocupado, self.estado_base = True, que
        self.boton.configure(state="disabled", bg=BORDE)

    def libre(self):
        self.ocupado, self.estado_base = False, ""
        self.boton.configure(state="normal", bg=CIAN)
        self.estado.configure(text="● En línea", fg=CIAN)
        self.entrada.focus_set()

    def _animar(self):
        if self.ocupado or self.cargando:
            self.puntos = (self.puntos + 1) % 4
            que = self.estado_base if self.ocupado else "Cargando sistemas"
            self.estado.configure(text=f"◌ {que}{'.' * self.puntos}", fg=TENUE)
        self.root.after(500, self._animar)


if __name__ == "__main__":
    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()
