import os
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
os.environ.setdefault("HF_HUB_OFFLINE", "1")  # el modelo ya está descargado; no buscar en internet

import winsound
from collections import deque
import numpy as np
import sounddevice as sd
from faster_whisper import WhisperModel

stt = WhisperModel("small", device="cpu", compute_type="int8")
tts = None       # se crea solo si Jarvis va a hablar
detector = None  # se crea solo en modo --jarvis

VOLUMEN_VOZ = 0.01       # volumen mínimo para considerar que estás hablando
SEGUNDOS_SILENCIO = 2.0  # pausa necesaria para dar por terminada la frase
MAX_SEGUNDOS = 60        # duración máxima de una orden

ruido = deque(maxlen=60)  # volumen del ambiente en los últimos ~5 s (se mide mientras espera)

def _umbral():
    """Volumen a partir del cual se considera voz: se adapta al ruido del lugar."""
    if not ruido:
        return VOLUMEN_VOZ
    return max(VOLUMEN_VOZ, float(np.median(ruido)) * 3)

def _transcribir(audio):
    # vad_filter: salta los silencios (más rápido en frases largas y no inventa texto en las pausas)
    segmentos, _ = stt.transcribe(audio, language="es", vad_filter=True)
    return " ".join(s.text for s in segmentos).strip()

def escuchar():
    """Graba mientras hablas (Enter para empezar, Enter para terminar) y lo pasa a texto."""
    input("\n🎙️  Presiona Enter y habla...")
    trozos = []
    with sd.InputStream(samplerate=16000, channels=1, dtype="float32",
                        callback=lambda data, *_: trozos.append(data.copy())):
        input("🔴 Grabando... presiona Enter para terminar.")
    if not trozos:
        return ""
    return _transcribir(np.concatenate(trozos).flatten())

def esperar_jarvis(umbral=0.5):
    """Escucha en silencio hasta oír 'Hey Jarvis'."""
    global detector
    if detector is None:
        from openwakeword.model import Model
        detector = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
    detector.reset()
    print("\n💤 Di 'Hey Jarvis'...")
    with sd.InputStream(samplerate=16000, channels=1, dtype="int16", blocksize=1280) as mic:
        while True:
            bloque, _ = mic.read(1280)
            ruido.append(np.abs(bloque).max() / 32768)
            if detector.predict(bloque.flatten())["hey_jarvis"] > umbral:
                winsound.Beep(1000, 150)
                return

def escuchar_hasta_silencio(espera=5, aviso=True):
    """Graba desde ya hasta que hagas una pausa y lo pasa a texto.
    Si en `espera` segundos no dices nada, devuelve ""."""
    if aviso:
        print("🔴 Te escucho... (haz una pausa de 2 s al terminar)")
    umbral = _umbral()
    trozos, callado, hablo = [], 0, False
    with sd.InputStream(samplerate=16000, channels=1, dtype="float32", blocksize=1600) as mic:
        for _ in range(MAX_SEGUNDOS * 10):  # bloques de 0,1 s
            bloque, _ = mic.read(1600)
            trozos.append(bloque)
            if np.abs(bloque).max() > umbral:
                hablo, callado = True, 0
            else:
                callado += 1
            if hablo and callado >= SEGUNDOS_SILENCIO * 10:
                break
            if not hablo and callado >= espera * 10:
                break
    if not hablo:
        if aviso:
            maximo = float(np.abs(np.concatenate(trozos)).max())
            print(f"🔇 No te oí (volumen máximo {maximo:.3f}, necesito más de {umbral:.3f}).")
        return ""
    if len(trozos) >= MAX_SEGUNDOS * 10:
        print(f"⏱️  Llegué al máximo de {MAX_SEGUNDOS} s de grabación.")
    if len(trozos) > 50:  # más de 5 s: la transcripción tarda un poco más
        print("✍️  Transcribiendo...")
    return _transcribir(np.concatenate(trozos).flatten())

def hablar(texto):
    global tts
    if tts is None:
        import pyttsx3
        tts = pyttsx3.init()
    tts.say(texto)
    tts.runAndWait()
