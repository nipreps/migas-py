import re
from types import TracebackType

from migas.error.base import strip_filenames, truncate


def node_execution_error(etype: type, evalue: str, etb: TracebackType) -> dict:
    strpval = evalue.replace('\n', ' ').replace('\t', ' ').strip()
    node, tb = None, None

    if m := re.search(r'(?P<node>(?<=Exception raised while executing Node )\w+)', strpval):
        node = m.group('node').strip()

    if m := re.search(r'(?P<tb>(?<=Traceback:).*)', strpval):
        tb = strip_filenames(m.group('tb')).strip()
        # cap traceback size to avoid massive request
        tb = truncate(tb)

    return {
        'status': 'F',
        'status_desc': f'Exception raised from node {node or "<?>"}',
        'error_type': 'NodeExecutionError',
        'error_desc': tb or 'No traceback available',
    }


def multiproc_error(etype: type, evalue: str, etb: TracebackType) -> dict | None:
    """
    Handle a node failure re-raised by nipype's MultiProc plugin.

    MultiProc runs nodes in worker processes, so the parent only receives the worker's formatted
    traceback, re-raised as a plain ``RuntimeError``. Decline (``None``) any other RuntimeError.
    """
    if 'NodeExecutionError' not in evalue:
        return None
    return node_execution_error(etype, evalue, etb)
