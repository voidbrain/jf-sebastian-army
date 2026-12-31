# J. F. Sebastian Army area notes

Detailed rules and lessons for each part of the project, kept out of AGENTS.md so that file stays short. Read the section of the area you change before you change it; AGENTS.md applies to every task. Keep this file current like AGENTS.md: a change that alters a rule here updates it in the same PR.

## Bridge

- Code: `src/bridge.ts` (the way in), `src/worker-process.ts` (one process), `sim/jf_sim/worker.py`, `schema/run-messages.schema.json`.
- `runSimulation` starts one Python process, sends one request, and settles only after that process has ended, whatever the outcome. What the worker started ends too: they share a process group, and the group is killed. The limit: a process that puts itself in a session of its own leaves the group and lives on; the run waits at most two seconds for what it writes, and `check:simulation-only` keeps our own code from starting any.
- A run has a limit on time, on the size of one message and on the size of all messages. A breach is a `BridgeError` with the code `time` or `size`. Of standard error only the last 2,000 characters are kept.
- A stop is a message first; a worker that does not end within the grace time is killed. The grace time is the caller's while Node lives. The worker also stops when its input closes, for then Node is gone: a guard, a second small process beside it, kills the group five seconds later if the simulation does not listen, even one that holds the interpreter.
- An answer repeats the run, bot, simulator, scenario and seed of its request; any other is refused. A simulation reports the bot it ran, by its own name for it, and refuses one it does not run: a report never carries the name of a bot that did not run.
- `runWorker` can start any Python, so only the bridge calls it, with its one worker; tests use it for workers that misbehave.
- The worker gets no environment of the parent except `PATH`: a key or token in Node's environment never reaches a simulation.

## Simulation

- Code: `sim/jf_sim/`; its Python version and packages are pinned in `sim/pyproject.toml` and `sim/uv.lock`.
- A robot comes in as a design (`schema/robot-design.schema.json`: SI units, z up, drawn standing). `read_robot` in `sim/jf_sim/robot.py` refuses a wrong one by the name of its part or joint; every world, controller and simulator takes the `Robot` it gives, never the design.
- `sim/jf_sim/invented.py` is a robot of guessed sizes to work with until Blueprints holds the real one: no result with it says anything about a robot that will be built.
- `sim/jf_sim/stand_in.py` is not physics. It stays as the bridge's own test, for it answers at once; no robot is judged with it.
- MuJoCo (`mujoco-core`, with NumPy, which it needs) lives in `sim/.venv` alone, pinned with hashes in `sim/uv.lock`. Imported on a Mac it runs `/usr/sbin/sysctl` once; our own code starts no program. Its warnings go to standard error, not into a file. Only `sim/jf_sim/physics.py` imports it; the rest works with the robot, the world and the text of the model.
- Limits of a joint belong inside the model (`mjcf.py`): worked out in Python before each step they came too late, and a hip turned at twice its speed. A geared motor also carries the inertia of its rotor; without it the light legs whip each other round.
- The same request gives the same report on the same computer. Another processor may round differently, and a fall is sensitive to it.
- A controller (`balance.py`, `legs.py`) gets the robot as drawn and `Readings` from its sensors, never the simulation; a judge (`scenarios.py`) gets the true track, never the controller.
- Before a robot is let go it is held still for one second, and the controller learns how far its turning sensor is off. A real robot needs that second too.
- A scenario (`runner.py`) names the controller that has to pass first; every lesser one, down to doing nothing, has to fail, or the scenario asks nothing.
- The tuned values a blueprint cannot know (motor curves, friction, sensor noise) sit in `motors.py` and `sensors.py`, as estimates until F-002-T03 gives each its source.

## MCP server

- Code: `src/mcp.ts` (JSON-RPC over standard input and output), `src/catalogue.ts` (bots and scenarios), `src/ledger.ts` (reports), `src/lines.ts` (the input, line by line). Standard output carries only messages; anything else goes to standard error.
- The catalogue says what each result is worth: a scenario without physics has `physics: false`, in its list and in every report, and a scenario says in words what a pass in it means. Every report carries `meaning`, what it is worth in the simulation's own words, before its result. `motors-off` says that a model is sound, never that a robot stands.
- `choose` in the catalogue decides what may run: a scenario names its bots and its least duration, and anything else is refused before a process starts.
- An input line is at most 64 KiB. An id in use is refused without naming it as the answer's id, for the client would take that for the answer of the first call.
- A report is a file named by the SHA-256 of its bytes. It holds no time and no run number, so the same request gives the same hash.
- The SDK of MCP is for the tests only: they talk to the server through its client. It ships an HTTP server, so `src/` never imports it.

## Real robots

- Phase 2 opens this area, with the owner's yes. Until then `check:simulation-only` keeps it closed.
- The four gates, all required: the owner's yes on an approval card, one yes for one run; a fence (area, and height or depth) held on the robot itself; a stop on the radio that wins over software, a stop in software, and a stop when the link is silent for one second; a passing simulation report whose model, controller and task hashes match the run.
- 𖣂 NERV never drives a motor: it asks this project, and this project refuses what the gates do not allow.
