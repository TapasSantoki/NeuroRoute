"""Bounded decimal arithmetic. Only numeric literals and arithmetic nodes are interpreted."""
import ast
import operator
import re
from decimal import Decimal, DecimalException, Underflow, localcontext

NUMBER = r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)"
CONVERSION = re.compile(rf"({NUMBER})\s*([a-z]+)\s+(?:to|in)\s+([a-z]+)", re.I)
UNITS = {
    "mm": ("length", 1), "cm": ("length", 10), "m": ("length", 1000), "km": ("length", 1000000),
    "s": ("time", 1), "min": ("time", 60), "h": ("time", 3600),
    "g": ("mass", 1), "kg": ("mass", 1000),
}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow}


def expression(question):
    body = re.sub(r"^(?:what is|how much is|calculate|convert)\s+", "", question.strip(), flags=re.I)
    return body.removesuffix("?").strip().lower()


def requested(question):
    body = expression(question)
    if CONVERSION.fullmatch(body):
        return True
    numeric = re.sub(r"\bof\b", "", body)
    if re.fullmatch(r"[0-9.\s+*/^()%\-]+", numeric) and re.search(r"[0-9]", numeric):
        return True
    # Explicit requests with code-like syntax stay local and fail the grammar check.
    # Narrative questions containing numbers still go through the learned router.
    return bool(re.match(r"^calculate\s+", question, re.I) and
                re.search(r"[(){}\[\]_;'\"]", body))


def calculate(question):
    body = expression(question)
    if len(body) > 160:
        raise ValueError("Expression exceeds 160 characters.")
    try:
        with localcontext() as context:
            context.prec, context.Emax, context.Emin = 28, 50, -50
            context.traps[Underflow] = True
            conversion = CONVERSION.fullmatch(body)
            unit = ""
            if conversion:
                number, source, target = conversion.groups()
                if source not in UNITS or target not in UNITS or UNITS[source][0] != UNITS[target][0]:
                    raise ValueError("Unsupported or incompatible units.")
                value = Decimal(number) * UNITS[source][1] / UNITS[target][1]
                unit = " " + target
            else:
                body = re.sub(r"(%)[ ]*of\b", r"\1*", body)
                body = re.sub(rf"({NUMBER})%(?!\s*[.0-9(])", r"(\1/100)", body).replace("^", "**")
                if not re.fullmatch(r"[0-9. +*/()\-]+", body):
                    raise ValueError("Use decimal numbers and supported arithmetic operators.")
                tree = ast.parse(body, mode="eval")
                if sum(1 for _ in ast.walk(tree)) > 80:
                    raise ValueError("Too many operations.")

                def visit(node):
                    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
                        return +Decimal(ast.get_source_segment(body, node))
                    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
                        operand = visit(node.operand)
                        return -operand if isinstance(node.op, ast.USub) else operand
                    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
                        left, right = visit(node.left), visit(node.right)
                        if isinstance(node.op, ast.Pow) and (abs(right) > 32 or right != right.to_integral_value()):
                            raise ValueError("Use an integer exponent between -32 and 32.")
                        return OPS[type(node.op)](left, right)
                    raise ValueError("Unsupported expression.")
                value = visit(tree.body)
            return format(value.normalize(), "f") + unit
    except (SyntaxError, DecimalException) as exc:
        raise ValueError("Invalid arithmetic or numeric limit exceeded.") from exc
