"""Reproducible round-specific feedback selection for future search runs."""
import hashlib
import random

POLICY='random_3_wrong_1_correct_unique_pairs_v1'

def select_feedback(rows, benchmark, generation, family, seed):
    material=f'{seed}:{benchmark}:{generation}:{family}'
    rng=random.Random(int.from_bytes(hashlib.sha256(material.encode()).digest()[:8],'big'))
    wrong=sorted((r for r in rows if not r['correct']),key=lambda r:r['item_key'])
    right=sorted((r for r in rows if r['correct']),key=lambda r:r['item_key'])
    rng.shuffle(wrong);rng.shuffle(right)
    chosen=[];seen=set()
    for pool,limit in [(wrong,3),(right,1)]:
        count=0
        for row in pool:
            if row['pair_id'] in seen:continue
            chosen.append(row);seen.add(row['pair_id']);count+=1
            if count==limit:break
    rng.shuffle(chosen)
    return chosen
