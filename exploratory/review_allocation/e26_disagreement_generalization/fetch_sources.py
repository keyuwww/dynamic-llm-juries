"""Download and pin public evaluation data. No model inference."""
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
SOURCES = [('rb2', 'allenai/reward-bench-2'), ('judgebench', 'ScalerLab/JudgeBench')]

def main():
    records = {}
    for name, repo in SOURCES:
        metadata = json.load(urlopen('https://huggingface.co/api/datasets/' + repo, timeout=45))
        revision = metadata['sha']
        files = [r['rfilename'] for r in metadata['siblings'] if r['rfilename'].endswith(('.parquet', '.jsonl'))]
        records[name] = dict(repo=repo, revision=revision, assets=[])
        for filename in files:
            url = f'https://huggingface.co/datasets/{repo}/resolve/{revision}/{filename}'
            data = urlopen(url, timeout=60).read()
            dest = HERE / ('source-' + name + '-' + Path(filename).name)
            dest.write_bytes(data)
            records[name]['assets'].append(dict(url=url, path=dest.name, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data)))
    (HERE/'sources.json').write_text(json.dumps(records, indent=2))
    print({k:[a['path'] for a in v['assets']] for k,v in records.items()})

if __name__ == '__main__':
    main()
