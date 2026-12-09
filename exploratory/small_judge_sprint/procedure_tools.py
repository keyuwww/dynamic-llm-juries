"""Bounded Decimal arithmetic for checking short procedure records, never Python eval."""
import ast
from decimal import Decimal as D,ROUND_HALF_UP

def arithmetic(expression):
 tree=ast.parse(expression,mode='eval');assert sum(1 for _ in ast.walk(tree))<=120
 def run(node,depth=0):
  assert depth<=20
  if isinstance(node,ast.Expression):return run(node.body,depth+1)
  if isinstance(node,ast.Constant) and type(node.value) in [int,float]:value=D(str(node.value))
  elif isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):value=(-1 if isinstance(node.op,ast.USub) else 1)*run(node.operand,depth+1)
  elif isinstance(node,ast.BinOp):
   a,b=run(node.left,depth+1),run(node.right,depth+1)
   if isinstance(node.op,ast.Add):value=a+b
   elif isinstance(node.op,ast.Sub):value=a-b
   elif isinstance(node.op,ast.Mult):value=a*b
   elif isinstance(node.op,ast.Div):value=a/b
   else:raise ValueError('Unsupported arithmetic operator')
  else:raise ValueError('Unsupported expression node')
  assert value.is_finite() and abs(value)<D('1e15');return value
 return run(tree)

def rounded(expression):return arithmetic(expression).quantize(D('.01'),rounding=ROUND_HALF_UP)
