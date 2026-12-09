"""Execute pre-frozen learned AlpacaFarm comparators even when policy retains C0."""
import asyncio,json
from pathlib import Path
import run_published as r
async def main():
 r.base.OUT=r.OUT;m=json.loads((r.OUT/'manifest.json').read_text());f=json.loads((r.OUT/'diagnostic_frozen_alpacafarm.json').read_text());status=json.loads((r.OUT/'run_status.json').read_text());assert status['complete'];engine=r.base.Engine(15);await engine.init()
 for model in r.MODELS:
  for c in f['winners'].values():await r.evaluate(engine,c,m['parts']['alpacafarm/test'],model,'diagnostic_test')
 r.dump(r.OUT/'run_status.json',dict(complete=True,completed_unique_calls=len(engine.saved),known_cost=engine.spent,failures=engine.failures,finished=__import__('time').time(),diagnostics_complete=True));print('DIAGNOSTICS COMPLETE',len(engine.saved),engine.spent,flush=True)
if __name__=='__main__':asyncio.run(main())
