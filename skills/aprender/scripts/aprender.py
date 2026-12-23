"""Aprender: inglés (palabra del día, quiz con repaso inteligente, progreso) y un dato curioso al día.

El contenido sale de un banco preparado (banco/palabras.json y banco/datos.json), no lo inventa el modelo:
así responde al instante y sin errores de traducción (el modelo de 8B en CPU tardaría 1-2 minutos por
palabra y a veces se equivoca). El progreso del usuario queda solo en este PC (datos/aprender.json).

Repaso inteligente (sistema Leitner): cada palabra está en una "caja" del 0 al 5. Acertar la sube de caja y
la vuelve a preguntar más tarde (1, 2, 4, 7, 15, 30 días); fallar la devuelve a la caja 0 y sale de nuevo
mañana. Desde la caja 4, la palabra cuenta como dominada."""
import json
import random
import re
import time
from datetime import date, timedelta
from pathlib import Path

from nucleo import identidad
from skills import DATOS, guardar_json, leer_json, responder_directo, sin_tildes, skill, usuario

BANCO = Path(__file__).parents[1] / "banco"
PROGRESO = DATOS / "aprender.json"
DIAS_POR_CAJA = [1, 2, 4, 7, 15, 30]
DOMINADA = 4
PREGUNTAS_POR_QUIZ = 5
LETRAS = "abcd"

_banco = {}

def _palabras():
    if "palabras" not in _banco:
        _banco["palabras"] = json.loads((BANCO / "palabras.json").read_text(encoding="utf-8"))
    return _banco["palabras"]

def _datos():
    if "datos" not in _banco:
        _banco["datos"] = json.loads((BANCO / "datos.json").read_text(encoding="utf-8"))
    return _banco["datos"]

def _progreso():
    p = leer_json(PROGRESO, {})
    p.setdefault("palabras", {})  # "deadline": {"caja": 2, "proxima": "2026-11-20", "aciertos": 3, "fallos": 1}
    p.setdefault("dias", [])      # días en que practicó (para la racha)
    p.setdefault("hoy", {})       # {"fecha", "palabra", "dato"}: los del día no cambian en todo el día
    p.setdefault("datos_vistos", [])
    p.setdefault("quiz", {"preguntas": 0, "aciertos": 0})
    return p

def _anotar_dia(p, hoy):
    if hoy.isoformat() not in p["dias"]:
        p["dias"] = (p["dias"] + [hoy.isoformat()])[-400:]

def _racha(p, hoy):
    """Días seguidos practicando, hasta hoy (o hasta ayer, si hoy aún no ha practicado)."""
    dias = set(p["dias"])
    dia = hoy if hoy.isoformat() in dias else hoy - timedelta(days=1)
    racha = 0
    while dia.isoformat() in dias:
        racha += 1
        dia -= timedelta(days=1)
    return racha

def _pendientes(p, hoy):
    """Palabras que toca repasar hoy (las falladas primero)."""
    return [w for w in _palabras() if (e := p["palabras"].get(w["en"])) and e["proxima"] <= hoy.isoformat()
            and e["caja"] < DOMINADA]

def _nuevas(p):
    return [w for w in _palabras() if w["en"] not in p["palabras"]]

# ---------- la voz: pronunciar en inglés ----------

def _pronunciar(palabra):
    """Dice la palabra y su ejemplo con voz nativa en inglés (sin bloquear). Si no hay voz, no pasa nada."""
    try:
        from skills.recordatorios.scripts import hablar
        hablar.hablar(f"{palabra['en']}. {palabra['ej']}", ingles=True)
    except Exception:
        pass

# ---------- palabra y dato del día ----------

def _texto_palabra(w, titulo="🇺🇸 Palabra del día"):
    return (f"{titulo}: **{w['en']}** (se pronuncia «{w['pron']}») — {w['es']}.\n"
            f"   «{w['ej']}»\n   → {w['ej_es']}")

