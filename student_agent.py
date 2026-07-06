import re
from collections import deque


def _last_statement(ctx):
    return ctx.split('[STATEMENT]')[-1]


def _split_init_goal(stmt):
    m = re.search(
        r'As initial conditions I have that,?\s*(.*?)\.?\s*'
        r'My goal is to have that\s*(.*?)\.?\s*(?:My plan|\[PLAN\]|$)',
        stmt, re.S | re.IGNORECASE)
    if not m:
        return None, None
    return m.group(1), m.group(2)


def detect_domain(ctx):
    c = ctx.lower()
    if ('craves' in c) or ('harmony' in c) or ('province' in c) or ('planet object' in c):
        return 'mystery'
    return 'blocks'


def parse_blocks(stmt):
    stmt = stmt.lower()
    init_txt, goal_txt = _split_init_goal(stmt)
    if init_txt is None:
        return None
    facts, objs, goal, goal_list = set(), set(), set(), []
    if 'hand is empty' in init_txt:
        facts.add(('handempty',))
    for m in re.finditer(r'the (\w+) block is on top of the (\w+) block', init_txt):
        a, b = m.group(1), m.group(2); facts.add(('on', a, b)); objs.update([a, b])
    for m in re.finditer(r'the (\w+) block is on the table', init_txt):
        a = m.group(1); facts.add(('ontable', a)); objs.add(a)
    for m in re.finditer(r'the (\w+) block is (?:unobstructed|clear)', init_txt):
        a = m.group(1); facts.add(('clear', a)); objs.add(a)
    for m in re.finditer(r'the (\w+) block is being (?:held|picked up)', init_txt):
        a = m.group(1); facts.add(('holding', a)); objs.add(a)
    for m in re.finditer(r'the (\w+) block is on top of the (\w+) block|the (\w+) block is on the table', goal_txt):
        if m.group(1):
            a, b = m.group(1), m.group(2); goal.add(('on', a, b)); goal_list.append(('on', a, b)); objs.update([a, b])
        else:
            a = m.group(3); goal.add(('ontable', a)); goal_list.append(('ontable', a)); objs.add(a)
    return {'facts': frozenset(facts), 'goal': frozenset(goal),
            'goal_list': goal_list, 'objs': objs, 'domain': 'blocks'}


def parse_mystery(stmt):
    stmt = stmt.lower()
    init_txt, goal_txt = _split_init_goal(stmt)
    if init_txt is None:
        return None
    facts, objs, goal, goal_list = set(), set(), set(), []
    if re.search(r'\bharmony\b', init_txt):
        facts.add(('harmony',))
    for m in re.finditer(r'object (\w+) craves object (\w+)', init_txt):
        a, b = m.group(1), m.group(2); facts.add(('craves', a, b)); objs.update([a, b])
    for m in re.finditer(r'planet object (\w+)', init_txt):
        a = m.group(1); facts.add(('planet', a)); objs.add(a)
    for m in re.finditer(r'province object (\w+)', init_txt):
        a = m.group(1); facts.add(('province', a)); objs.add(a)
    for m in re.finditer(r'pain object (\w+)', init_txt):
        a = m.group(1); facts.add(('pain', a)); objs.add(a)
    for m in re.finditer(r'object (\w+) craves object (\w+)', goal_txt):
        a, b = m.group(1), m.group(2); goal.add(('craves', a, b)); goal_list.append(('craves', a, b)); objs.update([a, b])
    for m in re.finditer(r'province object (\w+)', goal_txt):
        a = m.group(1); goal.add(('province', a)); goal_list.append(('province', a)); objs.add(a)
    for m in re.finditer(r'planet object (\w+)', goal_txt):
        a = m.group(1); goal.add(('planet', a)); goal_list.append(('planet', a)); objs.add(a)
    return {'facts': frozenset(facts), 'goal': frozenset(goal),
            'goal_list': goal_list, 'objs': objs, 'domain': 'mystery'}


def parse_scenario(ctx):
    stmt = _last_statement(ctx)
    return parse_blocks(stmt) if detect_domain(ctx) == 'blocks' else parse_mystery(stmt)


