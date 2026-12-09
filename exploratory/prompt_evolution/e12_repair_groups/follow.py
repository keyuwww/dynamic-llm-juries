"""Post-E12 studies share one credit ledger and deadline."""
import fcntl
from scoped import e,main as scoped
import asyncio

async def main():
    root=e.OUT/'scoped'
    if not (root/'completion.json').exists() and not (root/'skipped.json').exists():await scoped()
    status=e.load(root/'completion.json') if (root/'completion.json').exists() else e.load(e.OUT/'completion.json')
    if 5.94-status['cost']<1.60:
        e.save(e.OUT/'seed-skipped.json',dict(opening_cost=status['cost']));return
    for offset in (100,200):
        if not (e.OUT/f'seed-{offset}'/'completion.json').exists():await e.main(offset)
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        asyncio.run(main())
