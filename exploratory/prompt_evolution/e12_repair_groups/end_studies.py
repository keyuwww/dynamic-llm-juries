"""Finish the worked-case and expert controls within the one shared credit cap."""
import asyncio,fcntl
from case_memory import main as memory,e
from expert import main as expert

async def main():
    assert (e.OUT/'external/completion.json').exists() or (e.OUT/'external/skipped.json').exists()
    if not (e.OUT/'case-memory/completion.json').exists():await memory()
    if not (e.OUT/'expert/completion.json').exists():await expert()
if __name__=='__main__':
    with (e.OUT/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        asyncio.run(main())
