"""Compare the unedited reviewer response with the frozen visual calibration key."""
import json
import math
import sys
from pathlib import Path


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('Duplicate JSON key')
    return obj


def exact_keys(obj, fields):
    return isinstance(obj, dict) and set(obj) == set(fields.split())


def numeric_between(value, low, high):
    return type(value) in (int, float) and math.isfinite(value) and low <= value <= high


def observation(text):
    return isinstance(text, str) and len(text.strip()) >= 12


def compare(key, data):
    if exact_keys(data, 'status missing') and data['status'] == 'missing_images':
        return {'result': 'fail', 'reason': 'reviewer reported inaccessible images', 'missing': data['missing']}
    if not exact_keys(data, 'status concepts blind') or data['status'] != 'ok':
        raise ValueError('Response must have status, concepts and blind')
    expected = key['conceptExpected']
    concepts = data['concepts']
    if not isinstance(concepts, list) or len(concepts) != len(expected):
        raise ValueError('Wrong number of concept results')
    cases = {}
    for record in concepts:
        if not exact_keys(record, 'id S C Q P score verdict observations'):
            raise ValueError('Unexpected concept fields')
        identifier = record['id']
        if not isinstance(identifier, str) or identifier not in expected or identifier in cases:
            raise ValueError('Unexpected or repeated concept ID')
        dimensions = [record[name] for name in 'SCQP']
        if not all(numeric_between(v, 0, 2) and v * 2 in range(5) for v in dimensions):
            raise ValueError('Concept scores require half-points from 0 to 2')
        if identifier in {'B17', 'F42'} and record['C'] != 1.5:
            raise ValueError('C must be 1.5 on a single front view')
        score = round(sum(dimensions) * 10 / 8, 1)
        verdict = 'return_to_stage_1' if min(dimensions) < 1 or score < 8 else 'pass'
        if not numeric_between(record['score'], 0, 10) or record['score'] != score or record['verdict'] != verdict:
            raise ValueError('The reported concept score or verdict does not match the rubric')
        notes = record['observations']
        if not isinstance(notes, list) or len(notes) != 2 or not all(observation(note) for note in notes):
            raise ValueError('Two observable details required per concept')
        delta = round(score - expected[identifier]['score'], 1)
        agreement = verdict == expected[identifier]['verdict']
        cases[identifier] = {'score': score, 'error': delta, 'verdict': verdict, 'verdictAgrees': agreement,
                             'passesControl': abs(delta) <= key['maxAbsoluteScoreError'] and agreement}

    blind = data['blind']
    if not exact_keys(blind, 'U V winner uDefect vDefect reason'):
        raise ValueError('Unexpected fields in the blind comparison')
    means = {}
    for variant in ('U', 'V'):
        scores = blind[variant]
        if not isinstance(scores, list) or len(scores) != 5 or not all(numeric_between(v, 0, 10) for v in scores):
            raise ValueError('Five comparison scores from 0 to 10 required per variant')
        means[variant] = sum(scores) / len(scores)
    if not all(observation(blind[field]) for field in ('uDefect', 'vDefect', 'reason')):
        raise ValueError('Localized comparison defects and a choice rationale are required')
    winner = 'tie' if math.isclose(means['U'], means['V']) else max(means, key=means.get)
    if winner != blind['winner']:
        raise ValueError('Comparison winner does not match the reported equal-weight scores')
    blind_agrees = winner == key['blindExpected']
    numeric_passed = blind_agrees and all(case['passesControl'] for case in cases.values())
    return {'result': 'requires_visual_readback' if numeric_passed else 'fail', 'concepts': cases,
            'blind': {'means': means, 'winner': winner, 'winnerAgrees': blind_agrees}}


def main():
    folder = Path(__file__).resolve().parent
    key = json.loads((folder / 'ground-truth.json').read_text(encoding='utf-8'))
    try:
        data = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'), object_pairs_hook=unique_object)
        result = compare(key, data)
    except ValueError as error:
        result = {'result': 'fail', 'reason': str(error)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result['result'] == 'fail')


if __name__ == '__main__':
    sys.exit(main())
