# Metodología: cómo empiezo un proyecto de IA

Este documento resume el método que sigo en cualquier proyecto de datos o IA, con este asistente como ejemplo en cada paso. [English version](methodology.md).

**Problema → Datos → Riesgos → Piloto → Medir → Escalar**

---

## 1. Problema y objetivo

Antes de elegir tecnología: qué duele, a quién, y cómo sabremos que funciona (una métrica).

- **En este proyecto:** los técnicos tardan en buscar dosis en el catálogo, y un chatbot genérico puede inventar una dosis que dañe un cultivo.
- **Objetivo medible:** dosis correctas y citadas en todas las respuestas, y **cero invenciones**.

## 2. Datos

De dónde salen, si son fiables, quién es el dueño, qué permisos hacen falta y cómo se mantienen al día.

- Fichas públicas del catálogo, descargadas respetando `robots.txt` y con pausas entre peticiones.
- Limpieza antes de indexar: el HTML traía un formulario con ~190 países que contaminaba la búsqueda.
- Carga idempotente (la URL es la clave) para poder repetir la extracción sin duplicar.
- **La búsqueda se valida por separado del modelo:** la ficha correcta debe salir en primera posición antes de culpar al modelo de un error.

## 3. Riesgos

Seguridad, datos personales, normativa y coste, hablados con IT desde el principio y no al final.

- **AI Act:** riesgo limitado (chatbot) → aviso de IA desde el primer mensaje y canal para reportar respuestas.
- **RGPD:** sin datos personales en la base de conocimiento; aviso para no escribirlos en las preguntas; buscador en región UE.
- **Seguridad:** mínimo privilegio (clave de solo consulta en el asistente), lista blanca en Telegram, el asistente informa pero nunca ejecuta acciones.
- **Coste:** coste por consulta medido desde el primer día.
- Detalle completo en [`governance.md`](governance.md).

## 4. Piloto pequeño

La versión mínima que resuelve el caso, con pocos usuarios y sin depender de licencias.

- Herramientas gratuitas (n8n, plan gratuito de Gemini y de Azure AI Search) y diseño por piezas, para poder cambiar cada una (por ejemplo, Gemini por Azure OpenAI) sin rehacer el resto.
- **Las reglas críticas van en código, no solo en el prompt:** comprobación del nombre del producto antes del modelo y control de la respuesta después (ninguna dosis sin fuente).

## 5. Medir

Comparar con la métrica del paso 1, con datos y no con impresiones.

- Preguntas con respuesta conocida: dosis, búsqueda por necesidad, trampas (datos que no constan, productos inexistentes) y *prompt injection*.
- **Tests automáticos** del control de salida (`evals/test_guardrails.py`), que ejecutan el código real del flujo. Encontraron un fallo real: las dosis escritas con palabras ("3 y 4 litros por hectárea") no se detectaban.
- Preguntas sintéticas generadas desde las fichas y **validadas antes de usarlas** (`evals/validate_questions.py`): casi la mitad de las de "necesidad" nombraban el producto y habrían inflado la métrica.
- Cada fallo lleva a una corrección concreta y a repetir la medición. Cada cambio de modelo exige repetir la evaluación.

## 6. Escalar o parar

Si cumple el objetivo: formación, adopción y mantenimiento. Si no: se corrige o se descarta.

- **Operación:** avisos de error por correo con la causa y qué hacer, reintentos ante caídas del proveedor y registro de cada consulta.
- **Siguientes pasos:** evaluación automática en cada cambio, voz para consultas en campo y, en una empresa, llevarlo al stack corporativo (Azure OpenAI, Teams, identidad con Entra ID) conectándolo a documentación interna con permisos.

---

**Idea clave:** no lanzar nada sin medirlo, y no confiar a la IA lo que se puede garantizar con código.
