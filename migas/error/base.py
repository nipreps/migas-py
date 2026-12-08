from __future__ import annotations

import re
import sys

from bdb import BdbQuit

# keep error reports well within the server's request size limit
MAX_ERROR_SIZE = 1500


def inspect_error(error_funcs: dict | None = None) -> dict:
    # Catch handled errors as well
    etype, err, etb = sys.exc_info()

    if (etype, err, etb) == (None, None, None):
        # Python 3.12+
        if hasattr(sys, 'last_exc'):
            err = sys.last_exc

        # < 3.12 fallback
        elif hasattr(sys, 'last_type'):
            etype = sys.last_type
            err = sys.last_value
            etb = sys.last_traceback

    if err:
        return status_from_exception(err, error_funcs)

    return {'status': 'C', 'status_desc': 'Completed'}


def status_from_exception(exc: BaseException | None, error_funcs: dict | None = None) -> dict:
    """
    Derive status kwargs from an explicit exception object.

    Note: This is only useful if calling `migas.track()` as a context manager,
    since errors may otherwise be out of scope.
    """
    if exc is None:
        return {'status': 'C', 'status_desc': 'Completed'}

    ename = type(exc).__name__
    # prefer the first argument, as before; fall back to str() when it is not text
    # (e.g. the errno of an OSError), which the server would reject
    evalue = exc.args[0] if exc.args and isinstance(exc.args[0], str) else str(exc)
    etb = exc.__traceback__

    if isinstance(error_funcs, dict):
        # 1. Try class-based matches (preferred)
        for key, func in error_funcs.items():
            if isinstance(key, type) and issubclass(key, BaseException) and isinstance(exc, key):
                if (status := func(type(exc), evalue, etb)) is not None:
                    return status

        # 2. Fallback to string-based matches. A handler may return None to decline.
        if ename in error_funcs:
            if (status := error_funcs[ename](type(exc), evalue, etb)) is not None:
                return status

    if isinstance(exc, SystemExit):
        if exc.code is None or exc.code == 0:
            return {'status': 'C', 'status_desc': 'Completed'}
        # sys.exit() called while handling an error: report that error instead
        if exc.__context__ is not None:
            return status_from_exception(exc.__context__, error_funcs)
        code = exc.code
        desc = f'exit code {code}' if isinstance(code, int) else strip_filenames(str(code))
        return {
            'status': 'F',
            'status_desc': 'Errored',
            'error_type': ename,
            'error_desc': truncate(desc),
        }

    if isinstance(exc, (KeyboardInterrupt, BdbQuit)):
        return {'status': 'S', 'status_desc': 'Suspended'}

    return {
        'status': 'F',
        'status_desc': 'Errored',
        'error_type': ename,
        'error_desc': truncate(strip_filenames(evalue)),
    }


def status_from_signal(signum: int) -> dict:
    """Derive status kwargs from a signal number."""
    import signal as _signal

    try:
        name = _signal.Signals(signum).name
    except (ValueError, AttributeError):
        name = f'signal {signum}'
    return {'status': 'S', 'status_desc': f'Terminated ({name})'}


# A path runs until whitespace, a quote, or punctuation that ends it in error messages
_PATH_CHARS = r'[^\s\'"`,;:()\[\]<>]+'


def strip_filenames(text: str) -> str:
    """Redact file paths from the provided text."""
    # 1. Relative paths (e.g., ./path/to/file, ~/path/to/file)
    text = re.sub(r'(?<![\w.~])(?:\./|~/)' + _PATH_CHARS, '<redacted>', text)
    # 2. Windows absolute paths
    text = re.sub(r'(?<!\w)[A-Za-z]:\\' + _PATH_CHARS, '<redacted>', text)
    # 3. Unix absolute paths: a slash only starts a path at the beginning of a word, so
    #    "input/output", "2/4" and URLs ("https://...") are left alone
    text = re.sub(r'(?<![\w.:/~>-])/' + _PATH_CHARS, '<redacted>', text)
    return text


def truncate(text: str, size: int = MAX_ERROR_SIZE) -> str:
    """Shorten text to at most ``size`` characters, keeping its start and end."""
    if len(text) <= size:
        return text
    head = (size - 3) // 2
    tail = size - 3 - head
    return f'{text[:head]}...{text[-tail:]}'
