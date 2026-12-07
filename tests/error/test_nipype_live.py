"""Run real nipype workflows to check the `nipype` preset against nipype's actual failure output."""

import pytest

from migas.tracker import track

nipype = pytest.importorskip('nipype')
Function = pytest.importorskip('nipype.interfaces.utility').Function

PROJ = 'nipreps/nipreps'
VER = '0.0.1'


def fail(x):
    raise ValueError(f'bad input {x}')


@pytest.mark.parametrize('stop_on_first_crash', [True, False])
@pytest.mark.parametrize('plugin', ['MultiProc', 'Linear'])
def test_nipype_node_failure(setup_migas, mock_requests, tmp_path, plugin, stop_on_first_crash):
    node = nipype.Node(
        Function(input_names=['x'], output_names=['y'], function=fail), name='failing_node'
    )
    node.inputs.x = 1
    wf = nipype.Workflow('wf', base_dir=str(tmp_path))
    wf.add_nodes([node])
    wf.config['execution'] = {
        'stop_on_first_crash': stop_on_first_crash,
        'crashdump_dir': str(tmp_path),
    }

    with pytest.raises(RuntimeError):
        with track(PROJ, VER, error_handlers='nipype'):
            wf.run(plugin=plugin, plugin_args={'n_procs': 2})

    proc = mock_requests.request.call_args[1]['json_data']['proc']
    assert proc['status'] == 'F'
    assert proc['error_type'] == 'NodeExecutionError'
    assert proc['status_desc'] == 'Exception raised from node failing_node'
    assert 'ValueError: bad input 1' in proc['error_desc']
    assert str(tmp_path) not in proc['error_desc']
