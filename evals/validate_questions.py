"""Revisa automáticamente las preguntas sintéticas antes de usarlas.

- Dosis: la pregunta debe nombrar el producto (si no, nadie podría responderla) y las
  cifras de la respuesta esperada deben aparecer en su ficha ("3-4 L/ha" vale aunque la
  ficha diga "3-4 (Riego L/ha)").
- Necesidad: la pregunta no debe "chivar" el producto (su nombre o su línea comercial).

Escribe las válidas en evals/data/questions_clean.jsonl y muestra las descartadas.
"""
import json
import os
import re
from pathlib import Path

import psycopg
from dotenv import load_dotenv

load_dotenv()

SRC = Path("evals/data/synthetic_questions.jsonl")
OUT = Path("evals/data/questions_clean.jsonl")


def norm(s):
    """Minúsculas, guiones unificados, sin espacios ni punto final: '1,0 – 1,5 L/ha.' == '1,0-1,5l/ha'."""
    s = s.lower().replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", "", s).rstrip(".")


def load_fichas():
    conn = psycopg.connect(
        host=os.getenv("PG_HOST"), port=os.getenv("PG_PORT"),
        dbname=os.getenv("PG_DB"), user=os.getenv("PG_USER"),
        password=os.getenv("PG_PASSWORD"),
    )
    with conn:
        rows = conn.execute("SELECT url, ficha_md FROM fichas_productos").fetchall()
    return dict(rows)


def numbers(text):
    """Cifras de una dosis: '1,25-1,4 L/100L' -> ['1,25', '1,4'] (el 100 de la unidad no cuenta)."""
    head = re.split(r"[a-zA-Z/(]", text, maxsplit=1)[0]
    return re.findall(r"\d+(?:[.,]\d+)?", head)


def dose_in_sheet(expected, ficha):
    """True si las cifras esperadas aparecen seguidas en la ficha (con -, –, a o y entre ellas)."""
    nums = numbers(expected)
    if not nums:
        return False
    sep = r"\s*(?:-|–|—|a|y)\s*"
    pattern = r"(?<![\d,.])" + sep.join(re.escape(n) for n in nums) + r"(?![\d,])"
    return re.search(pattern, ficha) is not None


def names_product(question, product):
    """True si la pregunta nombra el producto (completo o sin la línea: 'Calcio-Boro')."""
    q, name = norm(question), norm(product)
    return name in q


def leaks_product(question, product):
    """True si la pregunta nombra el producto o su línea (primera palabra: 'Kelik', 'Solucat'...)."""
    q = question.lower()
    name = product.lower()
    line = re.split(r"[\s\-]", name)[0]
    return name in q or (len(line) > 3 and line in q)


def main():
    fichas = load_fichas()
    questions = [json.loads(l) for l in SRC.open(encoding="utf-8")]
    ok, bad = [], []
    for q in questions:
        ficha = fichas.get(q["url"], "")
        if q["type"] == "dosis":
            if not names_product(q["question"], q["product"]):
                valid, reason = False, "la pregunta no nombra el producto"
            else:
                valid = dose_in_sheet(q["expected_answer"], ficha)
                reason = "las cifras de la dosis no aparecen en la ficha"
        else:
            valid = not leaks_product(q["question"], q["product"])
            reason = "la pregunta nombra el producto o su línea"
        (ok if valid else bad).append((q, reason))

    with OUT.open("w", encoding="utf-8") as f:
        for q, _ in ok:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")

    for t in ("dosis", "necesidad"):
        total = sum(1 for q in questions if q["type"] == t)
        good = sum(1 for q, _ in ok if q["type"] == t)
        print(f"{t}: {good}/{total} válidas")
    print(f"\nDescartadas ({len(bad)}):")
    for q, reason in bad:
        print(f"- [{q['type']}] {q['product']}: {reason}\n    {q['question'][:110]}\n    esperado: {q['expected_answer']}")
    print(f"\nGuardadas en {OUT}")


if __name__ == "__main__":
    main()
