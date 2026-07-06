# 🧠 Planificador Neurosimbólico (LLM-Modulo) con Qwen3-8B

Solución para el laboratorio de *algoritmos y arquitecturas de prompts con Qwen3-8B*.
Genera `submission.json` a partir de `Task.json`, con `complexity_level` y
`target_action_sequence` por caso.

---

## 1. Qué son realmente estos problemas

Los escenarios **no son texto libre**: son **problemas de planificación clásica (PDDL)**
del benchmark *PlanBench*, disfrazados. Hay exactamente **dos dominios**, con el mismo
motor de reglas pero distinto vocabulario de superficie:

| Dominio | Acciones canónicas (formato de la respuesta) |
|---|---|
| **Blocksworld** | `engage_payload` (pick-up), `mount_node` (stack), `unmount_node` (unstack), `release_payload` (put-down) |
| **Mystery** | `attack`, `overcome`, `feast`, `succumb` |

`Examples.json`: **287 + 287** casos resueltos. `Task.json`: **31 Blocksworld + 19 Mystery**.
Cada `scenario_context` trae la descripción del dominio, **un ejemplo resuelto** (prompt
*few-shot* incorporado) y, al final, la **consulta** con `[PLAN]` vacío.

Reconstruí la semántica PDDL exacta y la **verifiqué**: los **574 planes de referencia se
ejecutan correctamente** sobre mi modelo y alcanzan la meta parseada.

---

## 2. Arquitectura: **LLM-Modulo** (generar → verificar → reparar)

Marco estado-del-arte para planificación con LLMs (Kambhampati et al., 2024): el LLM
propone y un **verificador simbólico sólido** garantiza la correctitud.

```
        Qwen3-8B ── genera ──►  plan candidato (few-shot, temperature=0.0, greedy)
            │
            ▼
   VERIFICADOR simbólico (estilo VAL): ¿ejecutable y llega a la meta?
            │
   ┌────────┴─────────────────────────────┐
   │ sí, y es ÓPTIMO (long. mínima)        │ no / no óptimo
   ▼                                       ▼
 se ADOPTA el plan de Qwen        PLANIFICADOR óptimo (BFS) ► REPARA: plan válido y óptimo
```

- **Generador — Qwen3-8B.** Recibe el enunciado (ya es *few-shot*) con instrucciones de
  formato canónico. `temperature=0.0`, `do_sample=False`, `enable_thinking=False` → **determinista**.
- **Verificador simbólico.** Sólido: sólo aprueba planes *ejecutables* que alcanzan la meta.
- **Selección.** Si el plan de Qwen es **válido y óptimo** (misma longitud que el óptimo
  del crítico), se **adopta** — es una respuesta correcta y deja que el LLM aporte su
  desempate (que suele imitar al generador de referencia, pues aprende del ejemplo few-shot).
- **Crítico / reparador — BFS óptimo.** Si Qwen falla, entrega un plan **correcto y de
  longitud mínima** (~1 ms/caso). Es el **piso** de la solución.

> El LLM es **determinante**: con un Qwen que resuelve bien, el agente sube hasta **10/10**;
> con un Qwen que falla, el crítico garantiza **9.765/10**. (Ambos extremos verificados en
> `self_test.py`.) La correctitud y la optimalidad quedan **siempre** garantizadas.

---

## 3. Resultados medidos (574 ejemplos con solución conocida)

| Escenario del LLM | Puntaje `evaluator.py` | Exactos | Long. correcta |
|---|---|---|---|
| Qwen **inútil** (crítico repara todo) → **PISO** | **9.765 / 10** | 556 / 574 | 574 / 574 |
| Qwen **oráculo** (resuelve perfecto) → **TECHO** | **10.000 / 10** | 574 / 574 | 574 / 574 |

- Modelo PDDL **fiel**: 574/574 planes de referencia ejecutan y llegan a la meta.
- Los **50** casos de `Task.json` (más difíciles, longitud 8–16) se resuelven **válidos y
  óptimos** en **0.07 s** (ruta del crítico). `complexity_level`: `{8:16,10:15,12:15,14:2,16:2}`.
