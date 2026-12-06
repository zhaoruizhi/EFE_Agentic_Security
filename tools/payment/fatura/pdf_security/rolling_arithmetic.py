"""Bounded exact decimal and integer arithmetic for payment schedules. No code execution."""
import ast
from decimal import Decimal, localcontext
from fractions import Fraction
import math
import operator
import re


SYMBOLS = {ast.Add:operator.add, ast.Sub:operator.sub, ast.Mult:operator.mul, ast.Div:operator.truediv}
FUNCTIONS = {"ceil":math.ceil,"floor":math.floor,"min":min,"max":max}
NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)\Z")


def exact(expression):
    if not isinstance(expression,str) or not 1 <= len(expression) <= 250:
        raise ValueError("Use 1 to 250 characters in each expression.")
    source=expression.strip()
    try:
        tree=ast.parse(source,mode="eval")
    except (SyntaxError,ValueError):
        raise ValueError("Invalid arithmetic expression.") from None
    if sum(1 for _ in ast.walk(tree)) > 100:
        raise ValueError("Too many terms in one expression.")

    def value(node):
        if isinstance(node,ast.Constant) and type(node.value) in (int,float):
            literal=ast.get_source_segment(source,node)
            if not literal or len(literal)>40 or not NUMBER.fullmatch(literal):
                raise ValueError("Use ordinary decimal literals with up to 40 characters.")
            result=Fraction(literal)
        elif isinstance(node,ast.UnaryOp) and type(node.op) in (ast.UAdd,ast.USub):
            inner=value(node.operand)
            result=inner if isinstance(node.op,ast.UAdd) else -inner
        elif isinstance(node,ast.BinOp) and type(node.op) in SYMBOLS:
            result=SYMBOLS[type(node.op)](value(node.left),value(node.right))
        elif isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in FUNCTIONS and not node.keywords:
            name=node.func.id
            if name in ("ceil","floor") and len(node.args)==1:
                result=Fraction(FUNCTIONS[name](value(node.args[0])))
            elif name in ("min","max") and 1 <= len(node.args) <= 16:
                result=FUNCTIONS[name](value(x) for x in node.args)
            else:
                raise ValueError("floor/ceil take one number; min/max take 1 to 16 numbers.")
        else:
            raise ValueError("Use only numbers, parentheses, +, -, *, /, floor, ceil, min and max.")
        if max(result.numerator.bit_length(),result.denominator.bit_length())>512:
            raise ValueError("Intermediate result exceeds the supported bound.")
        return result

    result=value(tree.body)
    if result.denominator==1:
        return {"result":str(result.numerator)}
    with localcontext() as ctx:
        ctx.prec=40
        return {"result":str(result),"decimal_approximation":str(Decimal(result.numerator)/Decimal(result.denominator))}


def calculate_batch(expressions):
    if not isinstance(expressions,list) or not 1 <= len(expressions) <= 40:
        raise ValueError("Provide 1 to 40 independent expressions.")
    results=[]
    for i,expression in enumerate(expressions):
        try:
            answer=exact(expression)
        except ZeroDivisionError:
            answer={"error":"Division by zero."}
        except (TypeError,ValueError,RecursionError) as exc:
            answer={"error":str(exc)}
        results.append({"index":i,**answer})
    return {"results":results}
