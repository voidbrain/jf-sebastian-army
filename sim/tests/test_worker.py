"""The worker on its own; test/bridge.test.ts runs it from Node."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from jf_sim.stand_in import simulate

SIM = Path(__file__).parents[1]
REQUEST = {
    "type": "run",
    "run": "run-1",
    "bot": "stand-in",
    "simulator": "stand-in",
    "scenario": "stand-in",
    "seed": 7,
    "durationS": 1,
}


def work(lines: str, simulation: str | None = None) -> tuple[int, list[dict], str]:
    """Run the worker on these input lines, with another simulation when one is given."""
    how = ["-m", "jf_sim.worker"]
    if simulation:
        how = ["-c", f"from jf_sim import worker\n{simulation}\nworker.main(simulate)"]
    done = subprocess.run(
        [sys.executable, *how], cwd=SIM, input=lines, capture_output=True, text=True, timeout=30, check=False
    )
    return done.returncode, [json.loads(line) for line in done.stdout.splitlines()], done.stderr


def test_the_end_of_the_input_stops_a_run():
    endless = "def simulate(request, stopping):\n    while not stopping(): pass\n    yield from ()\n"
    code, messages, _ = work(json.dumps(REQUEST) + "\n", endless)
    assert (code, messages) == (0, [{"type": "stopped", "run": "run-1"}])


def test_a_simulation_that_does_not_listen_ends_after_the_grace_time():
    deaf = (
        "import time\n"
        "worker.GRACE_S = 0.2\n"
        "def simulate(request, stopping):\n"
        "    time.sleep(25)\n"
        "    yield from ()\n"
    )
    # Killed by the guard; before it, the worker ended itself with the code 1.
    assert work(json.dumps(REQUEST) + "\n", deaf)[:2] == (-signal.SIGKILL, [])


@pytest.mark.parametrize(
    ("line", "message"),
    [
        ("", "The first message must be a run request."),
        ('{"type": "stop", "run": "run-1"}\n', "The first message must be a run request."),
        ("hello\n", "Expecting value"),
        (json.dumps({**REQUEST, "durationS": float("nan")}) + "\n", "NaN is not JSON."),
        ("x" * 70_000 + "\n", "longer than 65536 bytes"),
    ],
)
def test_a_wrong_request_is_refused(line, message):
    code, messages, _ = work(line)
    assert code == 1
    assert [m["type"] for m in messages] == ["failed"]
    assert message in messages[0]["message"]


# These wait for the stop, so the end of the input does not race with what they show.
WAIT = "    while not stopping(): pass\n"


def test_what_a_library_prints_does_not_reach_the_messages():
    simulation = (
        "import os\n"
        "def simulate(request, stopping):\n"
        "    print('from Python', flush=True)\n"
        "    os.write(1, b'from C')\n"
        f"{WAIT}"
        "    yield from ()\n"
    )
    code, messages, stderr = work(json.dumps(REQUEST) + "\n", simulation)
    assert (code, messages) == (0, [{"type": "stopped", "run": "run-1"}])
    assert "from Python" in stderr
    assert "from C" in stderr


@pytest.mark.parametrize("value", ["float('nan')", "float('inf')", "'fast'"])
def test_a_simulation_that_blew_up_is_a_failure(value):
    simulation = (
        "def simulate(request, stopping):\n"
        "    yield {'type': 'report', 'run': request['run'], 'simulator': 'stand-in',\n"
        f"           'scenario': 'stand-in', 'seed': 7, 'meaning': 'x',\n"
        f"           'passed': True, 'measures': {{'tilt': {value}}}}}\n"
    )
    code, messages, _ = work(json.dumps(REQUEST) + "\n", simulation)
    assert code == 1
    assert [m["type"] for m in messages] == ["failed"]


def test_the_stand_in_stops_without_a_report():
    assert list(simulate({**REQUEST, "durationS": 3600}, lambda: True)) == []


def ends(pid: int) -> bool:
    """Whether the process is gone within ten seconds."""
    for _ in range(100):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        time.sleep(0.1)
    os.kill(pid, signal.SIGKILL)
    return False


# Node was killed: the input ends, and nobody is left to kill what does not listen.


def test_a_simulation_that_holds_the_interpreter_ends_after_the_grace_time():
    # sum() gives no other thread of this process a turn before it is done.
    simulation = "worker.GRACE_S = 0.2\ndef simulate(request, stopping):\n    yield sum(range(10**12))\n"
    assert work(json.dumps(REQUEST) + "\n", simulation)[1] == []


@pytest.mark.parametrize("then", ["    while not stopping(): pass\n", "    time.sleep(25)\n"])
def test_what_a_simulation_started_ends_with_it(then):
    simulation = (
        "import subprocess, sys, time\n"
        "worker.GRACE_S = 0.2\n"
        "def simulate(request, stopping):\n"
        "    null = subprocess.DEVNULL\n"
        "    print(subprocess.Popen(['sleep', '60'], stdin=null, stdout=null, stderr=null).pid)\n"
        "    sys.stdout.flush()\n"
        f"{then}"
        "    yield from ()\n"
    )
    _, _, stderr = work(json.dumps(REQUEST) + "\n", simulation)
    assert ends(int(stderr.split()[0]))


def test_a_simulation_that_crashes_is_not_a_success():
    simulation = "import os\ndef simulate(request, stopping):\n    yield os.abort()\n"
    assert work(json.dumps(REQUEST) + "\n", simulation)[0] != 0


def test_a_simulation_that_exits_does_not_make_python_abort():
    # The stop comes with the request, so a thread may hold standard input at that moment.
    simulation = "import sys\ndef simulate(request, stopping):\n    yield sys.exit(3)\n"
    code, messages, stderr = work(json.dumps(REQUEST) + "\n", simulation)
    assert (code, messages) == (1, [{"type": "failed", "message": "SystemExit: 3"}])
    assert stderr == ""
