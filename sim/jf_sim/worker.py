"""One simulation run, driven over standard input and output.

Reads one `run` request as a JSON line, writes progress and then one last message as JSON lines, and ends.
A `stop` line, or the end of the input, stops the run. Every message in and out is checked against the shared
schema.

A second process, the guard, passes the input on and ends the run when the simulation does not stop.
"""

import json
import os
import select
import signal
import sys
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import BinaryIO, NoReturn

from jsonschema import Draft202012Validator

from jf_sim import physics, stand_in

SCHEMA = json.loads((Path(__file__).parents[2] / "schema" / "run-messages.schema.json").read_text("utf-8"))
MAX_REQUEST_BYTES = 64 * 1024
# Counted by the guard once Node is gone; while Node lives, its caller says how long a stop may take.
GRACE_S = 5

Simulate = Callable[[dict, Callable[[], bool]], Iterator[dict]]
SIMULATORS: dict[str, Simulate] = {"stand-in": stand_in.simulate, "mujoco": physics.simulate}


def check(direction: str, message: object) -> None:
    """Raise ValueError when the message does not fit the schema of its direction."""
    validator = Draft202012Validator({**SCHEMA, "$ref": f"#/$defs/{direction}"})
    if not validator.is_valid(message):
        raise ValueError(f"A message does not fit the schema ({direction}).")


def refuse_constant(name: str) -> None:
    raise ValueError(f"{name} is not JSON.")


def read_message(source: BinaryIO) -> dict | None:
    """The next message, or None at the end of the input."""
    line = source.readline(MAX_REQUEST_BYTES + 1)
    if not line:
        return None
    if len(line) > MAX_REQUEST_BYTES:
        raise ValueError(f"A message is longer than {MAX_REQUEST_BYTES} bytes.")
    message = json.loads(line, parse_constant=refuse_constant)
    check("toWorker", message)
    return message


def answer(simulate: Simulate | None) -> int:
    """Serve one run, with the simulator of the request unless a test gives one, and return the exit code."""
    # The real output is for messages alone: whatever a library prints goes to standard error.
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)

    def send(message: dict) -> None:
        check("fromWorker", message)
        output.write(json.dumps(message, allow_nan=False).encode() + b"\n")
        output.flush()

    stopping = threading.Event()

    def wait_for_stop() -> None:
        # Any further line, a bad one too, and the end of the input all end the run.
        try:
            read_message(sys.stdin.buffer)
        except ValueError:
            pass
        stopping.set()

    try:
        request = read_message(sys.stdin.buffer)
        if request is None or request["type"] != "run":
            raise ValueError("The first message must be a run request.")
        threading.Thread(target=wait_for_stop, daemon=True).start()
        simulate = simulate or SIMULATORS[request["simulator"]]
        reported = False
        for message in simulate(request, stopping.is_set):
            send(message)
            reported = message["type"] == "report"
        if not reported:
            if not stopping.is_set():
                raise ValueError("The simulation ended without a report.")
            send({"type": "stopped", "run": request["run"]})
    except BrokenPipeError:
        return 1
    except BaseException as error:  # SystemExit too: a simulation cannot end Python, only fail.
        send({"type": "failed", "message": f"{type(error).__name__}: {error}"[:2000]})
        return 1
    return 0


def end_group() -> NoReturn:
    """Kill every process of this group, from outside: macOS can stop at the caller and spare the others."""
    group = os.getpgrp()
    os.setpgid(0, 0)
    try:
        os.killpg(group, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass  # Nobody is left, or only processes that have ended already.
    os._exit(0)


def guard(to_worker: int, worker_lives: int) -> NoReturn:
    """Pass the input on, and end the whole group once the worker has ended, or outlives Node for too long.

    A process of its own: a simulation can hold the interpreter, and Node may be gone and cannot kill it.
    """
    received = b""
    sources = [0, worker_lives]
    deadline = None
    stopped = False
    while True:
        wait = None if deadline is None else max(0, deadline - time.monotonic())
        ready = select.select(sources, [], [], wait)[0]
        if not ready or worker_lives in ready:
            end_group()
        chunk = os.read(0, MAX_REQUEST_BYTES)
        if not chunk:
            sources = [worker_lives]
            deadline = time.monotonic() + GRACE_S
        if stopped:
            continue
        line, end, more = (received + chunk).partition(b"\n")
        try:
            os.write(to_worker, (line + end)[len(received) :])
        except BrokenPipeError:
            pass  # The worker is ending: the next turn sees it.
        received += chunk
        # The request is one line. All that follows it, and the end of the input, is a stop.
        if more or not chunk:
            os.close(to_worker)
            stopped = True


def main(simulate: Simulate | None = None) -> NoReturn:
    # Node starts the worker as the leader of a group. Whoever else starts it is not in the one killed.
    if os.getpgrp() != os.getpid():
        os.setpgid(0, 0)
    from_guard, to_worker = os.pipe()
    worker_lives, held_until_the_end = os.pipe()
    if os.fork() == 0:
        os.close(held_until_the_end)
        os.close(from_guard)
        os.closerange(1, 3)
        guard(to_worker, worker_lives)
    os.dup2(from_guard, 0)
    for end in (from_guard, to_worker, worker_lives):
        os.close(end)
    code = answer(simulate)
    # Not sys.exit: the thread that waits for a stop may still hold standard input, and Python aborts over it.
    sys.stderr.flush()
    os._exit(code)


if __name__ == "__main__":
    main()
