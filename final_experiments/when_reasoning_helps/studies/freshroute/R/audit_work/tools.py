import json,sys
for name in sys.argv[1:]:
    print('=====',name)
    for l in open(f'out/{name}.jsonl'):
        try: d=json.loads(l)
        except: continue
        if d.get('type')=='tool_execution_start':
            a=d.get('args') or d.get('input') or {}
            t=d.get('toolName') or d.get('name')
            s=a.get('command') or a.get('path') or json.dumps(a)[:200]
            if t=='write': s=a.get('path')+'  ['+str(len(a.get('content','')))+' chars]'
            print(t,'|',s[:600].replace('\n','\\n '))
