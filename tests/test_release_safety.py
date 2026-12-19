"""Release scanner behavior tests. All apparent secrets are assembled fakes."""
import json
from pathlib import Path
import re
import unittest

from tools import release_scan


class ReleaseSafetyTests(unittest.TestCase):
    def test_private_runtime_binary_and_linked_paths_are_not_publishable(self):
        for name in ('.env', '.env.local', '.aws/credentials', 'id_rsa', 'credentials.json', 'private/data.csv',
                     'local.sqlite', 'local.sqlite-wal', 'cache.pyc', 'models/weights.bin'):
            with self.subTest(name=name):
                self.assertTrue(release_scan.path_rules(name))
        self.assertTrue(release_scan.path_rules('linked.py', '120000'))
        self.assertTrue(release_scan.path_rules('external', '160000'))
        self.assertEqual(release_scan.path_rules('.env.example'), [])
        self.assertEqual(release_scan.path_rules('data/evaluation.json'), [])

    def test_token_patterns_flag_values_without_returning_them(self):
        for fake in ('sk-' + 'A' * 32, 'ghp_' + 'b' * 32, 'AKIA' + 'Z' * 16,
                     'AIza' + 'c' * 35, 'tvly-' + 'd' * 30):
            rules = release_scan.content_rules(fake.encode())
            self.assertTrue(rules)
            self.assertNotIn(fake, json.dumps(rules))

    def test_private_key_and_credential_assignment_detected(self):
        key = '-----BEGIN ' + 'PRIVATE KEY-----'
        self.assertIn('private_key', release_scan.content_rules(key.encode()))
        text = 'api_key = ' + repr('q' * 30)
        self.assertIn('credential_assignment', release_scan.content_rules(text.encode()))

    def test_empty_templates_known_placeholders_and_provenance_hashes_pass(self):
        text = 'OPENAI_API_KEY=\nTYPESAFE_API_KEY=\n'
        self.assertEqual(release_scan.content_rules(text.encode()), [])
        self.assertEqual(release_scan.content_rules(json.dumps({'source_hash': 'a' * 64}).encode()), [])
        self.assertEqual(release_scan.content_rules(b'api_key = "placeholder-for-example"'), [])

    def test_unreadable_binary_and_oversized_inputs_fail_closed(self):
        self.assertEqual(release_scan.content_rules(b'\x00'), ['binary_blob'])
        self.assertEqual(release_scan.content_rules(b'\xff'), ['non_utf8_blob'])
        self.assertEqual(release_scan.content_rules(b'a' * (release_scan.MAX_BLOB + 1)), ['oversized_blob'])

    def test_ci_uses_read_only_pinned_actions_and_no_paid_provider_setup(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / '.github/workflows/offline-tests.yml').read_text(encoding='utf-8')
        self.assertIn('contents: read', workflow)
        self.assertIn('persist-credentials: false', workflow)
        self.assertIn('fetch-depth: 0', workflow)
        self.assertNotIn('pull_request_target:', workflow)
        self.assertNotIn('secrets.', workflow)
        self.assertNotIn('pip install', workflow)
        references = re.findall(r'uses:\s*([^\s]+)', workflow)
        self.assertEqual(len(references), 2)
        self.assertTrue(all(re.fullmatch(r'actions/(?:checkout|setup-python)@[0-9a-f]{40}', ref) for ref in references))
