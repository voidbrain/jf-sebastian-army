# J. F. Sebastian Army area notes

Detailed rules and lessons for each part of the project, kept out of AGENTS.md so that file stays short. Read the section of the area you change before you change it; AGENTS.md applies to every task. Keep this file current like AGENTS.md: a change that alters a rule here updates it in the same PR.

## Bridge

- Code: `src/bridge.ts`, `sim/jf_sim/worker.py`, `schema/run-messages.schema.json`.
- `runSimulation` starts one Python process, sends one request, and settles only after that process has ended, whatever the outcome: a run leaves no process behind, nor one the worker started: they share a process group, and the group is killed.
- A run has a limit on time, on the size of one message and on the size of all messages. A breach is a `BridgeError` with the code `time` or `size`. Of standard error only the last 2,000 characters are kept.
- A stop is a message first; a worker that does not end within the grace time is killed. The worker also stops when its input closes, and ends itself five seconds later if the simulation does not listen, so it does not outlive Node.
- The worker gets no environment of the parent except `PATH`: a key or token in Node's environment never reaches a simulation.

## Simulation

- Code: `sim/jf_sim/`; its Python version and packages are pinned in `sim/pyproject.toml` and `sim/uv.lock`.
- `sim/jf_sim/stand_in.py` is not physics. It goes when the first MuJoCo run exists.
- The tuned values a blueprint cannot know (motor curves, friction, sensor noise) will sit in one reviewed file beside the generated model.

## Real robots

- Phase 2 opens this area, with the owner's yes. Until then `check:simulation-only` keeps it closed.
- The four gates, all required: the owner's yes on an approval card, one yes for one run; a fence (area, and height or depth) held on the robot itself; a stop on the radio that wins over software, a stop in software, and a stop when the link is silent for one second; a passing simulation report whose model, controller and task hashes match the run.
- 𖣂 NERV never drives a motor: it asks this project, and this project refuses what the gates do not allow.