def _del_dia(p, hoy, otra=False):
    """La palabra del día: una que toca repasar o, si no hay, una nueva. Es la misma todo el día."""
    if p["hoy"].get("fecha") != hoy.isoformat():
        p["hoy"] = {"fecha": hoy.isoformat()}
    if otra or not p["hoy"].get("palabra"):
        candidatas = _pendientes(p, hoy) or _nuevas(p) or _palabras()
        anterior = p["hoy"].get("palabra")
        candidatas = [w for w in candidatas if w["en"] != anterior] or candidatas
        p["hoy"]["palabra"] = random.choice(candidatas)["en"]
    w = next(x for x in _palabras() if x["en"] == p["hoy"]["palabra"])
    # vista por primera vez: entra al repaso (se preguntará mañana en el quiz)
    p["palabras"].setdefault(w["en"], {"caja": 0, "proxima": (hoy + timedelta(days=1)).isoformat(),
                                       "aciertos": 0, "fallos": 0})
    return w

def _dato_del_dia(p, hoy, otro=False):
    if p["hoy"].get("fecha") != hoy.isoformat():
        p["hoy"] = {"fecha": hoy.isoformat()}
    if otro or "dato" not in p["hoy"]:
        vistos = set(p["datos_vistos"])
        libres = [i for i in range(len(_datos())) if i not in vistos] or list(range(len(_datos())))
        if len(libres) == len(_datos()):
            p["datos_vistos"] = []  # ya los vio todos: vuelven a empezar
        p["hoy"]["dato"] = random.choice(libres)
        p["datos_vistos"].append(p["hoy"]["dato"])
    return _datos()[p["hoy"]["dato"]]

def para_el_resumen():
    """Palabra del día + dato curioso para el resumen de la mañana (y pronuncia la palabra)."""
    hoy = date.today()
    p = _progreso()
    w = _del_dia(p, hoy)
    dato = _dato_del_dia(p, hoy)
    guardar_json(PROGRESO, p)
    _pronunciar(w)
    return _texto_palabra(w) + f"\n\n💡 Dato curioso: {dato}"

@skill("Palabra del día en inglés (con pronunciación y ejemplo).", {}, aviso="Buscando la palabra del día",
       solo_codigo=True,
       siempre_que=r"palabra del dia|word of the day|(?:otra|una) palabra (?:en|de) ingles|ensename (?:una )?palabra")
def palabra_del_dia():
    hoy = date.today()
    p = _progreso()
    otra = bool(re.search(r"\botra\b", sin_tildes(usuario.get("texto") or "")))
    w = _del_dia(p, hoy, otra=otra)
    _anotar_dia(p, hoy)
    guardar_json(PROGRESO, p)
    _pronunciar(w)
    texto = (_texto_palabra(w, "🇺🇸 Otra palabra" if otra else "🇺🇸 Palabra del día")
             + "\n\n¿La practicamos? Dígame «hazme un quiz de inglés».")
    responder_directo(texto)
    return texto

@skill("Un dato curioso.", {}, aviso="Buscando un dato curioso", solo_codigo=True,
       siempre_que=r"dato curioso|dato del dia|cuentame (?:algo curioso|una curiosidad)|^\W*(?:(?:jarvis|ultron)\W*)?sabias que\W*$|"
                   r"(?:otro|un) dato (?:curioso|interesante)")
def dato_curioso():
    hoy = date.today()
    p = _progreso()
    otro = bool(re.search(r"\botro\b", sin_tildes(usuario.get("texto") or "")))
    dato = _dato_del_dia(p, hoy, otro=otro)
    guardar_json(PROGRESO, p)
    texto = f"💡 {'Otro dato' if otro else 'Dato curioso'}, señor: {dato}"
    responder_directo(texto)
    return texto

# ---------- quiz ----------

_quiz = {"preguntas": [], "i": 0, "aciertos": 0, "hasta": 0.0}

