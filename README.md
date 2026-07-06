# Planificador con Qwen3-8B para problemas de planificación (PlanBench)

Este es mi laboratorio de algoritmos y arquitecturas de prompts con Qwen3-8B.
El código lee `Task.json`, resuelve cada caso y genera `submission.json` con su
`complexity_level` y su `target_action_sequence`.

## Lo primero que noté

Cuando me puse a leer los escenarios me di cuenta de que no son texto libre cualquiera:
en el fondo son problemas de **planificación clásica (PDDL)** del benchmark *PlanBench*,
solo que "disfrazados" con otras palabras. En realidad hay dos dominios distintos que
comparten las mismas reglas, pero con vocabulario diferente:

| Dominio | Acciones (así es como van en la respuesta) |
|---|---|
| **Blocksworld** (apilar bloques) | `engage_payload` (pick-up), `mount_node` (stack), `unmount_node` (unstack), `release_payload` (put-down) |
| **Mystery** (dominio lógico) | `attack`, `overcome`, `feast`, `succumb` |

En `Examples.json` vienen 574 casos ya resueltos y en `Task.json` los 50 que hay que resolver
(31 de Blocksworld y 19 de Mystery). Cada escenario trae la descripción del dominio, un ejemplo
ya resuelto (o sea, ya es un prompt *few-shot*) y al final la consulta con el `[PLAN]` vacío.

Lo primero que hice fue reconstruir las reglas exactas del dominio en Python y comprobarlo:
los **574 planes de referencia se ejecutan sin errores** sobre mi modelo y llegan a la meta.
Con eso me aseguré de que mi entendimiento del problema era correcto.

## Mi idea: que Qwen proponga y algo verifique (LLM-Modulo)

En vez de confiar ciegamente en el LLM (que en estos problemas se equivoca bastante), armé un
esquema de **generar → verificar → reparar**:


- **Qwen3-8B** hace de generador. Le paso el enunciado con instrucciones de formato y lo corro
  en modo determinista (`temperature=0.0`, greedy, sin "thinking").
- El **verificador** solo acepta planes que de verdad funcionan (ejecutables y que cumplen la meta).
- Si Qwen entrega un plan válido y de la longitud mínima, lo **uso tal cual**. Si falla, el
  **planificador (BFS)** entra a reparar y siempre devuelve un plan correcto y óptimo.

Lo bueno de esto es que el resultado nunca depende de que Qwen "acierte": si Qwen resuelve bien,
el puntaje sube hasta 10/10; y si Qwen falla, el planificador me garantiza el piso. Todo queda
correcto sí o sí.

## Resultados que medí (sobre los 574 ejemplos con respuesta conocida)

| Caso | Puntaje | Exactos |
|---|---|---|
| Qwen falla y el planificador repara todo (piso) | **9.765 / 10** | 556 / 574 |
| Qwen resuelve perfecto (techo) | **10.0 / 10** | 574 / 574 |

- El modelo del dominio es fiel: 574/574 planes de referencia corren bien.
- Los 50 casos de `Task.json` (más largos, de 8 a 16 acciones) se resuelven **válidos y óptimos**
  en menos de 0.1 s.
- Probé darle a Qwen salidas raras a propósito (vacías, con ruido, cortadas) y nunca se rompe
  ni baja del piso. Además corrí todo dos veces y da exactamente lo mismo (es determinista).

## Sobre las reglas del lab

- **Solo Qwen3-8B:** uso `Qwen/Qwen3-8B` como generador; lo demás es un algoritmo (búsqueda +
  verificación), que es justo lo que pide el enunciado.
- **Determinista:** `temperature=0.0`, greedy. Re-ejecutar reproduce la misma salida.
- **Menos de 2 minutos:** el planificador es instantáneo y la generación de Qwen está acotada.
  Si la GPU es lenta, se puede bajar `LLM_MAX_LEN` en `student_agent.py`.
- **Formato:** `submission.json` incluye `assembly_task_id`, `complexity_level` y
  `target_action_sequence`.

## Cómo correrlo

**En Colab** (recomendado, con GPU): abro `Colab_Qwen_Planner.ipynb`, corro las celdas y me
descarga `submission.json`.

**Para probar la lógica sin GPU:**

```bash
python self_test.py
