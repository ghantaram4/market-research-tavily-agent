"""Stdlib publication preflight: current files + every reachable Git blob.

Reports rule/path/hash only. Never prints credential matches. This bounded
pattern/allowlist scan is not a replacement for a dedicated secret scanner.
"""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MAX_BLOB = 2097152
PATTERNS = {
    'private_key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----'),
    'openai_style': re.compile(r'\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{24,}\b'),
    'github_token': re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{35,})\b'),
    'aws_access_id': re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    'google_key': re.compile(r'\bAIza[A-Za-z0-9_-]{30,}\b'),
    'slack_token': re.compile(r'\bxox[baprs]-[A-Za-z0-9-]{20,}\b'),
    'tavily_key': re.compile(r'\btvly-[A-Za-z0-9_-]{24,}\b'),
    'bearer_literal': re.compile(r'(?i)authorization[\s\x22\x27:]+bearer\s+[A-Za-z0-9._-]{20,}'),
}
ASSIGNMENT = re.compile(r'''(?ix)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password|credential)\b\s*[=:]\s*["']([^"'\r\n]{8,})["']''')
SAFE_PLACEHOLDER = re.compile(r'(?i)^(?:example|placeholder|dummy|fake|synthetic|your[_ -]|<|\$\{|\{\{)')
PRIVATE_NAMES = {'id_rsa', 'id_ed25519', 'credentials.json', 'service-account.json', '.netrc', '.pypirc'}
PRIVATE_DIRS = {'.aws', '.ssh', '.codex', '.agents', '.venv', 'venv', '__pycache__',
                'node_modules', '.pytest_cache', '.ruff_cache', 'private', 'private-data', 'uploads', 'models', 'artifacts'}
PRIVATE_SUFFIXES = {'.pem', '.key', '.p12', '.pfx', '.pyc', '.db', '.sqlite', '.sqlite3',
                    '.bin', '.safetensors', '.zip', '.pdf', '.docx', '.xlsx', '.ipynb'}


def path_rules(name, mode='100644'):
    path = PurePosixPath(name.replace('\\', '/'))
    rules = []
    if path.is_absolute() or '..' in path.parts or ':' in name:
        rules.append('unsafe_path')
    if mode in {'120000', '160000'}:
        rules.append('linked_or_submodule')
    parts = {p.lower() for p in path.parts}
    if parts & PRIVATE_DIRS or path.name.lower() in PRIVATE_NAMES:
        rules.append('private_or_generated_path')
    if (path.name.lower() == '.env' or path.name.lower().startswith('.env.') and path.name.lower() != '.env.example'
            or path.name.lower().endswith(('-wal', '-shm', '-journal')) or path.suffix.lower() in PRIVATE_SUFFIXES):
        rules.append('credential_binary_or_runtime_path')
    return rules


def content_rules(data):
    if len(data) > MAX_BLOB:
        return ['oversized_blob']
    if b'\x00' in data:
        return ['binary_blob']
    try:
        text = data.decode('utf-8-sig')
    except UnicodeDecodeError:
        return ['non_utf8_blob']
    rules = [name for name, pattern in PATTERNS.items() if pattern.search(text)]
    if any(not SAFE_PLACEHOLDER.search(match.group(1)) for match in ASSIGNMENT.finditer(text)):
        rules.append('credential_assignment')
    return sorted(set(rules))


def git(root, *args, input=None, check=True):
    result = subprocess.run(['git', '--no-optional-locks', '-c', 'safe.directory=' + str(root),
                             '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=', '-C', str(root), *args],
                            input=input, capture_output=True, check=False)
    if check and result.returncode:
        raise ValueError('local_git_query_failed')
    return result


def blob_contents(root, identities):
    if not identities:
        return {}
    sizes = git(root, 'cat-file', '--batch-check', input=('\n'.join(identities) + '\n').encode()).stdout.decode().splitlines()
    if len(sizes) != len(identities) or any(len(line.split()) != 3 or int(line.split()[2]) > MAX_BLOB for line in sizes):
        raise ValueError('history_blob_bound_or_missing')
    result = git(root, 'cat-file', '--batch', input=('\n'.join(identities) + '\n').encode())
    stream = io.BytesIO(result.stdout)
    blobs = {}
    for identity in identities:
        fields = stream.readline().decode('ascii').split()
        if len(fields) != 3 or fields[0] != identity or fields[1] != 'blob':
            raise ValueError('git_blob_response_invalid')
        size = int(fields[2])
        data = stream.read(size)
        if len(data) != size or stream.read(1) != b'\n':
            raise ValueError('git_blob_truncated')
        blobs[identity] = data
    return blobs


