import sys
sys.stdout.reconfigure(encoding="utf-8")  # emojis y tildes en cualquier consola (VS Code, cmd...)
sys.stderr.reconfigure(encoding="utf-8")

from nucleo.brain import pensar
from skills.recordatorios.scripts import recordatorios
from nucleo.saludos import saludo, responder_llamado

HABLAR = "--voz" in sys.argv                     # Jarvis responde en voz alta
JARVIS = "--jarvis" in sys.argv                  # se activa diciendo "Hey Jarvis"
OIR = HABLAR or JARVIS or "--oir" in sys.argv    # tú hablas, tu voz se pasa a texto
if OIR:
    from skills._voz.scripts.voz import escuchar, esperar_jarvis, escuchar_hasta_silencio, hablar

def oir():
    if JARVIS:
        esperar_jarvis()
        # ¿Dijiste algo justo después de "Hey Jarvis"? (ej: "¿estás despierto?")
        texto = escuchar_hasta_silencio(espera=2, aviso=False)
        if not texto:
            print(f"Jarvis: {saludo()}")
        else:
            llamado = responder_llamado(texto)
            if not llamado:
                return texto  # era una orden directa: "Hey Jarvis, abre Chrome"
            print(f"Tú: {texto}")
            print(f"Jarvis: {llamado}")
        return escuchar_hasta_silencio()
    return escuchar()

recordatorios.iniciar(lambda texto: print(f"\nJarvis: {texto}"))  # "⏰ Señor, le recuerdo…"
print("🤖 Jarvis listo. (di o escribe 'salir' para terminar, o Ctrl+C)")
if not OIR:
    print(f"\nJarvis: {saludo()}")
try:
    while True:
        texto = oir() if OIR else input("\nTú: ")
        if not texto:
            continue
        if OIR:
            print(f"Tú: {texto}")
        if texto.lower().strip(" .¡!﻿") == "salir":
            break
        if not OIR and (llamado := responder_llamado(texto)):
            print(f"Jarvis: {llamado}")  # "¿estás despierto?", "gracias"... respuesta al instante
            continue
        respuesta = pensar(texto)
        print(f"Jarvis: {respuesta}")
        if HABLAR:
            hablar(respuesta)
except (KeyboardInterrupt, EOFError):
    print("\n👋 Hasta luego.")
