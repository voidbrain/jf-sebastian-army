# 👺 J. F. Sebastian Army

Simulate the bots first, then control them for real.

A bot is drawn in 🏗️ Blueprints, moves in a simulated world here, and has to pass its tests there before a real one is allowed to try. Today the repository holds the foundation: the tools, the rules and the bridge between its two parts. **There is no robot model yet, and nothing here can drive a real robot.**

## The plan

1. **Simulation only.** One bot on the ground, simple worlds, clear pass checks. The bot is a small two-wheeler with legs: a body and, on each side, a hip joint, a knee joint and a driven wheel. It first learns to balance and drive with its legs held still, then to stand up, crouch and keep its body level.
2. **One real robot, behind four gates.** The owner says yes to each run; the robot stays inside a fenced area; a stop on the radio and in software always wins; and the same task has passed in simulation first.
3. **More worlds and training.** Air and water, learned skills, and a camera pilot: a drone or a wing that flies from its own video, trained in simulation first.

Each phase starts when the one before it works.

The idea of a small two-wheeler with legs came from [a public model](https://www.printables.com/model/1533590). Its page names no licence, so its files are not copied; our robot is drawn by ourselves in Blueprints.

## Run it

Needs Node 24 (24.2 or later) and [uv](https://docs.astral.sh/uv/), which brings the right Python.

```bash
npm ci
npm run sim:install   # Python packages, into sim/.venv
npm run simulate      # one run of the stand-in simulation, through the bridge
npm test
npm run test:sim
npm run trials -- "$PWD/coverage/trials"   # all scenarios twenty times: reports and films, some minutes
```

`npm run simulate` runs a stand-in: a few lines of arithmetic that prove the bridge works. Its report says `"simulator": "stand-in"` and proves nothing about a robot. It stays as the bridge's own test.

## Tools for an agent

`node src/mcp.ts <folder for the reports>` is an MCP server over standard input and output, with four tools: `list_bots`, `list_scenarios`, `run_scenario` and `run_report`. They only simulate: a request for a real robot is refused. The stand-in is not physics. The other scenarios run in [MuJoCo](https://mujoco.org) (Apache 2.0). `motors-off` lets the invented robot fall and says only that its model is sound. In the others it balances, drives a square, climbs a ramp, stands up, crouches and meets a step under one wheel. All of it is an invented robot with guessed sizes, motors and sensor noise: a pass says nothing yet about a robot that will be built.

## Where things are

```
src/        Node 24 TypeScript: the bridge and the MCP server today, the gates later
sim/        Python: the worker and the simulations (uv, Ruff, pytest)
schema/     the messages between the two, checked on both sides, and the form of a robot's design
test/       Node tests, among them the ones across the bridge
tools/      harness tools (copied) and the project's own check-simulation-only
docs/       backlog sources (docs/work), areas, rules, area notes, audits
```

## Working on it

- [AGENTS.md](AGENTS.md): how to work in this repository, for people and coding agents.
- [Backlog](https://github.com/voidbrain/jf-sebastian-army/blob/backlog-views/docs/BACKLOG.md): current bugs and features, with their status and next action ([rules](docs/BACKLOG-RULES.md)); `npm run work:build` writes it locally.
- [docs/areas.json](docs/areas.json): the areas of the three phases.
- [docs/STYLE-GUIDE.md](docs/STYLE-GUIDE.md): how messages, reports and documents talk.

This project adopts [project-harness](https://github.com/voidbrain/project-harness), at the release named in [.harness.json](.harness.json). Licence: [MIT](LICENSE).