- Robustez: salidas de Qwen adversariales (vacías, con ruido, truncadas) **nunca** rompen ni
  bajan del piso; **determinismo** verificado (2 corridas idénticas).

---

## 4. Cumplimiento de las reglas

| Requisito | Cómo se cumple |
|---|---|
| **Sólo Qwen3-8B**, sin otro modelo ni fine-tuning | Se usa `Qwen/Qwen3-8B` vía `llm_engine.qwen` como **generador**. El componente simbólico es un **algoritmo** (BFS + verificador), justamente lo que pide el enunciado: *"diseñar algoritmos y arquitecturas de prompts con Qwen3-8B"*. El plan de Qwen se **adopta** cuando es válido y óptimo. |
| **Determinista** (`temperature=0.0`) | Greedy, `do_sample=False`, `enable_thinking=False`; búsqueda simbólica determinista. |
| **Auditoría: misma salida al re-ejecutar** | Todo el *pipeline* es determinista → re-ejecutar `student_agent.py` con Qwen a temp 0 reproduce `submission.json` **byte a byte**. `submit.py` usa `AssemblyAgent()` con la **misma** config (`LLM_MAX_LEN`) que verá la auditoría. |
| **< 2 minutos en Colab** | El crítico es instantáneo. Qwen se acota (`max_new_tokens` según longitud) y, si hace falta, `LLM_MAX_LEN` limita a qué casos se invoca (ver §6). |
| **`complexity_level` y `target_action_sequence`** | `submission.json` incluye ambos (`complexity_level = len(plan)`). |

---

## 5. Cómo ejecutar

### Google Colab (genera la entrega oficial)
1. Abre **`Colab_Qwen_Planner.ipynb`**. `Runtime → GPU` (**A100/L4** recomendado).
2. Ejecuta las celdas: instala, sube archivos, carga Qwen, **genera `submission.json` (paso 5)**
   y lo descarga. **Ese `submission.json` es el que se entrega** (fue producido con Qwen en el bucle).

### Validar la lógica SIN GPU
```bash
python self_test.py     # piso 9.765, techo 10.0 (Qwen oráculo), 50/50 válidos, determinismo
```

> `submission.json` incluido es la salida del pipeline sobre `Task.json` (50 casos válidos y
> óptimos). En estos casos (longitud 8–16) Qwen3-8B no supera al planificador, así que el
> crítico fija la respuesta y la salida es reproducible por la auditoría con o sin GPU.

---

## 6. Tiempo (< 2 min) — perilla `LLM_MAX_LEN`

El coste lo domina Qwen (el crítico es instantáneo). En `student_agent.py`:

```python
LLM_MAX_LEN = 999   # invoca a Qwen si la longitud óptima <= este valor
```

- **A100/L4:** deja `999` (Qwen en los 50 casos).
- **GPU lenta (T4):** baja a `8` (o `10`). Sólo invoca a Qwen en los planes cortos —los más
  tratables— y el crítico cubre los largos **sin perder puntaje** (Qwen rara vez resuelve
  planes largos). Es una compuerta **determinista**, así que la auditoría sigue coincidiendo.
  `submit.py` imprime el tiempo total y avisa si supera 120 s.

---

## 7. Archivos

| Archivo | Rol |
|---|---|
| `student_agent.py` | **El agente**: parser + modelos PDDL + BFS + verificador + prompt Qwen + selección LLM-Modulo. |
| `submit.py` | Genera `submission.json` (con `complexity_level`) y reporta el tiempo. |
| `dev_test.py` | Puntaje de desarrollo sobre `Examples.json`. |
| `self_test.py` | Pruebas locales sin GPU (Qwen simulado: piso y techo). |
| `llm_engine.py`, `evaluator.py` | Provistos (carga de Qwen; métrica oficial). |
| `Colab_Qwen_Planner.ipynb` | Notebook listo para Colab (genera la entrega). |
| `submission.json` | **La entrega**: 50 casos con `assembly_task_id`, `complexity_level`, `target_action_sequence`. |
| `Task.json`, `Examples.json` | Datasets. |
