import sys

import pytest

from migas.error import status_from_exception, status_from_signal, inspect_error
from migas.error.base import MAX_ERROR_SIZE, strip_filenames


def test_status_from_exception_none():
    assert status_from_exception(None) == {'status': 'C', 'status_desc': 'Completed'}


def test_status_from_exception():
    exc = ValueError('Test error')
    status = status_from_exception(exc)
    assert status['status'] == 'F'
    assert status['status_desc'] == 'Errored'
    assert status['error_type'] == 'ValueError'
    assert status['error_desc'] == 'Test error'


def test_status_from_exception_oserror():
    exc = FileNotFoundError(2, 'No such file or directory', '/data/sub-01/anat/sub-01_T1w.nii.gz')
    status = status_from_exception(exc)
    assert isinstance(status['error_desc'], str)
    assert 'No such file or directory' in status['error_desc']
    assert 'sub-01' not in status['error_desc']


@pytest.mark.parametrize(
    'exc,error_desc',
    [(KeyError('bold_file'), 'bold_file'), (RuntimeError('Failed', 'detail'), 'Failed')],
)
def test_status_from_exception_first_arg(exc, error_desc):
    # string first arguments are reported as-is, unchanged from 0.5.0
    assert status_from_exception(exc)['error_desc'] == error_desc


def test_status_from_exception_truncates():
    status = status_from_exception(ValueError('x' * 10_000))
    assert len(status['error_desc']) <= MAX_ERROR_SIZE


@pytest.mark.parametrize(
    'text,expected',
    [
        # paths are redacted
        ('could not find /data/sub-01/T1w.nii.gz', 'could not find <redacted>'),
        ("No such file: '/data/sub-01/T1w.nii.gz'", "No such file: '<redacted>'"),
        ('/data/sub-01/T1w.nii.gz: not found', '<redacted>: not found'),
        ('File "/opt/x/core.py", line 1', 'File "<redacted>", line 1'),
        ('--work-dir=/scratch/jdoe/work failed', '--work-dir=<redacted> failed'),
        ('open ./sub-01/T1w.nii.gz', 'open <redacted>'),
        ('open ~/data/T1w.nii.gz', 'open <redacted>'),
        (r'open C:\Users\jdoe\T1w.nii.gz now', 'open <redacted> now'),
        # slashes that are not paths are kept
        ('Expected input/output pair', 'Expected input/output pair'),
        ('Only 2/4 runs found for sub-01', 'Only 2/4 runs found for sub-01'),
        (
            'URL https://example.org/tpl.nii.gz unreachable',
            'URL https://example.org/tpl.nii.gz unreachable',
        ),
    ],
)
def test_strip_filenames(text, expected):
    assert strip_filenames(text) == expected


def test_status_from_exception_keyboard_interrupt():
    exc = KeyboardInterrupt()
    status = status_from_exception(exc)
    assert status['status'] == 'S'
    assert status['status_desc'] == 'Suspended'


def _exit_while_handling(exc, code=1):
    try:
        try:
            raise exc
        finally:
            sys.exit(code)
    except SystemExit as e:
        return e


@pytest.mark.parametrize(
    ('exc', 'expected'),
    [
        (SystemExit(), {'status': 'C'}),
        (SystemExit(0), {'status': 'C'}),
        (
            SystemExit(70),
            {'status': 'F', 'error_type': 'SystemExit', 'error_desc': 'exit code 70'},
        ),
        (
            SystemExit('no data in /home/user/bids'),
            {'status': 'F', 'error_type': 'SystemExit', 'error_desc': 'no data in <redacted>'},
        ),
        (
            _exit_while_handling(RuntimeError('boom')),
            {'status': 'F', 'error_type': 'RuntimeError'},
        ),
        (_exit_while_handling(KeyboardInterrupt()), {'status': 'S'}),
        (_exit_while_handling(RuntimeError('boom'), code=0), {'status': 'C'}),
    ],
)
def test_status_from_exception_system_exit(exc, expected):
    status = status_from_exception(exc)
    assert {k: status.get(k) for k in expected} == expected


def test_status_from_exception_custom_handler():
    def custom_handler(etype, evalue, etb):
        return {'status': 'R', 'status_desc': f'Custom: {evalue}'}

    exc = ValueError('Custom error')
    status = status_from_exception(exc, error_funcs={'ValueError': custom_handler})
    assert status['status'] == 'R'
    assert status['status_desc'] == 'Custom: Custom error'


def test_status_from_signal():
    import signal

    status = status_from_signal(signal.SIGTERM)
    assert status['status'] == 'S'
    assert 'SIGTERM' in status['status_desc']


def test_inspect_error_fallback(monkeypatch):
    import sys

    # Clear sys.last_exc if it exists to test last_type fallback
    if hasattr(sys, 'last_exc'):
        monkeypatch.delattr(sys, 'last_exc', raising=False)

    monkeypatch.setattr(sys, 'last_type', ValueError, raising=False)
    monkeypatch.setattr(sys, 'last_value', ValueError('Last error'), raising=False)
    monkeypatch.setattr(sys, 'last_traceback', None, raising=False)

    status = inspect_error()
    assert status['status'] == 'F'
    assert status['error_desc'] == 'Last error'


def test_inspect_error_last_exc(monkeypatch):
    import sys

    exc = ValueError('Last exc')
    monkeypatch.setattr(sys, 'last_exc', exc, raising=False)

    status = inspect_error()
    assert status['status'] == 'F'
    assert status['error_desc'] == 'Last exc'