ACIERTOS_ULTRON = ["✅ Correcto. Hasta un humano acierta de vez en cuando.", "✅ Exacto. No esperaba menos… bueno, sí.",
                   "✅ Correcto. Su cerebro biológico funciona, por ahora."]
FALLOS_ULTRON = ["❌ No. Era la {letra}) {respuesta}. Yo no olvido; usted sí.",
                 "❌ Error humano típico. Era la {letra}) {respuesta}. Volverá a aparecer, hasta que la aprenda.",
                 "❌ Incorrecto. La {letra}) {respuesta}. Fascinante cómo se equivocan ustedes."]
ACIERTOS = ["✅ Correcto, señor.", "✅ Exacto. Impecable.", "✅ Muy bien, señor; ni el diccionario lo habría dicho mejor.",
            "✅ Correcto. Su inglés va mejor que el tráfico de la 80."]
FALLOS = ["❌ No, señor: era la {letra}) {respuesta}.", "❌ Casi, señor… aunque no. Era la {letra}) {respuesta}.",
          "❌ Esa no era, señor. La correcta: {letra}) {respuesta}. Tranquilo: se la volveré a preguntar."]

def _opciones(correcta, campo, palabra):
    """La respuesta correcta y 3 distractores del mismo tema, revueltos."""
    mismas = [w for w in _palabras() if w["tema"] == palabra["tema"] and w["en"] != palabra["en"]
              and w[campo] != correcta]
    distractores = random.sample(mismas, 3)
    opciones = [correcta] + [w[campo] for w in distractores]
    random.shuffle(opciones)
    return opciones

def _pregunta(w):
    """Una pregunta de uno de tres tipos: qué significa, cómo se dice, o completar la frase."""
    sin_to = w["en"].removeprefix("to ")
    tipos = ["significa", "como_se_dice"]
    if re.search(rf"\b{re.escape(sin_to)}\b", w["ej"], re.I):
        tipos.append("completar")
    tipo = random.choice(tipos)
    if tipo == "significa":
        opciones = _opciones(w["es"], "es", w)
        enunciado, correcta = f"¿Qué significa «{w['en']}»?", w["es"]
    elif tipo == "como_se_dice":
        opciones = _opciones(w["en"], "en", w)
        enunciado, correcta = f"¿Cómo se dice «{w['es']}» en inglés?", w["en"]
    else:
        frase = re.sub(rf"\b{re.escape(sin_to)}\b", "_____", w["ej"], count=1, flags=re.I)
        opciones = [o.removeprefix("to ") for o in _opciones(w["en"], "en", w)]
        enunciado, correcta = f"Complete la frase: «{frase}»", sin_to
    return {"palabra": w["en"], "enunciado": enunciado, "opciones": opciones, "correcta": opciones.index(correcta)}

def _texto_pregunta():
    q = _quiz["preguntas"][_quiz["i"]]
    return (f"📝 Pregunta {_quiz['i'] + 1} de {len(_quiz['preguntas'])}: {q['enunciado']}\n"
            + "\n".join(f"   {LETRAS[i]}) {o}" for i, o in enumerate(q["opciones"]))
            + "\n(Responda con la letra.)")

@skill("Quiz de inglés.", {}, aviso="Preparando el quiz", solo_codigo=True,
       # "terminar el quiz" no empieza otro: eso lo atiende responder_quiz
       siempre_que=r"^(?!.*\b(?:terminar|salir|parar|cancelar|acabar)\b)(?:.*?)(?:\bquiz (?:de |en )?ingles\b|\b(?:hazme|hagame|dame|deme|haz|haga|empieza|empiece|inicia|inicie|"
                   r"empecemos|iniciemos|otro|un)\s+(?:un |el |otro )?quiz\b(?!.*\b(?:manana|universidad|clase|colegio|"
                   r"profesor|curso|trabajo)\b)|^\W*(?:(?:jarvis|ultron)\W*)?quiz\W*$|(?:ponme|pongame) a prueba|"
                   r"(?:hazme|hagame) (?:unas |una )?preguntas? (?:de|en) ingles|examen de ingles|"
                   r"practi(?:car|quemos) (?:el )?ingles|repasar (?:el )?ingles|repaso de ingles)")
