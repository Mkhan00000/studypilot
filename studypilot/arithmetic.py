"""Check the sums a language model writes, because models are bad at arithmetic.

Found with the live Groq model: an exam question worked out "0.8 + 1.8 - 0.2 = 2.0" and
marked 2.0 as the right answer. It is 2.4. Python can check this for free and is never
wrong, so a question with a wrong sum is thrown away before a student sees it.

Only plain numbers are checked. Anything with letters or functions in it is skipped, since
refusing a good question is a smaller problem than guessing what "2w + 1" means.
"""

from __future__ import annotations

import ast
import math
import operator
import re

_SYMBOLS = str.maketrans({
    "×": "*", "·": "*", "⋅": "*", "∗": "*", "÷": "/", "−": "-", "–": "-", "\u2011": "-",
    "≈": "=", "≃": "=", "≅": "=", "²": "^2", "³": "^3", "\u00a0": " ", "\u202f": " ",
    "\u2009": " ", "…": " ", "$": "", "£": "", "€": "",
})
_SIDE = r"[-+]?[\d(][\d. \t+\-*/()^%]*"
_CHAIN = re.compile(rf"(?<![\w.]){_SIDE}(?:=[ \t]*{_SIDE})+")
# "sqrt(9 + 7) = 4" and "70% of 200 = 140": the first number is not the whole left side.
_PART_OF_MORE = re.compile(
    r"(?:√|sqrt|root of|log|ln|exp|sigmoid|relu|tanh|abs|max|min|(?:%|percent|half|third|quarter|mean|average) of)\s*$",
    re.IGNORECASE,
)
_PLAIN = re.compile(r"[-+]?\d+(?:\.(\d+))?%?$")
_OPERATIONS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def wrong_sum(text: str) -> str | None:
    """The first wrong sum, such as "0.8+1.8-0.2 is 2.4, not 2.0". None when all are right."""
    for chain in _chains(text):
        for left, right in zip(chain, chain[1:], strict=False):
            if left is None or right is None or (_PLAIN.match(left) and _PLAIN.match(right)):
                continue
            if not _agree(left, right):
                return f"{left} is {_value(left):.4g}, not {right}"
    return None


def contradicts_working(answer: str, working: str) -> bool:
    """True when `answer` is a number that none of the calculations in `working` arrives at.

    The live model once calculated 0.82 and then marked 0.78 as the right option.
    """
    number = re.match(r"\s*[$£€]?\s*([-−+]?\d+(?:\.\d+)?\s*%?)(?![\w.])", answer.replace(",", ""))
    chains = [chain for chain in _chains(working)
              if any(side and not _PLAIN.match(side) for side in chain)]
    if not number or not chains:
        return False
    wanted = number[1].translate(_SYMBOLS).replace(" ", "")
    return not any(side and _agree(side, wanted) for chain in chains for side in chain)


def _chains(text: str) -> list[list[str | None]]:
    """Every "a = b = c" made of numbers. A side that cannot be calculated becomes None."""
    text = _tidy(text)
    chains = []
    for match in _CHAIN.finditer(text):
        # "= 0.52 (approximately)": the bracket opens a remark, not a part of the sum.
        chain = re.sub(r"\s+\(?\s*$", "", match.group())
        sides: list[str | None] = [side.strip() for side in chain.split("=")]
        before, after = text[:match.start()].rstrip(), text[match.start() + len(chain):]
        # In "w + 3 = 5" the 3 is only part of the left side.
        starts_with_sign = sides[0][0] in "+-" and re.search(r"[\w)]$", before)
        if starts_with_sign or re.search(r"[-+*/^(|]$", before) or _PART_OF_MORE.search(before):
            sides[0] = None
        if re.match(r"[\w^(|]|\s*[*/^|]|\s*x\s", after):  # "= 2w", "= 2 x w"
            sides[-1] = None
        chains.append([side if side and _value(side) is not None else None for side in sides])
    return chains


def _tidy(text: str) -> str:
    text = text.translate(_SYMBOLS)
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)  # 40,000
    text = re.sub(r"(?<=\d)\.{3}", "", text)  # 0.818...
    text = re.sub(r"(?<=[\d)])\s*\*\*\s*(?=[\d(-])", "^", text).replace("**", " ")  # power, bold
    text = re.sub(r"(?<=[\d)%])\s*x\s*(?=[\d(.-])", " * ", text)  # 3 x 4
    return re.sub(r"\.(?=\s|$)", ";", text)  # the end of a sentence


def _value(side: str) -> float | None:
    """Calculate "0.8 + 1.8 - 0.2" without ever running it as code."""
    try:
        value = _calculate(ast.parse(side.replace("%", "").replace("^", "**").strip(), mode="eval").body)
        return value if math.isfinite(value) else None
    except (SyntaxError, ValueError, TypeError, ArithmeticError, RecursionError, MemoryError):
        return None


def _calculate(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return float(node.value)
    if isinstance(node, ast.UnaryOp):
        return _OPERATIONS[type(node.op)](_calculate(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
        left, right = _calculate(node.left), _calculate(node.right)
        result = _OPERATIONS[type(node.op)](left, right)
        if isinstance(result, float):  # a negative number to the power 0.5 is not one
            return result
    raise ValueError("not a plain sum")


def _agree(left: str, right: str) -> bool:
    a, b = _value(left), _value(right)
    if _same(a, b, left, right):
        return True
    # "45 / 50 = 90%" is right too.
    return ("%" in left + right) and (_same(a * 100, b, left, right) or _same(a, b * 100, left, right))


def _same(a: float, b: float, left: str, right: str) -> bool:
    """Equal, allowing the rounding that the shorter number shows: 0.8182 and 0.82 agree."""
    for value, plain, shown in ((a, b, _PLAIN.match(right)), (b, a, _PLAIN.match(left))):
        if shown:
            unit = 10 ** -len(shown[1] or "")
            if abs(value - plain) <= unit / 2 + 1e-9 or abs(math.trunc(value / unit) * unit - plain) < 1e-9:
                return True
    both_sums = not _PLAIN.match(left) and not _PLAIN.match(right)
    return both_sums and abs(a - b) <= 0.01 * max(abs(a), abs(b)) + 1e-9
