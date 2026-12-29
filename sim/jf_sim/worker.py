"""One simulation run, driven over standard input and output.

Reads one `run` request as a JSON line, writes progress and then one last message as JSON lines, and ends.
A `stop` line, or the end of the input, stops the run. Every message in and out is checked against the shared
schema.
"""

import json
import os
import signal
import sys
import threading
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import BinaryIO

from jsonschema import Draft202012Validator

from jf_sim import stand_in

SCHEMA = json.loads((Path(__file__).parents[2] / "schema" / "run-messages.schema.json").read_text("utf-8"))
MAX_REQUEST_BYTES = 64 * 1024

Simulate = Callable[[dict, Callable[[], bool]], Iterator[dict]]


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


def main(simulate: Simulate = stand_in.simulate) -> int:
    # The real output is for messages alone: whatever a library prints goes to standard error.
    output = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)
    # Ctrl-C in a terminal reaches this process too; Node decides, and tells it with a stop message.
    signal.signal(signal.SIGINT, signal.SIG_IGN)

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
    except Exception as error:
        send({"type": "failed", "message": f"{type(error).__name__}: {error}"[:2000]})
        return 1
    return 0


if __name__ == "__main__":
    code = main()
    # Not sys.exit: the thread that waits for a stop still holds standard input, and Python stumbles over it.
    sys.stderr.flush()
    os._exit(code)