def scan(root=ROOT):
    root = Path(root).resolve()
    entries = git(root, 'ls-files', '--stage', '-z').stdout.split(b'\x00')
    tracked = {}
    for entry in entries:
        if not entry:
            continue
        fields, name = entry.split(b'\t', 1)
        mode, identity, stage = fields.decode('ascii').split()
        if stage != '0':
            raise ValueError('unmerged_index')
        tracked[name.decode('utf-8')] = (mode, identity)
    others = git(root, 'ls-files', '--others', '--exclude-standard', '-z').stdout.decode('utf-8').split('\x00')
    names = sorted(set(tracked) | {n for n in others if n})
    findings, hashes, code_checks = [], {}, []
    for name in names:
        mode = tracked.get(name, ('100644', None))[0]
        rules = path_rules(name, mode)
        path = root / name
        if path.is_symlink() or getattr(path, 'is_junction', lambda: False)() or not path.resolve().is_relative_to(root):
            rules.append('linked_or_escaped_worktree_path')
        if rules:
            findings.append({'scope': 'worktree', 'path': name, 'rules': sorted(set(rules))})
            continue
        if path.stat().st_size > MAX_BLOB:
            findings.append({'scope': 'worktree', 'path': name, 'rules': ['oversized_blob']})
            continue
        data = path.read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        rules = content_rules(data)
        if rules:
            findings.append({'scope': 'worktree', 'path': name, 'rules': rules})
        if path.suffix == '.py' and not name.startswith(('tools/', 'tests/')):
            tree = ast.parse(data.decode('utf-8-sig'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {'exec', 'eval', 'compile'}:
                    code_checks.append({'path': name, 'line': node.lineno, 'rule': 'dynamic_execution'})
                if isinstance(node, ast.Import):
                    if any(alias.name.split('.')[0] in {'subprocess', 'requests', 'httpx', 'ctypes'} for alias in node.names):
                        code_checks.append({'path': name, 'line': node.lineno, 'rule': 'unexpected_execution_or_http_import'})
    # Scan every path/mode from every reachable commit, including prior versions.
    commits = git(root, 'rev-list', '--all').stdout.decode().splitlines()
    historical, historical_paths = {}, set()
    for commit in commits:
        tree = git(root, 'ls-tree', '-r', '-z', commit).stdout.split(b'\x00')
        for entry in tree:
            if not entry:
                continue
            fields, name = entry.split(b'\t', 1)
            mode, kind, identity = fields.decode('ascii').split()
            name = name.decode('utf-8')
            historical_paths.add(name)
            rules = path_rules(name, mode)
            if rules:
                findings.append({'scope': 'history_path', 'path': name, 'commit': commit, 'rules': rules})
            if kind == 'blob':
                historical.setdefault(identity, name)
    for identity, data in blob_contents(root, list(historical)).items():
        rules = content_rules(data)
        if rules:
            findings.append({'scope': 'history_blob', 'path': historical[identity], 'blob': identity, 'rules': rules})
    ignored = git(root, 'ls-files', '--others', '--ignored', '--exclude-standard', '-z').stdout.decode('utf-8').split('\x00')
    return {'scan_version': 'original-portfolio-release-scan-v1', 'generated_at_utc': datetime.now(timezone.utc).isoformat(),
            'status': 'passed' if not findings and not code_checks else 'blocked',
            'tracked_files': len(tracked), 'current_files_scanned': len(names), 'reachable_commits': len(commits),
            'unique_history_blobs_scanned': len(historical), 'unique_history_paths': len(historical_paths),
            'findings': findings, 'unsafe_code_findings': code_checks,
            'ignored_file_names_not_contents': sorted(n for n in ignored if n), 'current_sha256': hashes,
            'limits': 'Pattern and path checks only; no entropy model, external gitleaks engine or secret-provider validation. No match values printed.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        result = scan()
    except (ValueError, OSError, UnicodeError, SyntaxError, RecursionError):
        print(json.dumps({'status': 'blocked', 'reason': 'scan_incomplete'}))
        return 1
    if args.output:
        path = args.output.absolute()
        allowed = ROOT / 'artifacts'
        if not path.resolve().is_relative_to(allowed.resolve()) or path.is_symlink():
            raise ValueError('scan_output_must_be_local_artifacts')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('status', 'tracked_files', 'current_files_scanned',
                     'reachable_commits', 'unique_history_blobs_scanned', 'findings', 'unsafe_code_findings')}, indent=2))
    return int(result['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
