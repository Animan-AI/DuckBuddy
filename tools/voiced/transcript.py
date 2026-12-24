"""Auditable ASR correction: optional library backend plus confirmed regression overrides."""
import json
from pathlib import Path
import re

PUNCT = re.compile(r'[\s，,。.！!？?、~～…:：;；]+')
PROTECTED = re.compile(r'不要|不用|不能|不许|别|不|没|停止|取消|左|右|[+−-]?[0-9]+(?:\.[0-9]+)?|[零〇一二两三四五六七八九十百千万]+')
DEFAULT_RULES = ({'heard': '赵赵我在哪里', 'intended': '找找我在哪里',
                  'source': 'user_report_20261108'},)


def compact(text):
    # A decimal point is part of a quantity, not sentence punctuation.
    return ''.join(ch for i,ch in enumerate(text) if not PUNCT.fullmatch(ch) or (
        ch=='.' and i>0 and i+1<len(text) and text[i-1].isdigit() and text[i+1].isdigit()))


def protected_signature(text):
    return [(m.start(), m.group()) for m in PROTECTED.finditer(compact(text))]


class Corrector:
    def __init__(self, name, aliases=(), path=None, *, backend=None, known_rules=True, isolated_aliases=()):
        self.name = name
        self.aliases = tuple(aliases)
        self.isolated_aliases = frozenset(isolated_aliases)
        self.rules = {}
        self.backend = backend
        rules = list(DEFAULT_RULES) if known_rules else []
        if path:
            data = json.loads(Path(path).expanduser().read_text(encoding='utf-8'))
            if not isinstance(data, dict) or data.get('schema') != 1 or not isinstance(data.get('utterances'), list):
                raise ValueError('correction file needs schema=1 and utterances list')
            rules.extend(data['utterances'])
        for rule in rules:
            if not isinstance(rule, dict) or any(not isinstance(rule.get(k), str) or not rule[k].strip()
                                                for k in ('heard', 'intended')):
                raise ValueError('correction requires nonempty heard/intended text')
            heard, intended = compact(rule['heard']), compact(rule['intended'])
            if protected_signature(heard) != protected_signature(intended):
                raise ValueError('correction must preserve negation, direction and quantities')
            if heard in self.rules and self.rules[heard]['intended'] != rule['intended']:
                raise ValueError('ambiguous correction for the same utterance')
            self.rules[heard] = {**rule, 'source': rule.get('source', 'configured_exact_utterance')}

    def process(self, text):
        # Retain the existing persona name/alias semantics; do not invent new fuzzy wake names.
        names = (self.name, *self.aliases)
        # A short name can have a distinct transcription in isolation.
        # Never remove such a homophone from the middle of a request.
        isolated = bool(self.isolated_aliases) and compact(text) in self.isolated_aliases
        named = isolated or any(name in text for name in names if name)
        rest = "" if isolated else text
        for name in sorted(set(names), key=len, reverse=True):
            if name:
                rest = rest.replace(name, '')
        rest = rest.strip(' ，,。.！!？?、~～')
        rule = self.rules.get(compact(rest))
        corrected = rule['intended'] if rule else rest
        edits = [] if not rule or corrected == rest else [dict(before=rest, after=corrected,
                      method='exact_utterance', source=rule['source'])]
        proposal = None
        if not rule and self.backend is not None and rest:
            try:
                candidate = self.backend.correct(rest)
                if not isinstance(candidate, str) or not candidate.strip():
                    raise ValueError('empty or invalid correction output')
                accepted = protected_signature(rest) == protected_signature(candidate)
                proposal = dict(backend=self.backend.name, text=candidate, accepted=accepted,
                                reason=None if accepted else 'changed negation, direction or quantity')
                if accepted and candidate != rest:
                    corrected = candidate
                    edits.append(dict(before=rest, after=candidate, method=self.backend.name))
            except Exception as e:
                # A failed optional corrector must not silence the ASR worker.
                proposal = dict(backend=self.backend.name, accepted=False,
                                error=f'{type(e).__name__}: {e}')
        return dict(raw_text=text, command_raw=rest, text=corrected, named=named,
                    name_matches=[compact(text)] if isolated else [name for name in names if name and name in text], corrections=edits,
                    correction_proposal=proposal)