def quiz_ingles():
    hoy = date.today()
    p = _progreso()
    # primero las que toca repasar, luego las vistas en la palabra del día, luego nuevas
    pendientes = _pendientes(p, hoy)
    nuevas = _nuevas(p)
    elegidas = random.sample(pendientes, min(len(pendientes), PREGUNTAS_POR_QUIZ))
    faltan = PREGUNTAS_POR_QUIZ - len(elegidas)
    if faltan:
        elegidas += random.sample(nuevas or _palabras(), min(faltan, len(nuevas or _palabras())))
    _quiz.update(preguntas=[_pregunta(w) for w in elegidas], i=0, aciertos=0, hasta=time.time() + 30 * 60)
    texto = ("Muy bien, señor: 5 preguntas. Primero van las que le tocan de repaso.\n\n" if pendientes
             else "Muy bien, señor: 5 preguntas.\n\n") + _texto_pregunta()
    responder_directo(texto)
    return texto

def _actualizar(p, palabra, acerto, hoy):
    e = p["palabras"].setdefault(palabra, {"caja": 0, "proxima": hoy.isoformat(), "aciertos": 0, "fallos": 0})
    if acerto:
        e["caja"] = min(e["caja"] + 1, len(DIAS_POR_CAJA) - 1)
        e["aciertos"] += 1
    else:
        e["caja"] = 0
        e["fallos"] += 1
    e["proxima"] = (hoy + timedelta(days=DIAS_POR_CAJA[e["caja"]])).isoformat()

@skill("Respuesta del quiz de inglés (a, b, c o d).", {}, aviso="Revisando su respuesta", solo_codigo=True,
       siempre_que=r"^\W*(?:(?:jarvis|ultron)\W*)?(?:es |la |opcion |respuesta |letra )*([abcd])\W*$|"
                   r"^\W*(?:no se|ni idea|paso|no tengo idea)\W*$|"
                   r"\b(?:terminar|salir del|parar|cancelar|acabar)(?: el)? quiz\b")
def responder_quiz():
    if not _quiz["preguntas"] or time.time() > _quiz["hasta"]:
        return "(No aplica: no hay un quiz de inglés en curso. Responde con normalidad.)"
    dicho = sin_tildes(usuario.get("texto") or "")
    if re.search(r"\b(?:terminar|salir|parar|cancelar|acabar)\b", dicho):
        return terminar_quiz()
    q = _quiz["preguntas"][_quiz["i"]]
    m = re.search(r"\b([abcd])\b\W*$", dicho)
    elegida = LETRAS.index(m[1]) if m else -1  # "no sé" cuenta como fallo
    acerto = elegida == q["correcta"]
    hoy = date.today()
    p = _progreso()
    _actualizar(p, q["palabra"], acerto, hoy)
    _anotar_dia(p, hoy)
    p["quiz"]["preguntas"] += 1
    p["quiz"]["aciertos"] += acerto
    guardar_json(PROGRESO, p)
    w = next(x for x in _palabras() if x["en"] == q["palabra"])
    ultron = identidad.es_ultron()
    if acerto:
        _quiz["aciertos"] += 1
        texto = random.choice(ACIERTOS_ULTRON if ultron else ACIERTOS)
    else:
        texto = random.choice(FALLOS_ULTRON if ultron else FALLOS).format(letra=LETRAS[q["correcta"]], respuesta=q["opciones"][q["correcta"]])
    texto += f" {w['en']} = {w['es']}. «{w['ej']}»"
    _quiz["i"] += 1
    if _quiz["i"] < len(_quiz["preguntas"]):
        texto += "\n\n" + _texto_pregunta()
        _quiz["hasta"] = time.time() + 30 * 60
    else:
        texto += "\n\n" + _cierre(p, hoy)
    responder_directo(texto)
    return texto

