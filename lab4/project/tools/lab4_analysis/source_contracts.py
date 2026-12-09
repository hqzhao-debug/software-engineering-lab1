"""Translate two narrowly scoped expressions in models.py into Z3 constraints.

Usage: python source_contracts.py PATH_TO_PROJECT
Install z3-solver in an analysis-only environment. Output is UTF-8 JSON.
"""

import argparse
import ast
import hashlib
import importlib.metadata
import importlib.util
import json
import platform
import sys
from pathlib import Path

import z3


def select_one(nodes):
    """Fail closed if the expected source shape changes."""
    (node,) = tuple(nodes)
    return node


def expression(node, variables):
    """Translate the small expression subset required for these two properties."""
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return z3.IntVal(node.value)
    if isinstance(node, ast.Name):
        return variables[node.id]
    if isinstance(node, ast.Call) and not node.keywords and len(node.args) == 1:
        arg = node.args[0]
        if ast.unparse(node.func) == "len" and ast.unparse(arg) == "title":
            return variables["length"]
        if ast.unparse(node.func) == "int":
            # The only modeled result is a nonnegative exact real. Python int()
            # truncates towards zero, equivalent to Z3 ToInt on this domain.
            return z3.ToInt(expression(arg, variables))
    if isinstance(node, ast.BoolOp):
        reducer = {ast.Or: z3.Or, ast.And: z3.And}[type(node.op)]
        return reducer(*(expression(item, variables) for item in node.values))
    if isinstance(node, ast.Compare) and len(node.ops) == len(node.comparators) == 1:
        lhs = expression(node.left, variables)
        rhs = expression(node.comparators[0], variables)
        return {ast.Lt: lhs < rhs, ast.LtE: lhs <= rhs, ast.Gt: lhs > rhs,
                ast.GtE: lhs >= rhs, ast.Eq: lhs == rhs}[type(node.ops[0])]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult):
        if not isinstance(node.right, ast.Constant) or type(node.right.value) is not int or node.right.value < 0:
            raise ValueError("Expected a nonnegative integer multiplier")
        return expression(node.left, variables) * expression(node.right, variables)
    raise ValueError("Unsupported source expression: " + ast.dump(node))


def verify(identifier, node, source, constraint, read_witness, replay):
    solver = z3.Solver()
    solver.add(constraint)
    answer = solver.check()
    result = {
        "property": identifier,
        "file": "campus_market/models.py",
        "line": node.lineno,
        "source": ast.get_source_segment(source, node),
        "query_smt2": solver.to_smt2(),
        "result": str(answer),
    }
    if answer == z3.sat:
        witness = read_witness(solver.model())
        result.update(witness=witness, real_python=replay(witness))
        if not result["real_python"]["violated"]:
            raise AssertionError("Could not confirm solver witness against real source")
    elif answer != z3.unsat:
        raise RuntimeError(solver.reason_unknown())
    return result


def run(project):
    target = project / "campus_market" / "models.py"
    source = target.read_text(encoding="utf-8")
    tree = ast.parse(source)
    defs = {f.name: f for f in tree.body if isinstance(f, ast.FunctionDef)}
    spec = importlib.util.spec_from_file_location("analysis_models", target)
    models = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(models)

    guard = select_one(s for s in defs["validate_content"].body
                       if isinstance(s, ast.If) and "len(title)" in ast.unparse(s.test))
    if (guard.orelse or len(guard.body) != 1 or not isinstance(guard.body[0], ast.Raise)
            or not ast.unparse(guard.body[0].exc).startswith("DomainError(")):
        raise ValueError("Unrecognized title rejection branch")
    length, complete = z3.Int("length"), z3.Bool("complete")
    actual_reject = expression(guard.test, {"length": length, "complete": complete})
    expected_reject = z3.Or(length > 50, z3.And(complete, length < 2))

    def replay_title(w):
        content = {"title": "甲" * w["length"], "price": "25.50",
                   "category": "教材书籍", "condition": "九成新"}
        try:
            models.validate_content(content, w["complete"])
            actual = "accept"
        except models.DomainError as exc:
            actual = f"reject({exc.code})"
        expected = "accept" if (2 if w["complete"] else 1) <= w["length"] <= 50 else "reject"
        return {"expected": expected, "actual": actual,
                "violated": (actual == "accept") != (expected == "accept")}

    title = verify("A-title-length", guard.test, source,
                   z3.And(length >= 1, length <= 51, actual_reject != expected_reject),
                   lambda m: {"length": m.eval(length).as_long(),
                              "complete": z3.is_true(m.eval(complete, model_completion=True))},
                   replay_title)

    returns = select_one(s for s in defs["money_cents"].body if isinstance(s, ast.Return))
    cents = z3.Int("input_cents")
    actual_amount = expression(returns.value, {"number": z3.ToReal(cents) / 100})

    def replay_amount(w):
        value = w["input_cents"]
        text = f"{value // 100}.{value % 100:02d}"
        actual = models.money_cents(text)
        return {"input_yuan": text, "expected": value, "actual": actual, "violated": value != actual}

    amount = verify("B-money-cents", returns.value, source,
                    z3.And(cents >= 1, cents <= 9_999_999, actual_amount != cents),
                    lambda m: {"input_cents": m.eval(cents).as_long()}, replay_amount)
    return {"python": platform.python_version(), "z3": z3.get_version_string(),
            "z3_solver_distribution": importlib.metadata.version("z3-solver"),
            "source_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "properties": [title, amount]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    args = parser.parse_args()
    sys.dont_write_bytecode = True
    print(json.dumps(run(args.project), ensure_ascii=False, indent=2))
