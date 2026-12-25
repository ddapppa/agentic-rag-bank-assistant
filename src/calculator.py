"""Kalkulator untuk agen. Hanya menerima angka dan operasi dasar, bukan kode Python sembarangan."""

import ast
import operator
import re

OPERATORS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
             ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCTIONS = {"min": min, "max": max, "round": round}
MAX_LENGTH = 200
PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%")
THOUSANDS = re.compile(r"(?<![\d.])[1-9]\d{0,2}(?:\.\d{3})+(?![\d.])")      # 1.500.000 atau 1.500


class CalculationError(ValueError):
    """Pesannya dikirim kembali ke LLM supaya ia bisa memperbaiki ekspresinya."""


def calculate(expression: str) -> float:
    """Menghitung ekspresi seperti "0.02 * 30000000" atau "min(4% * 2000000, 75000)"."""
    if len(expression) > MAX_LENGTH:
        raise CalculationError("Ekspresinya terlalu panjang. Pecah menjadi beberapa hitungan.")
    ambiguous = THOUSANDS.search(expression)
    if ambiguous:
        raise CalculationError(f"{ambiguous.group(0)} tidak jelas. Tulis angka tanpa titik ribuan, titik hanya untuk desimal.")
    try:
        tree = ast.parse(PERCENT.sub(r"(\1/100)", expression), mode="eval")
        return float(_evaluate(tree.body))
    except CalculationError:
        raise
    except ZeroDivisionError as error:
        raise CalculationError("Tidak bisa membagi dengan nol.") from error
    except (SyntaxError, TypeError, ValueError, OverflowError) as error:
        raise CalculationError("Ekspresi tidak dikenali. Pakai angka, + - * / ( ), min, max, atau round.") from error


def format_number(value: float) -> str:
    return f"{value:.15g}"


def _evaluate(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_evaluate(node.left), _evaluate(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in OPERATORS:
        return OPERATORS[type(node.op)](_evaluate(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS and not node.keywords:
        return FUNCTIONS[node.func.id](*(_evaluate(argument) for argument in node.args))
    raise CalculationError("Hanya boleh angka, + - * / ( ), min, max, dan round. Pakai titik untuk desimal.")
