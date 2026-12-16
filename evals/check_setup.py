"""Comprueba que el entorno puede leer PostgreSQL y llamar a Gemini."""
import os

import psycopg
from dotenv import load_dotenv
from google import genai

load_dotenv()

# 1. PostgreSQL: cuántas fichas hay
conn = psycopg.connect(
    host=os.getenv("PG_HOST"),
    port=os.getenv("PG_PORT"),
    dbname=os.getenv("PG_DB"),
    user=os.getenv("PG_USER"),
    password=os.getenv("PG_PASSWORD"),
)
with conn:
    total = conn.execute("SELECT COUNT(*) FROM fichas_productos").fetchone()[0]
print(f"PostgreSQL OK: {total} fichas")

# 2. Gemini: una llamada mínima
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
resp = client.models.generate_content(
    model="gemini-2.5-flash-lite",
    contents="Responde solo con la palabra OK.",
)
print(f"Gemini OK: {resp.text.strip()}")