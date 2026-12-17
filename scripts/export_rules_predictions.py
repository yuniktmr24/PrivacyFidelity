"""Freeze offline rules predictions from source texts only; never copies proposed labels."""
import argparse
import hashlib
import json
from pathlib import Path

from privacyfidelity import __version__
from privacyfidelity.policy_evaluation import FIELDS, Corpus, read_json
from privacyfidelity.policy_rules import analyze_policy, snapshot_from_text

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('corpus', type=Path)
parser.add_argument('output', type=Path)
args = parser.parse_args()
data, corpus_hash = read_json(args.corpus)
corpus = Corpus.model_validate(data)
predictions = {}
reports = {}
for case in corpus.cases:
    snapshot = snapshot_from_text(case.text)
    if snapshot.normalized_text != case.text:
        raise ValueError('Corpus text must already be normalized so offsets remain comparable.')
    report = analyze_policy(snapshot)
    reports[case.id] = report.model_dump(mode='json')
    predictions[case.id] = [dict(id=c.id, start=c.source_span.start, end=c.source_span.end,
                                quote=c.source_span.exact_text,
                                **{name:getattr(c, name) for name in FIELDS}) for c in report.commitments]
args.output.parent.mkdir(parents=True, exist_ok=True)
raw = json.dumps(predictions, indent=2) + '\n'
args.output.write_text(raw)
args.output.with_suffix('.reports.json').write_text(json.dumps(reports, indent=2) + '\n')
args.output.with_suffix('.metadata.json').write_text(json.dumps({
    'software_version':__version__, 'provider':'rules', 'corpus_sha256':corpus_hash,
    'predictions_sha256':hashlib.sha256(raw.encode()).hexdigest(),
    'generation':'Only case.text used for extraction; proposed labels not used as predictions.',
}, indent=2) + '\n')
print(f'Frozen predictions for {len(corpus.cases)} cases; labels require independent review.')
