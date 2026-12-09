"""Interpret a tiny arithmetic-only Python-looking DSL; never eval/exec Python.
No calls, imports, attributes, indexing, control flow, IO or arbitrary code.
"""
import ast,re
from decimal import Decimal as D,ROUND_HALF_UP
def run_arithmetic_block(code,allowed_numbers):
 assert len(code)<=4000;tree=ast.parse(code,mode='exec');assert len(tree.body)<=12 and sum(1 for _ in ast.walk(tree))<=200;variables={};used=[]
 def calc(node,depth=0):
  assert depth<=20
  if isinstance(node,ast.Constant) and type(node.value) in [int,float]:
   value=D(str(node.value));assert value.is_finite() and abs(value)<=D('1e12');assert value in allowed_numbers;used.append(str(value))
  elif isinstance(node,ast.Name):assert node.id in variables;value=variables[node.id]
  elif isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.USub,ast.UAdd)):value=(-1 if isinstance(node.op,ast.USub) else 1)*calc(node.operand,depth+1)
  elif isinstance(node,ast.BinOp):
   a,b=calc(node.left,depth+1),calc(node.right,depth+1)
   if isinstance(node.op,ast.Add):value=a+b
   elif isinstance(node.op,ast.Sub):value=a-b
   elif isinstance(node.op,ast.Mult):value=a*b
   elif isinstance(node.op,ast.Div):value=a/b
   else:raise ValueError('Unsupported arithmetic operation')
  else:raise ValueError('Unsupported expression')
  assert value.is_finite() and abs(value)<D('1e15');return value
 result=None
 for statement in tree.body:
  if isinstance(statement,ast.Assign):
   assert len(statement.targets)==1 and isinstance(statement.targets[0],ast.Name);name=statement.targets[0].id;assert re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,31}',name);variables[name]=calc(statement.value);result=None
  elif isinstance(statement,ast.Expr):result=calc(statement.value)
  else:raise ValueError('Unsupported statement')
 assert result is not None;return result,used
def python_block(decoded):
 # GPT-OSS may put a raw-code recipient in the channel header; the stock parser
 # does not surface this variant as a final JSON verdict or structured ToolCall.
 matches=list(re.finditer(r'<\|start\|>assistant(?P<header>[^<]*)<\|channel\|>(?P<channel>[^<]*)<\|message\|>(?P<body>.*?)<\|call\|>',decoded,re.S));matches=[m for m in matches if re.search(r'(?:^|\s)to=python(?:\s|$)',m['header']+' '+m['channel'])];assert len(matches)==1;return matches[0]['body'].strip()
def choose_scalar(value,a,b):
 parsed=[]
 for text in [a,b]:
  match=re.fullmatch(r'The answer is (-?\d+(?:\.\d+)?)(%?)\.',text);assert match;digits=len(match[1].split('.')[1]) if '.' in match[1] else 0;parsed.append((D(match[1]),D(10)**(-digits),match[2]))
 assert parsed[0][2]==parsed[1][2];flags=[value.quantize(precision,rounding=ROUND_HALF_UP)==v for v,precision,unit in parsed];assert sum(flags)==1;return int(flags[0])
