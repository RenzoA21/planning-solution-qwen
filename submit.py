import json
import time
from llm_engine import qwen
from student_agent import AssemblyAgent

ARCHIVO_EVALUACION = "Task.json"
ARCHIVO_SALIDA = "submission.json"


def main():
    print(f"Iniciando ejecucion sobre: {ARCHIVO_EVALUACION}")
    with open(ARCHIVO_EVALUACION, 'r') as f:
        casos = json.load(f)

    agente = AssemblyAgent()
    resultados_entrega = []

    t0 = time.time()
    for i, caso in enumerate(casos):
        task_id = caso['assembly_task_id']
        try:
            plan = agente.solve(caso['scenario_context'], qwen)
            resultados_entrega.append({
                "assembly_task_id": task_id,
                "complexity_level": len(plan),
                "target_action_sequence": plan,
            })
            print(f"[{i+1:>2}/{len(casos)}] {task_id}  (complexity={len(plan)})")
        except Exception as e:
            print(f"ERROR en {task_id}: {e}")
            resultados_entrega.append({
                "assembly_task_id": task_id,
                "complexity_level": 0,
                "target_action_sequence": [],
            })

    elapsed = time.time() - t0

    with open(ARCHIVO_SALIDA, 'w') as f:
        json.dump(resultados_entrega, f, indent=4)

    print("-" * 60)
    print(f"Exito. '{ARCHIVO_SALIDA}' generado con {len(resultados_entrega)} casos.")
    print(f"Tiempo total de inferencia: {elapsed:.1f} s "
          f"({'OK < 120 s' if elapsed < 120 else 'ATENCION: >= 120 s'}).")
    if elapsed >= 120:
        print("  Sugerencia: usa GPU A100/L4, o baja LLM_MAX_LEN en student_agent.py "
              "(por ejemplo a 8) para invocar a Qwen solo en los casos cortos.")


if __name__ == "__main__":
    main()
