"""Portable stdlib-only test/evaluation/demo runner, with process-level guards.

The checkout/setup Actions steps use network to provision the runner. This
application phase supplies no secrets, denies socket/child execution and limits
writes to disposable test storage. It is not an OS sandbox for arbitrary code.
"""
from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
import importlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def fingerprints():
    result = {}
    for path in ROOT.rglob('*'):
        parts = path.relative_to(ROOT).parts
        if set(parts) & {'.git', '__pycache__', '.pytest_cache', 'artifacts'}:
            continue
        if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
            raise ValueError('linked_checkout')
        if path.is_file():
            if path.name == '.env' or path.name.startswith('.env.') and path.name != '.env.example':
                raise ValueError('private_configuration_present')
            result[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def main():
    metadata = json.loads((ROOT / 'RELEASE_METADATA.json').read_text(encoding='utf-8'))
    before = fingerprints()
    sys.dont_write_bytecode = True
    for key in list(os.environ):
        if any(part in key.upper() for part in ('KEY', 'TOKEN', 'SECRET', 'PASSWORD', 'AUTH', 'CREDENTIAL', 'PROXY', 'TRACING')):
            os.environ.pop(key, None)
    artifacts = ROOT / 'artifacts'
    if artifacts.is_symlink() or getattr(artifacts, 'is_junction', lambda: False)():
        raise ValueError('linked_output')
    artifacts.mkdir(exist_ok=True)
    guard = {'network': 0, 'process': 0, 'outside_write': 0, 'secret_read': 0}
    runtime = tempfile.TemporaryDirectory(prefix='portfolio-offline-')
    temporary = Path(runtime.name).resolve()
    for key in ('TEMP', 'TMP', 'TMPDIR'):
        os.environ[key] = str(temporary)
    tempfile.tempdir = str(temporary)

    def allowed(value, dir_fd=None):
        if value is None or isinstance(value, int):
            return True
        path = Path(os.fsdecode(value))
        if not path.is_absolute() and isinstance(dir_fd, int) and dir_fd >= 0:
            # Linux shutil cleanup uses relative unlink/rmdir with directory FDs.
            try:
                parent = Path(os.readlink('/proc/self/fd/' + str(dir_fd)))
            except OSError:
                return False
            path = parent / path
        path = path.resolve()
        return any(path == parent or path.is_relative_to(parent) for parent in (temporary, artifacts))

    def audit(event, args):
        if event in {'socket.connect', 'socket.connect_ex', 'socket.bind', 'socket.getaddrinfo'}:
            guard['network'] += 1
            raise PermissionError('offline_network_denied')
        if event in {'subprocess.Popen', 'os.system', 'os.startfile', 'os.posix_spawn', 'os.exec'}:
            guard['process'] += 1
            raise PermissionError('offline_child_execution_denied')
        paths = []
        if event == 'open':
            path, mode, flags = args
            if not isinstance(path, int):
                name = Path(os.fsdecode(path)).name
                if name == '.env' or name.startswith('.env.') and name != '.env.example':
                    guard['secret_read'] += 1
                    raise PermissionError('private_configuration_denied')
            if (isinstance(mode, str) and set(mode) & set('wax+')
                    or isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC)):
                paths = [(path, None)]
        elif event == 'sqlite3.connect':
            value = str(args[0])
            if value != ':memory:':
                if value.startswith('file:'):
                    raise PermissionError('sqlite_uri_not_enabled')
                paths = [(value, None)]
        elif event in {'os.mkdir', 'os.remove', 'os.rmdir', 'os.chmod', 'os.utime'}:
            position = 1 if event in {'os.remove', 'os.rmdir'} else 2
            paths = [(args[0], args[position] if len(args) > position else None)]
        elif event in {'os.rename', 'os.replace', 'os.link', 'os.symlink'}:
            paths = [(args[0], args[2] if len(args) > 2 else None),
                     (args[1], args[3] if len(args) > 3 else None)]
        if any(not allowed(path, dir_fd) for path, dir_fd in paths):
            guard['outside_write'] += 1
            raise PermissionError('outside_disposable_write_denied')
    sys.addaudithook(audit)
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / 'tools'))
    output, evaluation, demo = io.StringIO(), io.StringIO(), io.StringIO()
    with redirect_stdout(output), redirect_stderr(output):
        suite = unittest.defaultTestLoader.discover(str(ROOT / 'tests'))
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        app = importlib.import_module(metadata['module'])
        if Path(app.__file__).resolve() != ROOT / (metadata['module'] + '.py'):
            raise ValueError('unexpected_application_import')
        with redirect_stdout(evaluation):
            evaluation_code = app.main(['evaluate'])
        with redirect_stdout(demo):
            demo_code = app.main(metadata['demo_arguments'])
    after = fingerprints()
    report = {'generated_at_utc': datetime.now(timezone.utc).isoformat(), 'mode': 'offline_release_verification',
              'repository_name': metadata['repository_name'], 'python_version': sys.version.split()[0],
              'tests_run': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
              'skipped': len(result.skipped), 'successful': result.wasSuccessful(),
              'evaluation_exit_code': evaluation_code, 'evaluation': json.loads(evaluation.getvalue()),
              'demo_exit_code': demo_code, 'demo': json.loads(demo.getvalue()),
              'guard_events': guard, 'source_frozen': before == after,
              'changed_files': sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k)),
              'source_sha256': after,
              'limits': 'Synthetic offline mechanics only. No hosted Actions execution or real model/provider quality measured.'}
    (artifacts / 'offline-test-results.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    (artifacts / 'offline-tests.log').write_text(output.getvalue(), encoding='utf-8')
    runtime.cleanup()
    print(json.dumps({k: report[k] for k in ('repository_name', 'python_version', 'tests_run', 'failures', 'errors',
                     'skipped', 'successful', 'evaluation_exit_code', 'demo_exit_code', 'guard_events', 'source_frozen')}, indent=2))
    return int(not result.wasSuccessful() or evaluation_code != 0 or demo_code != 0 or before != after or any(guard.values()))


if __name__ == '__main__':
    raise SystemExit(main())
