"""A rule's own tests, run on your machine before you deploy.

This mirrors BraneX's rule engine (the `logic` nodes in the Builder's Guide). BraneX runs the same
tests again at deploy, with the real engine, and that run is the one that decides."""

NONE = None


def _v(s):
    return ("verdict", s)


def _num(x):
    return x if isinstance(x, float) else None


def evaluate(e, env):
    if not isinstance(e, dict):
        raise ValueError(f"a logic node must be an object, not {e!r}")
    if "var" in e:
        return env.get(e["var"])
    if "const" in e:
        if not isinstance(e["const"], (int, float)) or isinstance(e["const"], bool):
            raise ValueError(f"const takes a number, not {e['const']!r}")
        return float(e["const"])
    if "verdict" in e:
        return _v(str(e["verdict"]))
    if "null" in e:
        return NONE
    if "op" in e:
        op, l, r = e["op"], evaluate(e.get("l"), env), evaluate(e.get("r"), env)
        if op in ("==", "!="):
            return _v("PASS" if (l == r) == (op == "==") else "FAIL")
        if op not in ("+", "-", "*", "/", "<", "<=", ">", ">="):
            raise ValueError(f"op {op} is not one of == != < <= > >= + - * /")
        a, b = _num(l), _num(r)
        if a is None or b is None:
            return NONE
        if op == "+": return a + b
        if op == "-": return a - b
        if op == "*": return a * b
        if op == "/": return a / b if b != 0 else NONE
        return _v("PASS" if {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b}[op] else "FAIL")
    if "min" in e or "max" in e:
        xs = [_num(evaluate(x, env)) for x in e.get("min", e.get("max")) or []]
        if not xs or any(x is None for x in xs):
            return NONE
        return min(xs) if "min" in e else max(xs)
    if "clamp" in e:
        x = _num(evaluate(e["clamp"], env))
        if x is None:
            return NONE
        lo = _num(evaluate(e["lo"], env)) if "lo" in e else None
        y = max(x, lo) if lo is not None else x
        if e.get("hi") is not None:
            hi = _num(evaluate(e["hi"], env))
            if hi is not None:
                y = min(y, hi)
        return y
    if "if" in e:
        return evaluate(e["then"], env) if evaluate(e["if"], env) == _v("PASS") else evaluate(e["else"], env)
    if "coalesce" in e:
        x = evaluate(e["coalesce"], env)
        if x is not None:
            return x
        d = e.get("default")
        return float(d) if isinstance(d, (int, float)) and not isinstance(d, bool) else NONE
    raise ValueError(f"unknown logic node {sorted(e)}: use var, const, verdict, null, op, min, max, clamp, if, coalesce")


def _val(j):
    if j is None or isinstance(j, bool):
        return NONE
    if isinstance(j, (int, float)):
        return float(j)
    if isinstance(j, str):
        return _v(j)
    return NONE


def _show(v):
    if v is None:
        return "null"
    if isinstance(v, tuple):
        return v[1]
    return f"{v:g}"


def run_tests(name: str, data: dict) -> list:
    """Each failing test, as a sentence: 'rule x: test 2 gives FAIL, its test expects PASS'."""
    out = []
    for i, t in enumerate(data.get("tests") or []):
        env = {k: _val(v) for k, v in (t.get("in") or {}).items()}
        try:
            got = evaluate(data.get("logic"), env)
        except (ValueError, KeyError, TypeError) as e:
            return [f"rule {name}: its logic can't run: {e}"]
        want = t.get("out")
        if want is None or isinstance(want, bool):
            ok = got is None
        elif isinstance(want, (int, float)):
            ok = isinstance(got, float) and abs(got - want) < 1e-6
        else:
            ok = got == _v(str(want))
        if not ok:
            ins = ", ".join(f"{k}={'null' if v is None else v}" for k, v in (t.get("in") or {}).items())
            out.append(f"rule {name}: test {i} ({ins}) gives {_show(got)}, its test expects {'null' if want is None else want}")
    return out
