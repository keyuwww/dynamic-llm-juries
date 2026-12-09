"""Grounded, bounded arithmetic. No eval(), exec(), attributes, subscripts or external access."""
import ast,math,operator,re,time
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Pow:operator.pow}
CONSTANTS={0,1,2,4,12,100,365,1000,1000000}
FUNCTIONS={'sqrt':math.sqrt,'log':math.log,'exp':math.exp,'abs':abs,'min':min,'max':max}
def numbers(text):return [float(x.replace(',','')) for x in re.findall(r'[-+]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?',text)]
def arithmetic(expression,bindings):
 if not isinstance(expression,str) or len(expression)>400:raise ValueError('Expression too long')
 tree=ast.parse(expression,mode='eval')
 if len(list(ast.walk(tree)))>100:raise ValueError('Expression too complex')
 def check(v):
  if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>1e300:raise ValueError('Nonfinite or excessive result')
  return float(v)
 def visit(n):
  if isinstance(n,ast.Expression):return visit(n.body)
  if isinstance(n,ast.Constant):
   if isinstance(n.value,bool) or n.value not in CONSTANTS:raise ValueError('Numerical input must use grounded binding, not an arbitrary literal')
   return check(n.value)
  if isinstance(n,ast.Name):
   if n.id not in bindings:raise ValueError('Unknown variable')
   return check(bindings[n.id])
  if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):return check(visit(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1))
  if isinstance(n,ast.BinOp) and type(n.op) in OPS:
   a,b=visit(n.left),visit(n.right)
   if isinstance(n.op,ast.Pow):
    if abs(b)>1000 or (abs(a)>1 and b>0 and b*math.log10(abs(a))>300):raise ValueError('Power exceeds limit')
   return check(OPS[type(n.op)](a,b))
  if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCTIONS and not n.keywords and 1<=len(n.args)<=4:
   args=[visit(a) for a in n.args]
   if n.func.id=='exp' and abs(args[0])>690:raise ValueError('Exponential exceeds limit')
   return check(FUNCTIONS[n.func.id](*args))
  raise ValueError('Unsupported arithmetic syntax')
 return visit(tree)
def grounded_values(quote,allow_units=False):
 vals=numbers(quote)
 if not allow_units:return vals
 low=quote.lower();more=[]
 for v in (vals if len(vals)==1 else []):
  if '%' in low or 'percent' in low:more.append(v/100)
  for word,factor in [('thousand',1000),('million',1000000),('billion',1000000000)]:
   if word in low:more.append(v*factor)
 # These are explicit temporal conversion units, never assumed rates or facts.
 for word,freq in [('monthly',12),('quarterly',4),('semiannual',2),('semi-annual',2),('annually',1),('annual',1)]:
  if re.search(r'(?<![a-z-])'+re.escape(word)+r'(?![a-z])',low):more.append(freq)
 return vals+more

def execute(request,item,allow_unit_conversion=False):
 start=time.perf_counter()
 try:
  bindings={};question_grounded=False
  for name,b in request['bindings'].items():
   if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}',name) or name in FUNCTIONS:raise ValueError('Invalid binding name')
   source={'question':item['question'],'A':item['a'],'B':item['b']}.get(b['source']);quote=b['quote'];value=b['value']
   if source is None or not isinstance(quote,str) or not quote or quote not in source:raise ValueError('Source quote is not exact')
   if isinstance(value,bool) or not isinstance(value,(float,int)) or not any(math.isclose(value,n,rel_tol=1e-9,abs_tol=1e-9) for n in grounded_values(quote,allow_unit_conversion)):raise ValueError('Binding value not present in quote; perform conversions explicitly')
   bindings[name]=value;question_grounded|=b['source']=='question'
  if not bindings or not question_grounded:raise ValueError('At least one question-grounded numerical binding is required')
  result=arithmetic(request['expression'],bindings);claimed=request.get('claimed_value');claimquote=request.get('claim_quote','');claimsource=request.get('claim_source')
  if claimed is not None:
   source={'A':item['a'],'B':item['b']}.get(claimsource)
   if source is None or not claimquote or claimquote not in source or not any(math.isclose(claimed,n,rel_tol=1e-9,abs_tol=1e-9) for n in grounded_values(claimquote,allow_unit_conversion)):raise ValueError('Claimed value not grounded in candidate quote')
  return dict(valid=True,result=result,claimed_value=claimed,absolute_difference=abs(result-claimed) if claimed is not None else None,relative_difference=abs(result-claimed)/max(abs(result),1e-9) if claimed is not None else None,conditional=True,unit_conversion_enabled=allow_unit_conversion,warning='Execution verifies arithmetic conditional on the supplied formula and source inputs, not formula relevance or premise truth.',cpu_seconds=time.perf_counter()-start)
 except Exception as err:return dict(valid=False,error=type(err).__name__,reason=str(err),cpu_seconds=time.perf_counter()-start)
if __name__=='__main__':
 item={'question':'Purchase price $100, sale price $110, dividend $5.','a':'Return is 10%.','b':'Return is 15%.'};r={'bindings':{'p':{'value':100,'source':'question','quote':'$100'},'s':{'value':110,'source':'question','quote':'$110'},'d':{'value':5,'source':'question','quote':'$5'}},'expression':'(s-p+d)/p*100','claimed_value':15,'claim_source':'B','claim_quote':'15%'}
 assert execute(r,item)['result']==15
 bad={**r,'bindings':{**r['bindings'],'d':{'value':6,'source':'question','quote':'$5'}}};assert not execute(bad,item)['valid']
 for expr in ['__import__("os").system("echo bad")','p.__class__','[p][0]','2**1000000','p*0.05','exp(1000)']:
  try:arithmetic(expr,{'p':100})
  except Exception:pass
  else:raise AssertionError('Unsafe or ungrounded expression accepted: '+expr)
 assert arithmetic('p*(1+r/100)**n',{'p':100,'r':8,'n':10})>200
 print('Grounding, conversion, arithmetic and adversarial expression checks passed.')
