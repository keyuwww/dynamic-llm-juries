"""Offline split guard for single-answer VERDICTS items; no model calls.

Input rows use the tinker_pool.data.load_verdicts_items schema plus `bench`.
Use components BEFORE sampling, and assert_disjoint BEFORE executing a run.
"""
import hashlib
import unicodedata
from collections import defaultdict


def normalize(text):
    if not isinstance(text, str):
        raise ValueError('Expected text, not a missing or structured value')
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def fingerprints(item):
    """Include every user/assistant turn, not just the target answer.

    Do not remove numbers, signs, or punctuation: those can change correctness.
    Even short repeated answers link rows; no length-based exception.
    """
    bench = item.get('bench')
    qid = item.get('qid')
    conv = item.get('conv')
    if not bench or qid is None or not str(qid).strip() or not conv:
        raise ValueError('Every row needs bench, canonical qid, and full conv')
    keys = {('conversation', str(bench), str(qid))}
    users = assistants = 0
    for message in conv:
        role = message['role']
        if role not in ('user', 'assistant'):
            continue
        value = normalize(message['content'])
        if not value:
            raise ValueError('Empty question or answer')
        kind = 'question' if role == 'user' else 'answer'
        keys.add((kind, hashlib.sha256(value.encode()).hexdigest()))
        users += role == 'user'
        assistants += role == 'assistant'
    if not users or not assistants or conv[-1]['role'] != 'assistant':
        raise ValueError('Expected complete question/answer history ending in answer')
    # References remain hidden from judges, but also belong to this content audit.
    if item.get('ref'):
        value = normalize(item['ref'])
        if value:
            keys.add(('answer', hashlib.sha256(value.encode()).hexdigest()))
    return keys


def components(items):
    """Return row-index groups linked transitively by source or repeated text.

    Call once on BOTH benchmarks combined so cross-benchmark duplicates link too.
    Canonicalize source qid aliases upstream; cid is a candidate conversation ID
    and must not substitute for the shared source-question identifier.
    """
    parent = list(range(len(items)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {}
    for i, item in enumerate(items):
        for key in fingerprints(item):
            if key in seen:
                parent[root(i)] = root(seen[key])
            else:
                seen[key] = i
    groups = defaultdict(list)
    for i in range(len(items)):
        groups[root(i)].append(i)
    return list(groups.values())


def assert_disjoint(parts):
    """Accept {phase: [items from both benchmarks]}; fail on any shared key."""
    seen = {}
    for phase, items in parts.items():
        for item in items:
            for key in fingerprints(item):
                if key in seen and seen[key] != phase:
                    raise ValueError(f'Cross-partition leakage: {key[0]} in {seen[key]} and {phase}')
                seen[key] = phase
    return {'passed': True, 'counts': {p: len(v) for p, v in parts.items()},
            'checks': ['source conversation', 'normalized questions',
                       'all answer-history turns', 'available references']}
