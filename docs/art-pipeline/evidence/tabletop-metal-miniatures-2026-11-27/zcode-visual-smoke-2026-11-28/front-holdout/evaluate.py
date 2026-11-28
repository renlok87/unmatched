import hashlib
import json
from pathlib import Path
import sys


here = Path(__file__).resolve().parent
expected = json.loads((here / 'ground-truth.json').read_text(encoding='utf-8'))
response = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'))
assert response['status'] == 'ok'
actual = {item['id']: item for item in response['concepts']}
assert len(actual) == len(response['concepts']) and actual.keys() == expected['items'].keys()

results = {}
dimensions = ('S', 'C', 'Q', 'P')
for key, baseline in expected['items'].items():
    source = Path(baseline['source'])
    assert hashlib.sha256(source.read_bytes()).hexdigest() == baseline['sha256'], source
    card = json.loads(Path(baseline['card']).read_text(encoding='utf-8'))
    assert (card['score'], card['verdict']) == (baseline['score'], baseline['verdict'])
    item = actual[key]
    values = [item[dim] for dim in dimensions]
    assert all(type(value) in (float, int) and value in (0, 0.5, 1, 1.5, 2) for value in values)
    assert item['C'] == 1.5
    assert item['evidence'].keys() == {'silhouette', 'relief', 'anchorsAndTone'}
    assert all(isinstance(text, str) and text.strip() for text in item['evidence'].values())
    calculated = round(10 * sum(values) / 8, 1)
    verdict = 'return_to_stage_1' if min(values) < 1 or calculated < 8 else 'pass'
    assert (item['score'], item['verdict']) == (calculated, verdict)
    error = round(abs(calculated - baseline['score']), 2)
    results[key] = {
        'expectedScore': baseline['score'], 'observedScore': calculated, 'absoluteError': error,
        'expectedVerdict': baseline['verdict'], 'observedVerdict': verdict,
        'passed': error <= expected['tolerance'] and verdict == baseline['verdict'],
    }
ref = expected['qualityReference']
assert hashlib.sha256(Path(ref['source']).read_bytes()).hexdigest() == ref['sha256']
passed = all(item['passed'] for item in results.values())
print(json.dumps({'scope': expected['scope'], 'passed': passed, 'cases': results}, indent=2))
sys.exit(0 if passed else 1)