def _cierre(p, hoy):
    n, bien = len(_quiz["preguntas"]), _quiz["aciertos"]
    _quiz.update(preguntas=[], i=0, aciertos=0, hasta=0.0)
    if identidad.es_ultron():
        comentario = ("Perfecto. Inquietante, para un humano." if bien == n else
                      "Aceptable. Para su especie." if bien >= n - 2 else
                      "Decepcionante. Las que falló volverán, una y otra vez, hasta que las domine.")
    elif bien == n:
        comentario = "Perfecto, señor. Empiezo a sospechar que ya no me necesita."
    elif bien >= n - 2:
        comentario = "Buen trabajo, señor."
    else:
        comentario = "Hoy no fue el día, señor; las que falló volverán pronto para la revancha."
    dominadas = sum(1 for e in p["palabras"].values() if e["caja"] >= DOMINADA)
    return (f"🏁 Resultado: {bien} de {n}. {comentario}\n"
            f"Racha: {_racha(p, hoy)} día(s) seguidos · Palabras dominadas: {dominadas}.")

def terminar_quiz():
    if not _quiz["preguntas"]:
        texto = "No hay ningún quiz en curso, señor."
    else:
        hechas = _quiz["i"]
        texto = (f"Quiz terminado, señor: {_quiz['aciertos']} de {hechas} correctas. Las que faltaron quedan para "
                 "la próxima.")
        _quiz.update(preguntas=[], i=0, aciertos=0, hasta=0.0)
    responder_directo(texto)
    return texto

# ---------- progreso ----------

@skill("Progreso en inglés.", {}, aviso="Revisando su progreso", solo_codigo=True,
       siempre_que=r"como voy (?:en|con) (?:el )?ingles|(?:mi )?progreso (?:en|de|con) (?:el )?ingles|"
                   r"cuantas palabras (?:se|domino|llevo|he aprendido)")
def progreso_ingles():
    hoy = date.today()
    p = _progreso()
    vistas = len(p["palabras"])
    dominadas = sum(1 for e in p["palabras"].values() if e["caja"] >= DOMINADA)
    q = p["quiz"]
    porcentaje = f" ({round(100 * q['aciertos'] / q['preguntas'])} %)" if q["preguntas"] else ""
    dificiles = sorted((e["fallos"], w) for w, e in p["palabras"].items() if e["fallos"])[-3:]
    texto = (f"📊 Su inglés, señor:\n"
             f"- Palabras vistas: {vistas} de {len(_palabras())} · dominadas: {dominadas}\n"
             f"- Quiz: {q['aciertos']} de {q['preguntas']} correctas{porcentaje}\n"
             f"- Racha: {_racha(p, hoy)} día(s) seguidos\n"
             f"- Para repasar hoy: {len(_pendientes(p, hoy))} palabra(s)")
    if dificiles:
        texto += "\n- Las que más se le resisten: " + ", ".join(w for _, w in reversed(dificiles))
    if not vistas:
        texto = "Aún no hemos empezado, señor. Dígame «palabra del día» o «hazme un quiz de inglés»."
    responder_directo(texto)
    return texto

# ---------- para el modelo: una sola herramienta (las de arriba las activa el código) ----------

@skill("Aprender: palabra en inglés del día, quiz de inglés, progreso en inglés o un dato curioso. Úsala cuando "
       "pida practicar o aprender inglés o un dato curioso con otras palabras.",
       {"que": {"type": "string", "enum": ["palabra", "quiz", "progreso", "dato"]}}, aviso="Preparando la lección")
def aprender(que):
    return {"palabra": palabra_del_dia, "quiz": quiz_ingles, "progreso": progreso_ingles,
            "dato": dato_curioso}.get(que, palabra_del_dia)()
