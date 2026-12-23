"""La voz de Jarvis: voz neural de Álvaro (España) con un efecto "holográfico" de IA encima.
Con internet usa edge-tts (voz de Microsoft, gratis, no se instala nada pesado). Sin internet usa la
voz de Windows (Raúl). El efecto lo pone ffmpeg; si no está instalado, suena sin efecto.
Es una voz formal con efecto de sistema, no una imitación de ningún actor."""
import asyncio
import re
import shutil
import subprocess
import tempfile
import threading
import winsound
from pathlib import Path

from nucleo import identidad

VOZ = "es-ES-AlvaroNeural"
# Para pronunciar en inglés (skill aprender): nativa y sin efecto, que se entienda. Varias por si una falla:
# el 17/11 "Andrew" salía en la lista de voces pero el servicio no devolvía audio con ella.
VOCES_INGLES = ["en-US-GuyNeural", "en-US-BrianNeural", "en-US-AndrewNeural"]
VOZ_INGLES = VOCES_INGLES[0]
AJUSTES = {"rate": "-8%", "pitch": "-6Hz"}  # un poco más calmado y grave
EFECTO = ("highpass=f=130,equalizer=f=2800:t=q:w=1:g=4,"   # quita graves, da presencia
          "chorus=0.7:0.9:18|24:0.25|0.2:0.3|0.4:1.5|2,"    # leve coro: suena a sistema
          "aecho=0.8:0.6:16|33:0.25|0.14,volume=1.2")        # eco muy corto, como sala metálica
# ULTRON: más grave, más lento y más metálico (baja el tono del audio y le da un eco de sala grande)
AJUSTES_ULTRON = {"rate": "-10%", "pitch": "-20Hz"}
EFECTO_ULTRON = ("asetrate=24000*0.9,aresample=24000,atempo=1.111,highpass=f=70,"     # aún más grave
                 "chorus=0.6:0.9:25|35:0.4|0.3:0.25|0.4:1.2|1.8,"                       # voz de máquina
                 "aecho=0.8:0.7:25|50:0.4|0.25,volume=1.5")
_candado = threading.Lock()  # si suenan dos avisos a la vez, se dicen uno tras otro

def para_decir(texto):
    """Quita lo que no se lee en voz alta: emojis, paréntesis, viñetas."""
    texto = re.sub(r"[^\w\s.,;:¿?¡!áéíóúüñÁÉÍÓÚÜÑ/-]", " ", texto)
    return re.sub(r"\s+", " ", texto.replace("/", " de ")).strip()

def _neural(texto, destino, voz=VOZ):
    try:
        import truststore
        truststore.inject_into_ssl()  # red de la empresa
    except ImportError:
        pass
    import edge_tts
    if voz == VOZ:
        ajustes = AJUSTES_ULTRON if identidad.es_ultron() else AJUSTES
        asyncio.run(edge_tts.Communicate(texto, voz, **ajustes).save(str(destino)))
        return
    for i, opcion in enumerate(VOCES_INGLES):  # en inglés, un poco más despacio para aprender
        try:
            asyncio.run(edge_tts.Communicate(texto, opcion, rate="-10%").save(str(destino)))
            return
        except edge_tts.exceptions.NoAudioReceived:
            if i == len(VOCES_INGLES) - 1:
                raise

def _windows(texto, destino, idioma="es"):
    """Voz de Windows (sin internet): Raúl, o la primera que haya del idioma."""
    t = texto.replace("'", "''")
    tarea = ("$m = [System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and "
             "$_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }"
             " | Select -First 1;")
    ps = ("[Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType=WindowsRuntime] > $null;"
          "[Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType=WindowsRuntime] > $null;"
          "Add-Type -AssemblyName System.Runtime.WindowsRuntime;"
          "$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer;"
          "$v = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices;"
          f"$s.Voice = @($v | ? {{ $_.DisplayName -like '*Raul*' -and '{idioma}' -eq 'es' }}) + @($v | ? {{ $_.Language -like '{idioma}*' }}) | Select -First 1;"
          + tarea +
          f"$st = $m.MakeGenericMethod([Windows.Media.SpeechSynthesis.SpeechSynthesisStream]).Invoke($null, @($s.SynthesizeTextToStreamAsync('{t}'))).Result;"
          "$r = New-Object Windows.Storage.Streams.DataReader($st.GetInputStreamAt(0));"
          "$n = $m.MakeGenericMethod([UInt32]).Invoke($null, @($r.LoadAsync([uint32]$st.Size))).Result;"
          "$b = New-Object byte[] $n; $r.ReadBytes($b);"
          f"[IO.File]::WriteAllBytes('{destino}', $b)")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, timeout=60,
                   capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)

def _con_efecto(origen, destino, efecto=True):
    """Aplica el efecto (o solo convierte) y deja un .wav (lo que sabe reproducir Windows sin instalar nada)."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    filtro = ["-af", EFECTO_ULTRON if identidad.es_ultron() else EFECTO] if efecto else []
    subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(origen), *filtro, str(destino)],
                   check=True, timeout=60, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return True

def decir(texto, ingles=False):
    """Dice el texto en voz alta (bloquea hasta terminar). Si todo falla, no hace nada.
    ingles=True: voz nativa en inglés, sin el efecto de Jarvis (para aprender la pronunciación)."""
    texto = para_decir(texto if ingles else identidad.adaptar(texto))  # "señor" → "humano" con Ultron
    if not texto:
        return
    with _candado, tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as carpeta:
        carpeta = Path(carpeta)
        wav = carpeta / "voz.wav"
        try:
            _neural(texto, carpeta / "crudo.mp3", VOZ_INGLES if ingles else VOZ)
            if not _con_efecto(carpeta / "crudo.mp3", wav, efecto=not ingles):
                _windows(texto, wav, "en" if ingles else "es")  # winsound no lee mp3: sin ffmpeg, la de Windows
        except Exception:
            try:  # sin internet
                _windows(texto, carpeta / "crudo.wav", "en" if ingles else "es")
                if not _con_efecto(carpeta / "crudo.wav", wav, efecto=not ingles):
                    wav = carpeta / "crudo.wav"
            except Exception as e:
                print(f"Voz: no pude hablar ({e})")
                return
        winsound.PlaySound(str(wav), winsound.SND_FILENAME)

def hablar(texto, ingles=False):
    """Lo mismo que decir(), pero sin frenar a quien lo llama."""
    threading.Thread(target=decir, args=(texto, ingles), daemon=True).start()
