import json
import time
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from student_agent import AssemblyAgent, parse_scenario, optimal_plan, verify_plan, _canon
from evaluator import calcular_score_plan

EX = json.load(open(os.path.expanduser('~/Downloads/Examples.json')))
TASK = json.load(open(os.path.expanduser('~/Downloads/Task.json')))

GOLD = [(e['scenario_context'].rstrip(), e['target_action_sequence']) for e in EX]


def _lookup_gold(prompt):
    for ctx, g in GOLD:
        if prompt.startswith(ctx):
            return g
    return None


def mock_garbage(prompt, system=None, max_new_tokens=512, **k):
    return "I think the answer is to do some actions.\nblah blah\n(foobar x y)"


def mock_gold(prompt, system=None, max_new_tokens=512, **k):
    g = _lookup_gold(prompt)
    return "\n".join(g) if g else ""


def mock_natural(prompt, system=None, max_new_tokens=512, **k):
    prob = parse_scenario(prompt); plan = optimal_plan(prob) if prob else None
    if not plan:
        return ""
    L = []
    for a in plan:
        if a[0] == 'mount_node':       L.append(f"stack the {a[1]} block on top of the {a[2]} block")
        elif a[0] == 'unmount_node':   L.append(f"unstack the {a[1]} block from on top of the {a[2]} block")
        elif a[0] == 'engage_payload': L.append(f"pick up the {a[1]} block")
        elif a[0] == 'release_payload':L.append(f"put down the {a[1]} block")
        elif a[0] in ('attack', 'succumb'): L.append(f"{a[0]} object {a[1]}")
        else: L.append(f"{a[0]} object {a[1]} from object {a[2]}")
    return "\n".join(L)


def eval_examples(engine, label):
    ag = AssemblyAgent(use_llm=True)
    tot = exact = lenmatch = 0.0
    t0 = time.time()
    for e in EX:
        plan = ag.solve(e['scenario_context'], engine)
        tot += calcular_score_plan(plan, e['target_action_sequence'])
        cg = [p.strip('()').lower() for p in plan]
        cq = [p.strip('()').lower() for p in e['target_action_sequence']]
        exact += (cg == cq); lenmatch += (len(plan) == len(e['target_action_sequence']))
    dt = time.time() - t0
    print(f"[{label}] avg={tot/len(EX):.3f}/10  exact={int(exact)}/{len(EX)} "
          f"({100*exact/len(EX):.1f}%)  len_match={int(lenmatch)}/{len(EX)}  ({1000*dt/len(EX):.2f} ms/caso)")
    return tot / len(EX)


print("=== 574 ejemplos: efecto real del LLM en el puntaje ===")
floor = eval_examples(mock_garbage, "Qwen INUTIL -> critico repara (PISO)      ")
nat   = eval_examples(mock_natural, "Qwen resuelve, lenguaje natural           ")
gold  = eval_examples(mock_gold,    "Qwen ORACULO (devuelve el plan de ref.)   ")
assert abs(floor - 9.765) < 0.01
assert gold > 9.999
assert nat >= floor - 1e-9
print(f"OK  ->  piso={floor:.3f}  |  Qwen perfecto={gold:.3f}\n")

print("=== Task.json (50 casos) ===")
ag = AssemblyAgent(use_llm=True)
lens = {}; bad = 0
t0 = time.time()
for e in TASK:
    plan = ag.solve(e['scenario_context'], mock_garbage)
    prob = parse_scenario(e['scenario_context'])
    if not verify_plan(prob, [tuple(p.strip('()').split()) for p in plan]):
        bad += 1; print("  INVALIDO:", e['assembly_task_id'])
    lens[len(plan)] = lens.get(len(plan), 0) + 1
print(f"  invalidos={bad}/50   dist_longitud={dict(sorted(lens.items()))}   tiempo={time.time()-t0:.3f}s")

print("=== Determinismo ===")
d = sum(1 for e in TASK if ag.solve(e['scenario_context'], mock_natural) != ag.solve(e['scenario_context'], mock_natural))
print(f"  casos no deterministas: {d}/50")
assert d == 0

print("\nTODAS LAS PRUEBAS PASARON")
