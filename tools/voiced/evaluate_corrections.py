"""Evaluate labelled ASR transcripts with optional local PyCorrector models.

Input JSONL: {"raw_text":"赵赵我在哪里", "reference":"找找我在哪里"}.
This measures text correction, not acoustic ASR accuracy.
"""
import argparse
import json
import time
from pathlib import Path

from asr_metrics import edit_distance
from correction_backend import PyCorrectorBackend
from transcript import Corrector, compact


def evaluate(rows, corrector):
    results = []
    totals = dict(samples=0, reference_chars=0, raw_errors=0, corrected_errors=0,
                  exact_before=0, exact_after=0, originally_correct=0, harmful_edits=0, backend_errors=0)
    for row in rows:
        reference = row.get('reference')
        if not isinstance(reference, str) or not compact(reference):
            raise ValueError('every evaluation sample needs a nonempty human reference')
        raw = row.get('raw_text')
        if not isinstance(raw, str):
            raise ValueError('missing raw_text')
        start = time.perf_counter()
        result = corrector.process(raw)
        elapsed = time.perf_counter()-start
        target, original, corrected = compact(reference), compact(result['command_raw']), compact(result['text'])
        before, after = edit_distance(target, original), edit_distance(target, corrected)
        totals['samples'] += 1; totals['reference_chars'] += len(target)
        totals['raw_errors'] += before; totals['corrected_errors'] += after
        totals['exact_before'] += before == 0; totals['exact_after'] += after == 0
        totals['originally_correct'] += before == 0
        totals['harmful_edits'] += before == 0 and after > 0
        totals['backend_errors'] += bool((result.get('correction_proposal') or {}).get('error'))
        results.append({**result, 'reference': reference, 'before_errors': before,
                        'after_errors': after, 'seconds': elapsed})
    count = totals['reference_chars']
    return dict(metrics={**totals, 'cer_before': totals['raw_errors']/count if count else None,
                         'cer_after': totals['corrected_errors']/count if count else None}, samples=results,
                known_rules_enabled=bool(corrector.rules),
                scope='labelled text correction; not a microphone/ASR model accuracy benchmark')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('samples'); parser.add_argument('--output', required=True)
    parser.add_argument('--backend', choices=('none', 'macbert', 'kenlm'), default='none')
    parser.add_argument('--model'); parser.add_argument('--name', default='小白')
    parser.add_argument('--no-known-rules', action='store_true', help='measure backend without confirmed regression overrides')
    args = parser.parse_args()
    backend = None if args.backend == 'none' else PyCorrectorBackend(args.backend, args.model)
    corrector = Corrector(args.name, backend=backend, known_rules=not args.no_known_rules)
    rows = [json.loads(line) for line in Path(args.samples).read_text(encoding='utf-8').splitlines() if line.strip()]
    report = evaluate(rows, corrector)
    with Path(args.output).open('x', encoding='utf-8') as file:
        json.dump(report, file, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps(report['metrics'], ensure_ascii=False))
    if report['metrics']['backend_errors']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
