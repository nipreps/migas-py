import pytest
import signal
import sys
from unittest.mock import patch
import migas
from migas.tracker import track, Tracker, _active_trackers

# final breadcrumbs are only sent once migas is set up
pytestmark = pytest.mark.usefixtures('setup_migas')

PROJ = 'nipreps/nipreps'
VER = '0.0.1'


def test_track_returns_tracker(mock_requests):
    tracker = track(PROJ, VER)
    try:
        assert isinstance(tracker, Tracker)
        assert mock_requests.add_breadcrumb.called
        assert mock_requests.add_breadcrumb.call_args[1]['status'] == 'R'
    finally:
        tracker.stop()


def test_tracker_context_manager(mock_requests):
    with track(PROJ, VER) as tracker:
        assert tracker.project == PROJ
        assert not tracker._stopped

    assert tracker._stopped
    assert mock_requests.request.called
    # Final breadcrumb should be sent on __exit__
    assert mock_requests.request.call_args[1]['json_data']['proc']['status'] == 'C'


def test_tracker_context_manager_exception(mock_requests):
    try:
        with track(PROJ, VER):
            raise ValueError('Context error')
    except ValueError:
        pass

    assert mock_requests.request.called
    # Final breadcrumb should be sent with error status
    assert mock_requests.request.call_args[1]['json_data']['proc']['status'] == 'F'
    assert mock_requests.request.call_args[1]['json_data']['proc']['error_type'] == 'ValueError'


def test_tracker_stop_idempotent(mock_requests):
    tracker = track(PROJ, VER)
    tracker.stop()
    assert mock_requests.request.call_count == 1
    tracker.stop()
    assert mock_requests.request.call_count == 1


def test_start_idempotency(mock_requests):
    t1 = track(PROJ, VER)
    assert f'{PROJ}@{VER}' in _active_trackers
    assert mock_requests.add_breadcrumb.call_count == 1

    t2 = track(PROJ, VER)
    try:
        assert t1 is t2
        # No extra pings sent
        assert mock_requests.add_breadcrumb.call_count == 1
    finally:
        t2.stop()
        t2.stop()


def test_signal_handling(mock_requests):
    # Only run this if we are in main thread
    import threading

    if threading.current_thread() is not threading.main_thread():
        pytest.skip('Signal test requires main thread')

    with patch('signal.signal') as mock_signal:
        tracker = track(PROJ, VER)
        try:
            assert mock_signal.called

            # Simulate signal
            tracker._on_signal(signal.SIGTERM, None)
            assert mock_requests.request.called
            assert tracker._stopped
        finally:
            tracker.stop()


def test_track_exit_deprecated(mock_requests):
    with pytest.warns(DeprecationWarning, match=r'track_exit\(\) is deprecated'):
        from migas.tracker import track_exit

        track_exit(PROJ, VER)
        # Cleanup
        key = f'{PROJ}@{VER}'
        if key in _active_trackers:
            _active_trackers[key].stop()


def test_track_nipype_preset(mock_requests):
    class NodeExecutionError(Exception):
        pass

    # Simulate a Nipype-style NodeExecutionError traceback
    traceback = "Exception raised while executing Node mynode\nTraceback: File '...', line 1, in <module>\nValueError: oops"
    with pytest.raises(NodeExecutionError):
        with track(PROJ, VER, error_handlers='nipype'):
            raise NodeExecutionError(traceback)

    assert mock_requests.request.called
    payload = mock_requests.request.call_args[1]['json_data']
    assert 'mynode' in payload['proc']['status_desc']
    assert 'ValueError: oops' in payload['proc']['error_desc']


def test_inheritance_dispatch(mock_requests):
    def base_handler(etype, evalue, etb):
        return {'status': 'F', 'status_desc': 'Caught by base'}

    # Use actual class as key
    with pytest.raises(ValueError):
        with track(PROJ, VER, error_handlers={Exception: base_handler}):
            raise ValueError('Specific error')

    assert mock_requests.request.called
    payload = mock_requests.request.call_args[1]['json_data']
    assert payload['proc']['status_desc'] == 'Caught by base'


def test_tracker_decorator(mock_requests):
    @track(PROJ, VER)
    def my_function():
        return True

    # At definition, track() was called, so 1 ping
    assert mock_requests.add_breadcrumb.called
    assert mock_requests.add_breadcrumb.call_args[1]['status'] == 'R'

    # Run function
    my_function()

    # After run, __exit__ should have sent final ping
    assert mock_requests.request.called
    assert mock_requests.request.call_args[1]['json_data']['proc']['status'] == 'C'

    @track(PROJ, VER)
    def failed():
        raise ValueError('Oops')

    with pytest.raises(ValueError):
        failed()

    assert mock_requests.request.call_args[1]['json_data']['proc']['status'] == 'F'


def test_tracker_forwards_params(mock_requests):
    with track(PROJ, VER, params={'mode': 'test'}):
        pass

    assert mock_requests.add_breadcrumb.call_args[1]['params'] == {'mode': 'test'}
    assert mock_requests.request.call_args[1]['json_data']['proc']['params'] == {'mode': 'test'}


class BadStr(Exception):
    def __str__(self):
        raise RuntimeError('broken __str__')


def test_tracker_send_failure(mock_requests):
    mock_requests.request.side_effect = ValueError('URL scheme not supported')
    with track(PROJ, VER):
        pass

    with pytest.raises(KeyError):
        with track(PROJ, VER):
            raise KeyError('host error')


def test_tracker_unprintable_error(mock_requests):
    with pytest.raises(BadStr):
        with track(PROJ, VER):
            raise BadStr()


def test_tracker_signal_failure(mock_requests):
    received = []
    previous = signal.signal(signal.SIGUSR1, lambda signum, frame: received.append(signum))
    try:
        mock_requests.request.side_effect = ValueError('URL scheme not supported')
        tracker = track(PROJ, VER, signals=(signal.SIGUSR1,))
        signal.raise_signal(signal.SIGUSR1)
        assert received == [signal.SIGUSR1]
        tracker._cleanup()
    finally:
        signal.signal(signal.SIGUSR1, previous)


def test_tracker_optout(mock_requests, monkeypatch):
    monkeypatch.setenv('MIGAS_OPTOUT', '1')
    with track(PROJ, VER):
        pass
    assert not mock_requests.request.called


def test_tracker_status_kwargs(mock_requests):
    with track(PROJ, VER, status_desc='custom'):
        pass
    assert mock_requests.request.call_args[1]['json_data']['proc']['status'] == 'C'


def test_tracker_no_setup(mock_requests, monkeypatch):
    monkeypatch.setattr(migas.config.Config, '_is_setup', False)
    with track(PROJ, VER):
        pass
    assert not mock_requests.request.called


@pytest.mark.parametrize(('last_exc', 'status'), [(None, 'C'), (ValueError('boom'), 'F')])
def test_tracker_exit(mock_requests, monkeypatch, last_exc, status):
    for attr in ('last_exc', 'last_type', 'last_value', 'last_traceback'):
        monkeypatch.delattr(sys, attr, raising=False)
    if last_exc is not None:
        monkeypatch.setattr(sys, 'last_exc', last_exc, raising=False)

    tracker = track(PROJ, VER)
    tracker._on_exit()
    tracker._cleanup()
    assert mock_requests.request.call_args[1]['json_data']['proc']['status'] == status


def test_tracker_init_failure(mock_requests):
    mock_requests.add_breadcrumb.side_effect = ValueError('URL scheme not supported')
    tracker = track(PROJ, VER)
    assert tracker._started
    tracker.stop()
    assert mock_requests.request.called
