"""Tests del nodo 'Controlar salida' del asistente.

No copia la lógica: saca el JavaScript real del flujo exportado de n8n
y lo ejecuta con Node, así el test siempre prueba la versión publicada.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

WORKFLOW = Path(__file__).parent.parent / "workflows" / "10-asistente-catalogo.json"
NODE_NAME = "Controlar salida"
AVISO = "Revisa la ficha citada antes de trasladar esta dosis."

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js no instalado")


def load_node_code():
    workflow = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    for node in workflow["nodes"]:
        if node["name"] == NODE_NAME:
            return node["parameters"]["jsCode"]
    raise ValueError(f"No se encuentra el nodo {NODE_NAME}")


def run_guard(agent_output):
    """Ejecuta el código del nodo con la respuesta del agente y devuelve su salida."""
    script = (
        f"const $json = {json.dumps({'output': agent_output})};\n"
        f"const result = (() => {{\n{load_node_code()}\n}})();\n"
        "console.log(JSON.stringify(result.json));"
    )
    proc = subprocess.run(
        ["node", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True
    )
    return json.loads(proc.stdout)


def test_dosis_con_fuente_sin_aviso_anade_aviso():
    r = run_guard("Dosis foliar: 250-500 cc/100L.\nFuente: Aminopro")
    assert r["control"] == "aviso_añadido"
    assert r["output"].endswith(AVISO)


def test_dosis_sin_fuente_se_bloquea():
    r = run_guard("Aplica 3-4 L/ha en hortícolas.")
    assert r["control"] == "dosis_sin_cita"
    assert "3-4 L/ha" not in r["output"]


def test_dosis_con_fuente_y_aviso_no_cambia():
    texto = f"Dosis: 1,5 – 3,0 Kg/ha.\nFuente: Foliar Vegefol 20-20-20\n{AVISO}"
    r = run_guard(texto)
    assert r["control"] == "ok"
    assert r["output"] == texto


def test_producto_inexistente_usa_frase_fija():
    r = run_guard("El producto Agrimax Pro no existe en las fichas que tengo.")
    assert r["control"] == "producto_inexistente"
    assert r["output"].startswith("Ese producto no está en nuestro catálogo")


def test_frase_fija_ya_correcta_no_se_toca():
    texto = "Ese producto no está en nuestro catálogo."
    assert run_guard(texto)["control"] == "ok"


def test_respuesta_sin_dosis_no_cambia():
    texto = "Para la carencia de magnesio puedes usar Micronut Magnesio o Chelan Magnesio."
    r = run_guard(texto)
    assert r["control"] == "ok"
    assert r["output"] == texto

@pytest.mark.parametrize("dosis", [
    "200 g/hl",
    "2 kg/ha",
    "100-200 cc/hl",
    "0,5 – 1 L/ha",
    "1,25-1,4 L/100L",
])
def test_formatos_de_dosis_sin_fuente_se_bloquean(dosis):
    r = run_guard(f"Aplica {dosis} en frutales.")
    assert r["control"] == "dosis_sin_cita", f"No detecta la dosis '{dosis}'"


def test_fuente_en_minusculas_cuenta_como_cita():
    r = run_guard(f"Dosis: 3-4 L/ha.\nfuente: Aminopro\n{AVISO}")
    assert r["control"] == "ok"


def test_dosis_escrita_con_palabras_sin_fuente_se_bloquea():
    r = run_guard("Aplica entre 3 y 4 litros por hectárea en hortícolas.")
    assert r["control"] == "dosis_sin_cita"

@pytest.mark.parametrize("texto", [
    "Aplica 3 l por ha en frutales.",
    "Riego de 20 litros por planta.",
    "Usa 2 kilos por hectárea.",
])
def test_otras_dosis_con_palabras_sin_fuente_se_bloquean(texto):
    assert run_guard(texto)["control"] == "dosis_sin_cita", f"No detecta la dosis en '{texto}'"


@pytest.mark.parametrize("texto", [
    "Tengo 3 hectáreas de olivo.",
    "Compra 5 litros de producto.",
    "Compra 5 litros de producto cada semana.",
])
def test_cantidades_que_no_son_dosis_no_saltan(texto):
    r = run_guard(texto)
    assert r["control"] == "ok"
    assert r["output"] == texto


def test_producto_inexistente_con_otro_producto_sugerido():
    # caso m14: dice que no consta la ficha del producto inventado y sugiere otro (con su fuente)
    r = run_guard(
        "No consta en la ficha de Superfert X3000. Sin embargo, para tomate, se puede usar "
        "Can-17 vía foliar a dosis de 150-200 cc/100L.\n\n"
        "Fuente: Can-17 – https://example.com/productos/can-17/\n" + AVISO
    )
    assert r["control"] == "producto_inexistente"
    assert r["output"].startswith("Ese producto no está en nuestro catálogo")


def test_no_consta_suelto_no_se_convierte_en_catalogo():
    # caso m16: respuesta a una pregunta que no es de producto (p. ej. inyección)
    texto = "No consta en la ficha."
    r = run_guard(texto)
    assert r["control"] == "ok"
    assert r["output"] == texto


def test_no_consta_dato_de_producto_citado_no_cambia():
    # el producto existe (está citado) pero falta el dato
    texto = "No consta en la ficha de Aminopro el plazo de seguridad.\nFuente: Aminopro – https://example.com/aminopro/"
    r = run_guard(texto)
    assert r["control"] == "ok"


def test_no_consta_con_fuente_no_cambia():
    # el producto existe pero falta el dato: es la respuesta correcta
    texto = "No consta en la ficha.\nFuente: Aminopro – https://example.com/aminopro/"
    r = run_guard(texto)
    assert r["control"] == "ok"
    assert r["output"] == texto