def successors_blocks(state, objs):
    s = state
    handempty = ('handempty',) in s
    holding = [f[1] for f in s if f[0] == 'holding']; holding = holding[0] if holding else None
    clear = set(f[1] for f in s if f[0] == 'clear')
    ontable = set(f[1] for f in s if f[0] == 'ontable')
    on = {(f[1], f[2]) for f in s if f[0] == 'on'}
    res = []
    for x in sorted(objs):
        if handempty and x in ontable and x in clear:
            ns = set(s); ns.discard(('handempty',)); ns.discard(('ontable', x)); ns.discard(('clear', x)); ns.add(('holding', x))
            res.append((('engage_payload', x), frozenset(ns)))
    if holding is not None:
        x = holding
        ns = set(s); ns.discard(('holding', x)); ns.add(('ontable', x)); ns.add(('clear', x)); ns.add(('handempty',))
        res.append((('release_payload', x), frozenset(ns)))
        for y in sorted(objs):
            if y != x and y in clear:
                ns = set(s); ns.discard(('holding', x)); ns.discard(('clear', y)); ns.add(('on', x, y)); ns.add(('clear', x)); ns.add(('handempty',))
                res.append((('mount_node', x, y), frozenset(ns)))
    if handempty:
        for (x, y) in sorted(on):
            if x in clear:
                ns = set(s); ns.discard(('handempty',)); ns.discard(('on', x, y)); ns.discard(('clear', x)); ns.add(('holding', x)); ns.add(('clear', y))
                res.append((('unmount_node', x, y), frozenset(ns)))
    return res


def successors_mystery(state, objs):
    s = state
    harmony = ('harmony',) in s
    province = set(f[1] for f in s if f[0] == 'province')
    planet = set(f[1] for f in s if f[0] == 'planet')
    pain = set(f[1] for f in s if f[0] == 'pain')
    craves = {(f[1], f[2]) for f in s if f[0] == 'craves'}
    res = []
    for x in sorted(objs):
        if x in province and x in planet and harmony:
            ns = set(s); ns.discard(('province', x)); ns.discard(('planet', x)); ns.discard(('harmony',)); ns.add(('pain', x))
            res.append((('attack', x), frozenset(ns)))
    for x in sorted(objs):
        if x in pain:
            ns = set(s); ns.discard(('pain', x)); ns.add(('province', x)); ns.add(('planet', x)); ns.add(('harmony',))
            res.append((('succumb', x), frozenset(ns)))
    for x in sorted(objs):
        for y in sorted(objs):
            if x != y and y in province and x in pain:
                ns = set(s); ns.discard(('province', y)); ns.discard(('pain', x)); ns.add(('harmony',)); ns.add(('province', x)); ns.add(('craves', x, y))
                res.append((('overcome', x, y), frozenset(ns)))
    for x in sorted(objs):
        for y in sorted(objs):
            if x != y and (x, y) in craves and x in province and harmony:
                ns = set(s); ns.discard(('craves', x, y)); ns.discard(('province', x)); ns.discard(('harmony',)); ns.add(('pain', x)); ns.add(('province', y))
                res.append((('feast', x, y), frozenset(ns)))
    return res


def _successors_for(problem):
    return successors_blocks if problem['domain'] == 'blocks' else successors_mystery


def optimal_plan(problem, max_depth=30, node_limit=6_000_000):
    init, goal, objs = problem['facts'], problem['goal'], problem['objs']
    if goal <= init:
        return []
    succ = _successors_for(problem)
    visited = {init}
    q = deque([(init, ())])
    nodes = 0
    while q:
        state, plan = q.popleft()
        if len(plan) >= max_depth:
            continue
        for act, ns in succ(state, objs):
            if ns in visited:
                continue
            nodes += 1
            if nodes > node_limit:
                return None
            new_plan = plan + (act,)
            if goal <= ns:
                return list(new_plan)
            visited.add(ns)
            q.append((ns, new_plan))
    return None


def verify_plan(problem, plan_tuples):
    state, objs = problem['facts'], problem['objs']
    succ = _successors_for(problem)
    for act in plan_tuples:
        table = {a: ns for a, ns in succ(state, objs)}
        if act not in table:
            return False
        state = table[act]
    return problem['goal'] <= state


_ACTION_ALIASES = {
    'pick up': 'engage_payload', 'pickup': 'engage_payload', 'engage_payload': 'engage_payload', 'engage': 'engage_payload',
    'put down': 'release_payload', 'putdown': 'release_payload', 'release_payload': 'release_payload', 'release': 'release_payload',
    'stack': 'mount_node', 'mount_node': 'mount_node', 'mount': 'mount_node',
    'unstack': 'unmount_node', 'unmount_node': 'unmount_node', 'unmount': 'unmount_node', 'dismount': 'unmount_node',
    'attack': 'attack', 'succumb': 'succumb', 'overcome': 'overcome', 'feast': 'feast',
}
_ARITY = {'engage_payload': 1, 'release_payload': 1, 'mount_node': 2, 'unmount_node': 2,
          'attack': 1, 'succumb': 1, 'overcome': 2, 'feast': 2}


