"""Prueba de micrófono: mide el ruido del lugar y el volumen de tu voz,
y te dice qué valor poner en VOLUMEN_VOZ (voz.py)."""
import sys
import numpy as np
import sounddevice as sd

sys.stdout.reconfigure(encoding="utf-8")

def grabar(segundos, barras=False):
    picos = []
    with sd.InputStream(samplerate=16000, channels=1, dtype="float32", blocksize=4000) as mic:
        for _ in range(segundos * 4):  # bloques de 0,25 s
            bloque, _ = mic.read(4000)
            pico = float(np.abs(bloque).max())
            picos.append(pico)
            if barras:
                print(f"  {pico:.3f} " + "█" * min(int(pico * 200), 60))
    return np.array(picos)

print(f"Micrófono: {sd.query_devices(kind='input')['name']}\n")
input("1) Quédate en SILENCIO y presiona Enter (mide 3 s de ruido)...")
ruido = np.median(grabar(3))
print(f"   Ruido del lugar: {ruido:.4f}\n")

input("2) Presiona Enter y HABLA normal durante 5 s (ej: 'abre la calculadora por favor')...")
voz = grabar(5, barras=True)
tu_voz = np.percentile(voz, 75)
print(f"\n   Tu voz (volumen típico): {tu_voz:.3f}")

sugerido = round(max(ruido * 3, min(tu_voz * 0.4, 0.03)), 3)
if tu_voz < ruido * 3:
    print("⚠️  Tu voz casi no se distingue del ruido. Sube el volumen del micrófono en Windows:")
    print("   Configuración > Sistema > Sonido > (tu micrófono) > Volumen de entrada.")
else:
    print(f"✅ Pon en skills/_voz/scripts/voz.py:  VOLUMEN_VOZ = {sugerido}")
