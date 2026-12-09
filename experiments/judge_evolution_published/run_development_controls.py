"""Add matched original-120B development references after frozen pilot completion.

No prompt mutation or reselection. Shares exact-request cache and $30 total cap.
"""
import asyncio
import fcntl
import json
import time
import single_answer_search as s


async def main():
    out=s.DEFAULT_OUT
    manifest=json.loads((out/'manifest.json').read_text())
    s.check_manifest(manifest)
    status=json.loads((out/'run_status.json').read_text())
    if not status['complete']:
        raise RuntimeError('Original experiment must finish before supplemental controls')
    engine=s.Engine(out,manifest['budget'])
    await engine.init()
    s.dump(out/'development_controls_status.json',dict(complete=False,started=time.time(),
           purpose='Matched original-120B dashed references; no mutation or reselection'))
    for b in s.BENCHES:
        for phase in ('search','validation'):
            items=[x for x in manifest['parts'][phase] if x['bench']==b]
            await s.evaluate(engine,manifest,s.original(manifest),items,phase,f'{b}_baseline','gpt-oss-120b')
    # Retain original completion record and record the explicitly requested supplement.
    if not (out/'run_status_before_development_controls.json').exists():
        s.dump(out/'run_status_before_development_controls.json',status)
    status.update(calls=len(engine.saved),cost=engine.spent,supplemental_development_controls=True,
                  supplemented_at=time.time())
    s.dump(out/'run_status.json',status)
    s.dump(out/'development_controls_status.json',dict(complete=True,calls_added=144,
           total_calls=len(engine.saved),total_cost=engine.spent,finished=time.time()))
    print(f'CONTROLS COMPLETE total_calls={len(engine.saved)} total_cost=${engine.spent:.4f}',flush=True)


if __name__=='__main__':
    with (s.DEFAULT_OUT/'process.lock').open('a+') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        asyncio.run(main())
