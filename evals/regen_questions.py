"""Rehace las preguntas sintéticas que no pasan la validación.

- Necesidad que nombran el producto o su línea (chivan la respuesta).
- Dosis que no nombran el producto, o cuya cifra no aparece en la ficha.

Usa los mismos criterios que validate_questions.py. Si la pregunta nueva tampoco los
cumple, la pide una vez más; si sigue mal, la quita. Copia .bak antes de reescribir.
"""
import json
import os
import shutil
import time

from google import genai
from google.genai import types

from generate_questions import OUT, PAUSE, generate_with_retry, load_fichas
from validate_questions import dose_in_sheet, leaks_product, names_product

PROMPT_NECESIDAD = """Eres un técnico agrícola. Lee esta ficha y escribe UNA pregunta en español que haría
un técnico en el campo para encontrar este producto sin conocerlo: describe el problema del
cultivo o la función que necesita, con lo más característico de la ficha.
PROHIBIDO: el nombre del producto ("{nombre}"), el nombre de su línea o gama ("{linea}")
y la fórmula NPK exacta. Termina con "¿qué producto me recomiendas?" o similar.

Devuelve un objeto JSON con la clave: question.

FICHA:
{ficha}
"""

PROMPT_DOSIS = """Eres un técnico agrícola. Lee esta ficha y escribe UNA pregunta en español sobre la
dosis de "{nombre}" para un cultivo y un modo de aplicación concretos que aparezcan en la ficha.
La pregunta DEBE incluir el nombre completo "{nombre}".
En expected_answer copia la cifra exacta de la ficha con su unidad (por ejemplo "3-4 L/ha").

Devuelve un objeto JSON con las claves: question, expected_answer.

FICHA:
{ficha}
"""


def is_valid(q, ficha):
    if q["type"] == "necesidad":
        return not leaks_product(q["question"], q["product"])
    return names_product(q["question"], q["product"]) and dose_in_sheet(q["expected_answer"], ficha)


def main():
    fichas = {url: md for url, _, md in load_fichas(0)}
    rows = [json.loads(l) for l in OUT.open(encoding="utf-8")]
    malas = [i for i, q in enumerate(rows) if not is_valid(q, fichas.get(q["url"], ""))]
    print(f"Preguntas a rehacer: {len(malas)} "
          f"({sum(rows[i]['type'] == 'dosis' for i in malas)} de dosis, "
          f"{sum(rows[i]['type'] == 'necesidad' for i in malas)} de necesidad)")
    if not malas:
        return

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"),
                          http_options=types.HttpOptions(api_version="v1beta"))
    shutil.copy(OUT, OUT.with_suffix(".jsonl.bak"))

    quitar = set()
    for n, i in enumerate(malas, 1):
        q = rows[i]
        ficha = fichas.get(q["url"], "")
        prompt = PROMPT_DOSIS if q["type"] == "dosis" else PROMPT_NECESIDAD
        nueva = None
        for _ in range(2):
            try:
                resp = generate_with_retry(client, prompt.format(
                    nombre=q["product"], linea=q["product"].split()[0], ficha=ficha))
                data = json.loads(resp.text)
            except Exception as e:
                print(f"[{n}] ERROR en {q['product']}: {e}")
                break
            time.sleep(PAUSE)
            candidata = {**q, "question": data["question"]}
            if q["type"] == "dosis":
                candidata["expected_answer"] = data.get("expected_answer", "")
            if is_valid(candidata, ficha):
                nueva = candidata
                break
        if nueva:
            rows[i] = nueva
            print(f"[{n}/{len(malas)}] {q['type']} {q['product']}: rehecha")
        else:
            quitar.add(i)
            print(f"[{n}/{len(malas)}] {q['type']} {q['product']}: sigue sin cumplir, se quita")

    with OUT.open("w", encoding="utf-8") as f:
        for i, q in enumerate(rows):
            if i not in quitar:
                f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print(f"Listo. Quitadas: {len(quitar)}. Copia previa en {OUT.with_suffix('.jsonl.bak')}")


if __name__ == "__main__":
    main()
