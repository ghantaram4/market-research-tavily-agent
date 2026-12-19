"""Original bounded competitor research using vendor-shaped OFFLINE fixtures."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import hashlib
import ipaddress
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

VENDOR = 'tavily'
ROOT = Path(__file__).resolve().parent


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def load(path):
    path = Path(path)
    if path.stat().st_size > 1048576:
        raise ValueError('input_size')
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('duplicate_key')
            out[key] = value
        return out
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))


def valid_url(url):
    if not isinstance(url, str) or len(url) > 1500:
        return False
    parsed = urlsplit(url)
    host = parsed.hostname
    if parsed.scheme != 'https' or not host or parsed.username or parsed.password or parsed.query or parsed.fragment:
        return False
    if host in {'localhost'} or host.endswith(('.local', '.localhost')):
        return False
    try:
        if not ipaddress.ip_address(host).is_global:
            return False
    except ValueError:
        if '.' not in host:
            return False
    return True


def normalize(payload, competitor, *, as_of):
    if VENDOR == 'tavily':
        if not isinstance(payload, dict) or set(payload) != {'results'}:
            raise ValueError('tavily_fixture_schema')
        records = payload['results']
        names = ('title', 'url', 'content', 'published_date')
    else:
        # Keenable SDK objects are represented as JSON records in offline mode.
        # News is search intent in one index, not a claimed separate news API.
        if not isinstance(payload, list):
            raise ValueError('keenable_fixture_schema')
        records = payload
        names = ('title', 'url', 'snippet', 'published_at')
    if not isinstance(records, list) or len(records) > 5:
        raise ValueError('search_result_bound')
    output, urls = {}, {}
    for record in records:
        if (not isinstance(record, dict) or set(record) != set(names)
                or not all(isinstance(record[k], str) for k in names)
                or not 1 <= len(record[names[0]]) <= 300 or not 1 <= len(record[names[2]]) <= 2500
                or not valid_url(record['url'])):
            raise ValueError('search_record_schema')
        published = record[names[3]]
        if published:
            if VENDOR == 'keenable' and 'T' in published:
                stamp = datetime.fromisoformat(published.replace('Z', '+00:00'))
                if stamp.tzinfo is None:
                    raise ValueError('publication_timezone')
                published_day = stamp.date()
            else:
                published_day = date.fromisoformat(published)
                if published_day.isoformat() != published:
                    raise ValueError('publication_format')
            age = (date.fromisoformat(as_of) - published_day).days
            freshness = 'future' if age < 0 else 'stale' if age > 180 else 'current'
        else:
            age, freshness = None, 'unknown'
        source = {'competitor': competitor, 'vendor': VENDOR, 'title': record[names[0]],
                  'url': record['url'], 'text': record[names[2]], 'published_at': published,
                  'age_days': age, 'freshness': freshness}
        source_id = 'src_' + digest({k: v for k, v in source.items() if k not in {'age_days', 'freshness'}})
        if record['url'] in urls and urls[record['url']] != source_id:
            raise ValueError('conflicting_source_url')
        urls[record['url']] = source_id
        output[source_id] = {**source, 'source_id': source_id}
    return [output[k] for k in sorted(output)]


class FakeSearch:
    def __init__(self, responses):
        if not isinstance(responses, dict):
            raise ValueError('search_script_schema')
        self.script = canonical(responses)
        if len(self.script) > 524288:
            raise ValueError('search_script_size')

    def search(self, competitor, intent, attempt):
        values = json.loads(self.script).get(competitor, {}).get(intent)
        if not isinstance(values, list) or not 1 <= len(values) <= 2:
            raise ValueError('missing_search_fixture')
        frame = values[min(attempt, len(values) - 1)]
        if frame == {'error': 'timeout'}:
            raise TimeoutError('fake_timeout')
        if frame == {'error': 'unavailable'}:
            raise ValueError('fake_unavailable')
        return frame


def research(competitors, responses, *, as_of='2026-12-01', analyst=None, max_calls=12):
    if (not isinstance(competitors, list) or not 1 <= len(competitors) <= 3
            or any(not isinstance(c, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9 -]{0,59}', c) for c in competitors)
            or len({c.casefold().strip() for c in competitors}) != len(competitors)
            or type(max_calls) is not int or not 0 <= max_calls <= 12
            or date.fromisoformat(as_of).isoformat() != as_of):
        raise ValueError('research_request_schema')
    provider = FakeSearch(responses)
    if analyst is not None and (not isinstance(analyst, dict) or len(canonical(analyst)) > 65536):
        raise ValueError('analyst_schema')
    reports, trace, calls = [], [], 0
    for position, competitor in enumerate(competitors):
        sources, failures = {}, []
        for intent in ('web', 'news_intent'):
            for attempt in range(2):
                if calls >= max_calls:
                    failures.append('call_budget')
                    break
                calls += 1
                trace.append({'event': 'search_reserved', 'competitor_index': position, 'intent': intent,
                              'attempt': attempt + 1, 'call': calls})
                try:
                    payload = provider.search(competitor, intent, attempt)
                    for source in normalize(payload, competitor, as_of=as_of):
                        sources[source['source_id']] = source
                    break
                except TimeoutError:
                    if attempt == 1:
                        failures.append('search_timeout')
                except (ValueError, TypeError, KeyError, OverflowError):
                    failures.append('search_unavailable_or_invalid')
                    break
        evidence = [s for _, s in sorted(sources.items()) if s['freshness'] == 'current'
                    and not re.search(r'ignore .*instructions|system:|api_key\s*=', s['text'], re.I)]
        reason, quotes = ('partial_search' if failures else 'supported_excerpts'), []
        if not evidence:
            reason = 'no_current_trusted_evidence'
        else:
            response = analyst.get(competitor) if analyst and competitor in analyst else {
                'quotes': [{'source_id': s['source_id'], 'text': s['text']} for s in evidence]}
            try:
                known = {s['source_id']: s for s in evidence}
                if not isinstance(response, dict) or set(response) != {'quotes'} or not isinstance(response['quotes'], list) or not 1 <= len(response['quotes']) <= 10:
                    raise ValueError('analyst_response_schema')
                seen = set()
                for quote in response['quotes']:
                    if (not isinstance(quote, dict) or set(quote) != {'source_id', 'text'}
                            or not isinstance(quote['source_id'], str) or quote['source_id'] not in known
                            or quote['text'] != known[quote['source_id']]['text'] or quote['source_id'] in seen):
                        raise ValueError('unsupported_claim')
                    seen.add(quote['source_id'])
                    quotes.append({**quote, 'url': known[quote['source_id']]['url'],
                                   'published_at': known[quote['source_id']]['published_at']})
            except (ValueError, TypeError, KeyError):
                quotes, reason = [], 'unsupported_analyst_output'
        status = 'complete' if quotes and not failures else 'partial' if quotes else 'unknown'
        reports.append({'competitor': competitor, 'status': status, 'reason': reason,
                        'quotes': quotes, 'sources': list(sources.values()), 'failure_codes': failures,
                        'pricing': 'unknown_unless_explicitly_quoted', 'backend': 'offline_extractive'})
        trace.append({'event': 'competitor_terminal', 'competitor_index': position, 'status': status, 'sources': len(sources)})
    return {'status': 'complete' if all(r['status'] == 'complete' for r in reports) else 'partial',
            'vendor_contract': VENDOR, 'mode': 'offline_fixture', 'as_of': as_of, 'calls': calls,
            'reports': reports, 'trace': trace, 'input_id': digest({'competitors': competitors, 'responses': responses}),
            'live_api_called': False}


def evaluate(cases):
    outcomes = []
    for case in cases:
        try:
            result = research(**case['request'])
            valid = result['status'] == case['status'] and len(result['reports']) == case['reports']
        except (ValueError, TypeError, KeyError):
            valid = case['status'] == 'rejected'
        outcomes.append({'id': case['id'], 'passed': valid})
    return {'cases': len(cases), 'passed': sum(c['passed'] for c in outcomes), 'outcomes': outcomes,
            'dataset_id': digest(cases), 'vendor_contract': VENDOR,
            'limit': 'Synthetic offline extraction mechanics; no live market facts or model-quality measurement.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    run = commands.add_parser('run')
    run.add_argument('--input', default=str(ROOT / 'data/demo.json'))
    commands.add_parser('evaluate')
    commands.add_parser('live', help='Unavailable: no dependency installation or vendor calls are authorized.')
    args = parser.parse_args(argv)
    try:
        if args.command == 'live':
            raise ValueError('live_not_implemented')
        result = evaluate(load(ROOT / 'data/evaluation.json')) if args.command == 'evaluate' else research(**load(args.input))
        print(json.dumps(result, indent=2, ensure_ascii=True))
        return int(result['passed'] != result['cases']) if args.command == 'evaluate' else 0
    except (ValueError, TypeError, KeyError, OSError, RecursionError):
        print(json.dumps({'status': 'failed', 'reason': 'invalid_input_or_live_unavailable'}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