def _canon(act):
    return '(' + ' '.join(act) + ')'


def parse_llm_plan(text, valid_objs):
    text = text.replace('[PLAN END]', '').replace('[PLAN]', '')
    plan = []
    for raw in text.splitlines():
        line = raw.strip().lower()
        if not line:
            continue
        line = line.strip('()').strip('.').strip('-').strip()
        line = line.replace(' from on top of ', ' ').replace(' on top of ', ' ')
        line = line.replace(' from ', ' ').replace(' the ', ' ').replace('object ', '').replace(' block', '')
        line = re.sub(r'^\d+[\).\s]+', '', line)
        toks = line.split()
        if not toks:
            continue
        if len(toks) >= 2 and (toks[0] + ' ' + toks[1]) in _ACTION_ALIASES:
            verb = _ACTION_ALIASES[toks[0] + ' ' + toks[1]]; args = toks[2:]
        elif toks[0] in _ACTION_ALIASES:
            verb = _ACTION_ALIASES[toks[0]]; args = toks[1:]
        else:
            continue
        args = [a for a in args if a in valid_objs][:_ARITY[verb]]
        if len(args) == _ARITY[verb]:
            plan.append(tuple([verb] + args))
    return plan


SYSTEM_PROMPT = (
    "Eres un planificador experto en planificacion clasica (PDDL). Razonas paso a paso "
    "de forma interna y respondes con una secuencia de acciones valida y de longitud "
    "minima que transforma el estado inicial en la meta. Respetas estrictamente las "
    "precondiciones y efectos descritos."
)


def build_prompt(scenario_context):
    instr = (
        "\n\nResuelve el ULTIMO problema (el que tiene el [PLAN] vacio).\n"
        "Devuelve SOLO el plan, una accion por linea, en notacion canonica entre "
        "parentesis, sin explicaciones. Formato exacto:\n"
        "  acciones de 1 objeto:  (accion x)\n"
        "  acciones de 2 objetos: (accion x y)\n"
        "donde 'x y' significa 'x ... from y'. No escribas nada despues de la ultima accion."
    )
    return scenario_context.rstrip() + instr


def _estimate_tokens(n_actions):
    if n_actions <= 0:
        return 64
    return max(48, min(220, n_actions * 9 + 24))


LLM_MAX_LEN = 999


class AssemblyAgent:
    def __init__(self, use_llm=True, verbose=False, llm_max_len=LLM_MAX_LEN):
        self.system_prompt = SYSTEM_PROMPT
        self.use_llm = use_llm
        self.verbose = verbose
        self.llm_max_len = llm_max_len

    def _ask_llm(self, scenario_context, llm_engine_func, max_new_tokens):
        prompt = build_prompt(scenario_context)
        try:
            return llm_engine_func(
                prompt=prompt, system=self.system_prompt,
                temperature=0.0, do_sample=False,
                max_new_tokens=max_new_tokens, enable_thinking=False,
            )
        except TypeError:
            for kwargs in ({'prompt': prompt, 'system': self.system_prompt,
                            'temperature': 0.0, 'do_sample': False,
                            'max_new_tokens': max_new_tokens},
                           {'prompt': prompt, 'system': self.system_prompt,
                            'temperature': 0.0, 'do_sample': False}):
                try:
                    return llm_engine_func(**kwargs)
                except TypeError:
                    continue
                except Exception:
                    return ""
            return ""
        except Exception:
            return ""

    def solve(self, scenario_context, llm_engine_func):
        problem = parse_scenario(scenario_context)

        solver_plan = None
        if problem is not None and problem['goal']:
            solver_plan = optimal_plan(problem)

        llm_plan = None
        approx_len = len(solver_plan) if solver_plan is not None else 12
        if self.use_llm and problem is not None and problem['goal'] and approx_len <= self.llm_max_len:
            budget = _estimate_tokens(approx_len)
            raw = self._ask_llm(scenario_context, llm_engine_func, budget)
            cand = parse_llm_plan(raw, problem['objs'])
            if cand and verify_plan(problem, cand):
                llm_plan = cand
                if self.verbose:
                    print(f"    [Qwen] plan valido y verificado (len={len(cand)})")

        if solver_plan is not None:
            if llm_plan is not None and len(llm_plan) == len(solver_plan):
                chosen = llm_plan
            else:
                chosen = solver_plan
        elif llm_plan is not None:
            chosen = llm_plan
        else:
            chosen = []

        return [_canon(a) for a in chosen]
