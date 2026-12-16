"""Genera preguntas de evaluación a partir de las fichas de PostgreSQL.

Por cada ficha, Gemini crea hasta 2 preguntas con su respuesta esperada.
Como cada pregunta sale de una ficha concreta, ya sabemos qué ficha es la correcta.
"""
import argparse
import json
import os
import time
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

OUT = Path("evals/data/synthetic_questions.jsonl")
MODEL = "gemini-3.5-flash-lite"
PAUSE = 6  # segundos entre llamadas, para no pasar el límite gratuito

PROMPT = """Eres un técnico agrícola que prepara un examen sobre esta ficha de producto.
Escribe 2 preguntas que un técnico haría de verdad, en español:
- una de tipo "dosis": pregunta la dosis de ESTE producto, escribiendo su nombre completo
  ("{nombre}"), para un cultivo o modo de aplicación concreto.
  La respuesta esperada debe copiar la cifra exacta CON su unidad (por ejemplo "3-4 L/ha").
- una de tipo "necesidad": describe el problema del cultivo como lo contaría un técnico
  en el campo, usando lo más característico de ESTA ficha (su ingrediente o función
  principal), para que la respuesta no pueda ser cualquier otro producto del catálogo.
  PROHIBIDO en esta pregunta: el nombre del producto, el nombre de su línea o gama
  comercial (la primera palabra del nombre) y la fórmula NPK exacta. Pregunta
  "¿qué producto me recomiendas?", nunca "¿qué producto de la línea X?".
  En este tipo, deja expected_answer vacío.
Usa SOLO datos que aparezcan en la ficha. Si la ficha no tiene dosis, haz solo la de necesidad.

Devuelve una lista JSON de objetos con las claves: question, expected_answer, type.

FICHA:
{ficha}
"""


def load_fichas(limit):
    conn = psycopg.connect(
        host=os.getenv("PG_HOST"), port=os.getenv("PG_PORT"),
        dbname=os.getenv("PG_DB"), user=os.getenv("PG_USER"),
        password=os.getenv("PG_PASSWORD"),
    )
    with conn:
        rows = conn.execute(
            "SELECT url, nombre, ficha_md FROM fichas_productos ORDER BY nombre"
        ).fetchall()
    return rows[:limit] if limit else rows


def already_done():
    """URLs que ya tienen preguntas, para poder relanzar sin repetir."""
    if not OUT.exists():
        return set()
    with OUT.open(encoding="utf-8") as f:
        return {json.loads(line)["url"] for line in f}


def generate_with_retry(client, contents, tries=4):
    """Reintenta solo los 503 (modelo saturado), esperando cada vez más: 10, 20, 40 s.
    Un 429 (cuota agotada) no se reintenta: esperar no sirve."""
    for attempt in range(tries):
        try:
            return client.models.generate_content(
                model=MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json", temperature=0.3
                ),
            )
        except Exception as e:
            if "503" in str(e) and attempt < tries - 1:
                wait = 10 * 2 ** attempt
                print(f"    503, reintento en {wait} s")
                time.sleep(wait)
            else:
                raise


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="nº de fichas (0 = todas)")
    args = parser.parse_args()

    client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY"),
    http_options=types.HttpOptions(api_version="v1beta"),
    )
    done = already_done()
    fichas = [f for f in load_fichas(args.limit) if f[0] not in done]
    print(f"Fichas por procesar: {len(fichas)}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a", encoding="utf-8") as out:
        for i, (url, nombre, ficha_md) in enumerate(fichas, 1):
            try:
                resp = generate_with_retry(client, PROMPT.format(ficha=ficha_md, nombre=nombre))
                questions = json.loads(resp.text)
            except Exception as e:  # una ficha que falla no para el resto
                print(f"[{i}] ERROR en {nombre}: {e}")
                time.sleep(PAUSE)
                continue

            for q in questions:
                out.write(json.dumps({
                    "url": url,
                    "product": nombre,
                    "question": q["question"],
                    "expected_answer": nombre if q["type"] == "necesidad" else q["expected_answer"],
                    "type": q["type"],
                }, ensure_ascii=False) + "\n")
            print(f"[{i}/{len(fichas)}] {nombre}: {len(questions)} preguntas")
            time.sleep(PAUSE)


if __name__ == "__main__":
    main()