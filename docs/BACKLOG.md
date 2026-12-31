# J. F. Sebastian Army backlog

Current work ledger, reviewed 30 December 2026 against main `8271e23`, generated from [record sources](work/records) and [steps](work/tasks) by `npm run work:build`: edit those, not this file. [Areas](areas.json) · [Rules](BACKLOG-RULES.md) · [Archive](archive/README.md) · [Reading the records](#how-to-use-this-file).

<!-- totals:start -->
**Remaining effort:** 29 h agent + 1 h owner across 15 open steps of 5 features. Generated from the task files.
<!-- totals:end -->

## Work items

Bugs (B-) and features (F-) in one list, most urgent first.

### <a id="f-002"></a>[✨ F-002](#top)

**A robot model for MuJoCo, generated from its design**

| Status | Priority | Effort | Remaining | Depends on | Unlocks | Agent | Procedures | Decisions |
|---|---|---|---|---|---|:---:|:---:|:---:|
| 🔴 Open | 🔶 P2 | 🟡 Medium | 1.5 h agent + 0.25 h owner | — | [F-003-T06](#f-003-t06) | 🤖 | ⏳ 🧑‍🔧 | — |

💻 **→** Next: F-002-T03 — The real design in, with its tuned values in one file (Planned).

| | |
|---|---|
| **Issue** | A simulation needs the robot as bodies, joints, motors and sensors. The first robot is the two-wheeler with legs: a body and, on each side, a hip joint, a knee joint and a driven wheel (six driven joints), an IMU in the body, and distance sensors as eyes. |
| **Reproduce** | Ask for a robot to simulate: there is none. |
| **Check** | The model made from the design loads and steps in MuJoCo; its masses, sizes and the limits of its six joints are those of the design; the few values a design cannot know sit in one reviewed file. |

**Feature steps**

| Effort | Step | Estimate | Actual | Remaining | Status | Depends on | Unlocks | Areas | Who | PRs |
|---|---|---|---|---|---|---|---|---|:---:|---|
| 🟡 Medium | <a id="f-002-t03"></a>F-002-T03 — The real design in, with its tuned values in one file | 1.5 h | 0 h | 1.5 h | Planned | — | [F-002-T04](#f-002-t04), [F-003-T06](#f-003-t06) | robot-models | 🤖 | — |
| 🟢 Small | <a id="f-002-t04"></a>F-002-T04 — Owner: look over the tuned values | — | 0 h | 0 h agent + 0.25 h owner | Planned | [F-002-T03](#f-002-t03) | — | robot-models | ⏳ 🧑‍🔧 | — |
| 🟡 Medium | **Total** | 7.5 h (3 of 5 steps) | 0 h (0 of 5 steps recorded) | 1.5 h agent + 0.25 h owner | 3 of 5 completed | | | | | |

<details><summary>Done steps (3)</summary>

| Effort | Step | Estimate | Actual | Status | PRs |
|---|---|---|---|---|---|
| — | <a id="f-002-t01"></a>F-002-T01 — The robot between design and simulator: bodies, six joints, motors, sensors | 3 h | 0 h | Completed | [PR #4](https://github.com/voidbrain/jf-sebastian-army/pull/4) implemented; [PR #5](https://github.com/voidbrain/jf-sebastian-army/pull/5) later points of the reader; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main |
| — | <a id="f-002-t02"></a>F-002-T02 — Write the model for MuJoCo, and load it | 3 h | 0 h | Completed | [PR #7](https://github.com/voidbrain/jf-sebastian-army/pull/7) implemented; [PR #14](https://github.com/voidbrain/jf-sebastian-army/pull/14) opened by NERV from coding/f-002-t02-f5acf6fc |
| — | <a id="f-002-t05"></a>F-002-T05 — Owner: choose the robot from the pictures | — | 0 h | Completed | — |

</details>

<details>
<summary>Next action, estimates and evidence</summary>

[Full notes & evidence](work/records/F-002.md) · [Notes](work/notes/F-002/)

| Field | Value |
|---|---|
| PR / evidence | Steps: F-002-T01: [PR #4](https://github.com/voidbrain/jf-sebastian-army/pull/4) implemented; [PR #5](https://github.com/voidbrain/jf-sebastian-army/pull/5) later points of the reader; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main; evidence: 1 entry, newest 2026-12-30 The independent reader, on 4a2a93db2 (pull request #4): verified. The rule on inertia gave no wrong answer for 300,000 random solids; the form of a design is read, and a wrong one refused, correctly. No simulator has loaded the robot. · F-002-T02: [PR #7](https://github.com/voidbrain/jf-sebastian-army/pull/7) implemented; [PR #14](https://github.com/voidbrain/jf-sebastian-army/pull/14) opened by NERV from coding/f-002-t02-f5acf6fc · F-002-T05: evidence: 1 entry, newest 2026-12-30 The owner in chat, from two pictures: "b. skip a". B is the two-wheeler with legs; the plain two-wheeler is out.. — |
| Components | — |
| Decisions | — |
| Opened | 2026-12-30 |
| Verification | Pending |
| Reviewed | 2026-12-30 |

</details>

---

### <a id="f-004"></a>[✨ F-004](#top)

**An MCP server so that NERV can run a simulation**

| Status | Priority | Effort | Remaining | Depends on | Unlocks | Agent | Procedures | Decisions |
|---|---|---|---|---|---|:---:|:---:|:---:|
| 🔴 Open | 🔶 P2 | 🟡 Medium | 2.25 h | [F-003-T03](#f-003-t03) | [F-003-T04](#f-003-t04) | 🤖 | — | — |

💻 **→** Next: F-004-T02 — A report names the bot that ran, and the server holds against bad input (Implemented; verification pending).

| | |
|---|---|
| **Issue** | NERV should be able to say which bots and scenarios there are, run one in simulation and read its report. |
| **Reproduce** | Ask NERV to send the robot round its route in simulation: there is no tool for it. |
| **Check** | A client lists bots and scenarios, runs one and reads the report. No tool can move a real robot, and a request for one is refused in clear words. |

**Feature steps**

| Effort | Step | Estimate | Actual | Remaining | Status | Depends on | Unlocks | Areas | PRs |
|---|---|---|---|---|---|---|---|---|---|
| 🟢 Small | <a id="f-004-t02"></a>F-004-T02 — A report names the bot that ran, and the server holds against bad input | 0.75 h | 0 h | 0.25 h | Implemented; verification pending | — | — | mcp-server | [PR #6](https://github.com/voidbrain/jf-sebastian-army/pull/6) implemented |
| 🟡 Medium | <a id="f-004-t01"></a>F-004-T01 — The tools list&#95;bots, list&#95;scenarios, run&#95;scenario and run&#95;report | 2 h | 0 h | 2 h | Planned | [F-003-T03](#f-003-t03) | [F-003-T04](#f-003-t04) | mcp-server | [PR #5](https://github.com/voidbrain/jf-sebastian-army/pull/5) the four tools, with the stand-in alone; open until a scenario of F-003-T03 runs |
| 🟡 Medium | **Total** | 2.75 h | 0 h (0 of 2 steps recorded) | 2.25 h | 0 of 2 completed | | | | |

<details>
<summary>Next action, estimates and evidence</summary>

[Full notes & evidence](work/records/F-004.md)

| Field | Value |
|---|---|
| PR / evidence | Steps: F-004-T01: [PR #5](https://github.com/voidbrain/jf-sebastian-army/pull/5) the four tools, with the stand-in alone; open until a scenario of F-003-T03 runs · F-004-T02: [PR #6](https://github.com/voidbrain/jf-sebastian-army/pull/6) implemented. — |
| Components | — |
| Decisions | — |
| Opened | 2026-12-30 |
| Verification | Pending |
| Reviewed | 2026-12-30 |

</details>

---

### <a id="f-003"></a>[✨ F-003](#top)

**Worlds, controllers and pass checks for the two-wheeler with legs**

| Status | Priority | Effort | Remaining | Depends on | Unlocks | Agent | Procedures | Decisions |
|---|---|---|---|---|---|:---:|:---:|:---:|
| 🔴 Open | 🔶 P2 | 🟣 Very large | 13.5 h agent + 0.5 h owner | [F-004-T01](#f-004-t01), [F-002-T03](#f-002-t03) | [F-004-T01](#f-004-t01), [F-005-T01](#f-005-t01) | 🤖 | ⏳ 🧑‍🔧 | — |

💻 **→** Next: F-003-T01 — Worlds as code: floor, ramp, obstacles, a bump under one wheel (Planned).

| | |
|---|---|
| **Issue** | A robot is ready for the next phase only when it does its tasks in simulation, again and again, with things a little different each time. |
| **Reproduce** | Ask whether the robot can balance, drive a route, climb a ramp or stand up: nothing can tell. |
| **Check** | Each scenario runs 20 times with mass (±10 %), friction and sensor noise varied, and all 20 pass. A controller that does nothing fails every one. The report names the model, controller and scenario by hash, and the owner accepts it. |

**Feature steps**

| Effort | Step | Estimate | Actual | Remaining | Status | Depends on | Unlocks | Areas | Who |
|---|---|---|---|---|---|---|---|---|:---:|
| 🟡 Medium | <a id="f-003-t01"></a>F-003-T01 — Worlds as code: floor, ramp, obstacles, a bump under one wheel | 2 h | 0 h | 2 h | Planned | — | [F-003-T02](#f-003-t02) | worlds-checks | 🤖 |
| 🟡 Medium | <a id="f-003-t02"></a>F-003-T02 — Controller, stage 1: balance and drive with the legs held in one pose | 2.5 h | 0 h | 2.5 h | Planned | [F-003-T01](#f-003-t01) | [F-003-T03](#f-003-t03) | worlds-checks | ⏳ 🤖 |
| 🟡 Medium | <a id="f-003-t03"></a>F-003-T03 — The runner: 20 varied runs, a controller that does nothing, a report and a video | 2 h | 0 h | 2 h | Planned | [F-003-T02](#f-003-t02) | [F-003-T05](#f-003-t05), [F-004-T01](#f-004-t01) | worlds-checks | ⏳ 🤖 |
| 🔴 Large | <a id="f-003-t05"></a>F-003-T05 — Controller, stage 2: legs that stand up, crouch and keep the body level | 5 h | 0 h | 5 h | Planned | [F-003-T03](#f-003-t03) | [F-003-T06](#f-003-t06) | worlds-checks | ⏳ 🤖 |
| 🟡 Medium | <a id="f-003-t06"></a>F-003-T06 — Scenarios with legs: stand up, crouch and rise, a bump under one wheel | 2 h | 0 h | 2 h | Planned | [F-003-T05](#f-003-t05), [F-002-T03](#f-002-t03) | [F-003-T04](#f-003-t04) | worlds-checks | ⏳ 🤖 |
| 🟢 Small | <a id="f-003-t04"></a>F-003-T04 — Owner: watch the videos, read the report, accept phase 1 | — | 0 h | 0 h agent + 0.5 h owner | Planned | [F-003-T06](#f-003-t06), [F-004-T01](#f-004-t01) | [F-005-T01](#f-005-t01) | worlds-checks | ⏳ 🧑‍🔧 |
| 🟣 Very large | **Total** | 13.5 h (5 of 6 steps) | 0 h (0 of 6 steps recorded) | 13.5 h agent + 0.5 h owner | 0 of 6 completed | | | | |

<details>
<summary>Next action, estimates and evidence</summary>

[Full notes & evidence](work/records/F-003.md)

| Field | Value |
|---|---|
| PR / evidence | — |
| Components | — |
| Decisions | — |
| Opened | 2026-12-30 |
| Verification | Pending |
| Reviewed | 2026-12-30 |

</details>

---

### <a id="f-001"></a>[✨ F-001](#top)

**The repository, its checks and the bridge to Python**

| Status | Priority | Effort | Remaining | Depends on | Unlocks | Agent | Procedures | Decisions |
|---|---|---|---|---|---|:---:|:---:|:---:|
| 🟡 Implemented | 🔶 P2 | 🟢 Small | 0.25 h | — | — | 🤖 | — | — |

💻 **→** Next: F-001-T07 — Harness 18.2.0 and 18.3.0: written instructions are counted, the lander can ask first, the switches have their own job (Implemented; verification pending).

| | |
|---|---|
| **Issue** | The project needs a place to work: rules, checks, and a safe way for the Node part to run a simulation written in Python. |
| **Reproduce** | Clone the repository before this record: it holds a licence and nothing else. |
| **Check** | Every check of the harness is green in CI for both languages, and a run crosses the bridge with its limits on time and size, its schema and its clean stop tested. |

**Feature steps**

| Effort | Step | Estimate | Actual | Remaining | Status | Areas | Who | PRs |
|---|---|---|---|---|---|---|:---:|---|
| 🟢 Small | <a id="f-001-t07"></a>F-001-T07 — Harness 18.2.0 and 18.3.0: written instructions are counted, the lander can ask first, the switches have their own job | — | 0 h | 0.25 h | Implemented; verification pending | foundation | 🤖 | [PR #9](https://github.com/voidbrain/jf-sebastian-army/pull/9) built |
| 🟢 Small | **Total** | 4.75 h (4 of 9 steps) | 0 h (0 of 9 steps recorded) | 0.25 h | 8 of 9 completed | | | |

<details><summary>Done steps (8)</summary>

| Effort | Step | Estimate | Actual | Status | PRs |
|---|---|---|---|---|---|
| — | <a id="f-001-t01"></a>F-001-T01 — Owner: yes to create the repository | — | 0 h | Completed | — |
| — | <a id="f-001-t02"></a>F-001-T02 — Harness, Node 24 TypeScript, and Python in sim/, all checked in CI | 2 h | 0 h | Completed | [PR #1](https://github.com/voidbrain/jf-sebastian-army/pull/1) implemented; [PR #2](https://github.com/voidbrain/jf-sebastian-army/pull/2) what a second reader found, repaired; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main |
| — | <a id="f-001-t03"></a>F-001-T03 — The bridge: one Python worker per run, JSON lines, one schema on both sides | 1.5 h | 0 h | Completed | [PR #1](https://github.com/voidbrain/jf-sebastian-army/pull/1) implemented; [PR #2](https://github.com/voidbrain/jf-sebastian-army/pull/2) what a second reader found, repaired; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main |
| — | <a id="f-001-t04"></a>F-001-T04 — Owner: protect main, and switch on GitHub's two alerts | — | 0 h | Completed | — |
| — | <a id="f-001-t05"></a>F-001-T05 — Four later points on the bridge and the simulation-only check | 0.75 h | 0 h | Completed | [PR #3](https://github.com/voidbrain/jf-sebastian-army/pull/3) implemented; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main |
| — | <a id="f-001-t06"></a>F-001-T06 — A steady test of endless output, and modules reached through a second name | 0.5 h | 0 h | Completed | [PR #4](https://github.com/voidbrain/jf-sebastian-army/pull/4) implemented; [PR #5](https://github.com/voidbrain/jf-sebastian-army/pull/5) later points of the reader; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main |
| — | <a id="f-001-t08"></a>F-001-T08 — Harness 18.4.0 and 18.5.0: dropped errors, fixed waits and names that do not exist are counted, a repair answers eight lines | — | 0 h | Completed | [PR #12](https://github.com/voidbrain/jf-sebastian-army/pull/12) built; [PR #13](https://github.com/voidbrain/jf-sebastian-army/pull/13) opened by NERV from coding/f-001-t08-f3e5e2b5 |
| — | <a id="f-001-t09"></a>F-001-T09 — Harness 18.6.0: every pull request says what it repairs, check:fast is complete, and the tests run once a week on another day | — | 0 h | Completed | [PR #15](https://github.com/voidbrain/jf-sebastian-army/pull/15) recorded; [PR #16](https://github.com/voidbrain/jf-sebastian-army/pull/16) opened by NERV from coding/f-001-t09-21817af1 |

</details>

<details>
<summary>Next action, estimates and evidence</summary>

[Full notes & evidence](work/records/F-001.md) · [Notes](work/notes/F-001/)

| Field | Value |
|---|---|
| PR / evidence | Steps: F-001-T01: evidence: 1 entry, newest 2026-12-30 The owner in chat: "create jf". The public repository exists since that day. · F-001-T02: [PR #1](https://github.com/voidbrain/jf-sebastian-army/pull/1) implemented; [PR #2](https://github.com/voidbrain/jf-sebastian-army/pull/2) what a second reader found, repaired; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main; step review: a reader in a fresh context, 2026-12-30: no must-fix; its should-fix findings in code, check and texts are repaired in the same change, each code repair with a test. A second reader, 2026-12-30: ready, no must-fix; ten findings, repaired in pull request #2, a failing test first for each repair in code; evidence: 1 entry, newest 2026-12-30 A reader in a fresh context, on b4b9ce71d: harness 18.0.1 is checked in CI, 46 rules with 0 open, every action pinned to a commit, links to a robot are refused with tests. CI green on pull request #2. · F-001-T03: [PR #1](https://github.com/voidbrain/jf-sebastian-army/pull/1) implemented; [PR #2](https://github.com/voidbrain/jf-sebastian-army/pull/2) what a second reader found, repaired; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main; step review: a reader in a fresh context, 2026-12-30: no must-fix; its should-fix findings in code, check and texts are repaired in the same change, each code repair with a test. A second reader, 2026-12-30: ready, no must-fix; ten findings, repaired in pull request #2, a failing test first for each repair in code; evidence: 1 entry, newest 2026-12-30 A reader in a fresh context, on b4b9ce71d: tests with the real worker show progress and one report, five wrong requests refused on both sides, the time limit with the worker and its child ended, a stop, and the kill of one that does not listen. For the size limits only the refusal was tested then; pull request #3 tests that the process is gone too. · F-001-T04: evidence: 1 entry, newest 2026-12-30 The owner's yes in chat: "protect and switch". Read on GitHub the same day: main requires check, administrators included; Dependabot alerts and security updates and CodeQL are on; the job protection is green on main. · F-001-T05: [PR #3](https://github.com/voidbrain/jf-sebastian-army/pull/3) implemented; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main; evidence: 1 entry, newest 2026-12-30 An independent reader in a fresh context, on 07d8fe168 (main, pull request #3 merged): verified. He found two things beside it, now F-001-T06: the test of endless output failed 1 of 15 times though the bridge was right, and the check missed a module reached through a second name. · F-001-T06: [PR #4](https://github.com/voidbrain/jf-sebastian-army/pull/4) implemented; [PR #5](https://github.com/voidbrain/jf-sebastian-army/pull/5) later points of the reader; [PR #17](https://github.com/voidbrain/jf-sebastian-army/pull/17) read on main; evidence: 1 entry, newest 2026-12-30 The independent reader, on 4a2a93db2 (pull request #4): verified. The test of endless output failed 0 times in 30 runs; a second name for a module is refused, also through a lambda; before the repair 4 Node and 12 Python tests failed. · F-001-T07: [PR #9](https://github.com/voidbrain/jf-sebastian-army/pull/9) built · F-001-T08: [PR #12](https://github.com/voidbrain/jf-sebastian-army/pull/12) built; [PR #13](https://github.com/voidbrain/jf-sebastian-army/pull/13) opened by NERV from coding/f-001-t08-f3e5e2b5 · F-001-T09: [PR #15](https://github.com/voidbrain/jf-sebastian-army/pull/15) recorded; [PR #16](https://github.com/voidbrain/jf-sebastian-army/pull/16) opened by NERV from coding/f-001-t09-21817af1. — |
| Components | — |
| Decisions | — |
| Opened | 2026-12-30 |
| Verification | Pending |
| Reviewed | 2026-12-31 |

</details>

---

### <a id="f-005"></a>[✨ F-005](#top)

**A camera pilot: a drone or the wing flies from its own video**

| Status | Priority | Effort | Remaining | Depends on | Unlocks | Agent | Procedures | Decisions |
|---|---|---|---|---|---|:---:|:---:|:---:|
| 🔴 Open | 🔹 P3 | 🟣 Very large | 11.5 h agent + 0.25 h owner | [F-003-T04](#f-003-t04) | — | ⏳ | — | ⏳ 🤔 |

💻 **→** Next: F-005-T01 — Read the public project and say what to take over (Planned).

| | |
|---|---|
| **Issue** | A pilot that sees only what the camera sees, a little late and with noise, could land on a marked spot or follow a line on the ground. It is trained and proven in simulation first. |
| **Reproduce** | Ask for a flight steered by the video alone: ArduPilot flies by GPS, and nothing here reads a camera. |
| **Check** | In simulation, a drone or the wing does one task from its own video, with the delay and noise of a real link, in 20 varied runs that all pass; one that flies blind fails. No real flight is part of this record. |

**Feature steps**

| Effort | Step | Estimate | Actual | Remaining | Status | Depends on | Unlocks | Areas | Who |
|---|---|---|---|---|---|---|---|---|:---:|
| 🟡 Medium | <a id="f-005-t01"></a>F-005-T01 — Read the public project and say what to take over | 1.5 h | 0 h | 1.5 h | Planned | [F-003-T04](#f-003-t04) | [F-005-T02](#f-005-t02) | camera-pilot | ⏳ 🤖 |
| 🟢 Small | <a id="f-005-t02"></a>F-005-T02 — Owner: a drone or the wing first, and its first task | — | 0 h | 0 h agent + 0.25 h owner | Planned | [F-005-T01](#f-005-t01) | [F-005-T03](#f-005-t03) | camera-pilot | ⏳ 🤔 |
| 🟡 Medium | <a id="f-005-t03"></a>F-005-T03 — A simulated flight with a camera, its delay and its noise | 4 h | 0 h | 4 h | Planned | [F-005-T02](#f-005-t02) | [F-005-T04](#f-005-t04) | camera-pilot | ⏳ 🤖 |
| 🔴 Large | <a id="f-005-t04"></a>F-005-T04 — Train the pilot and check it | 6 h | 0 h | 6 h | Planned | [F-005-T03](#f-005-t03) | — | camera-pilot | ⏳ 🤖 |
| 🟣 Very large | **Total** | 11.5 h (3 of 4 steps) | 0 h (0 of 4 steps recorded) | 11.5 h agent + 0.25 h owner | 0 of 4 completed | | | | |

<details>
<summary>Next action, estimates and evidence</summary>

[Full notes & evidence](work/records/F-005.md)

| Field | Value |
|---|---|
| PR / evidence | — |
| Components | — |
| Decisions | — |
| Opened | 2026-12-30 |
| Verification | Pending |
| Reviewed | 2026-12-30 |

</details>

---


## How to use this file

| Status | Requirements | Next statuses and conditions | Priority cue |
|---|---|---|---|
| **🔴 Open** | Reproducible bug or agreed capability; scope and next action recorded. | - **Investigate** if cause/scope is uncertain<br>- **Implemented** when code is complete<br>- **Blocked** if a named dependency prevents progress<br>- **Closed** if cancelled/superseded, with reason. | Coloured |
| **🟠 Investigate** | Report and unanswered question recorded; next diagnostic identified. | - **Open** when scope/cause is established<br>- **Implemented** when fixed<br>- **Blocked** if evidence/dependency is unavailable<br>- **Closed** if duplicate/not reproducible after documented investigation, with reason. | Coloured |
| **🟡 Implemented** | Code exists; required verification remains pending. | - **Verified** when all acceptance checks pass (automated ones: the merged PR's green CI run)<br>- Open or Investigate if a check fails<br>- **Blocked** if a required check cannot proceed. | Coloured |
| **🟢 Verified** | All acceptance checks passed; date, method and evidence recorded, including human/device checks when required. | - **Closed** when no action remains and resolution is recorded<br>- **Open** or **Investigate** if new evidence invalidates verification. Do not leave completed items here indefinitely. | Coloured |
| **🟣 Blocked** | Specific blocker, affected work/check and resume condition recorded. | - Return to **Open**, **Investigate** or **Implemented** when unblocked<br>- **Verified** only after all checks pass<br>- **Closed** if cancelled/superseded, with reason. | Grey ◻️ |
| **🔵 Closed** | Resolution recorded and item archived. | - **Open** or **Investigate** if reopened by new evidence<br>Retain ID, original Opened date and historical closure record. | Grey ◻️ |

Follow [Backlog rules](BACKLOG-RULES.md) for updating records, reconciling PR/CI evidence, stale-state review, closure/archiving, human dependencies and table validation. Preserve stable IDs and existing user edits.

Each item shows its ID and title, a summary table (status with its colour, priority, effort size; with source-owned records also remaining time, Depends on, Unlocks and Procedures and Decisions, 🧑 where the record or one of its ready steps waits on that kind of human action), the human or next action, and Issue / Reproduce / Check. Expand the closed details for next actions, estimate rationale, PR history, dates and verification. Effort, from the remaining agent hours (owner time apart): 🟢 Small ≤1 h · 🟡 Medium ≤4 h · 🔴 Large ≤8 h · 🟣 Very large more; work still estimated in days: 🟢 Small ≤1 day · 🟡 Medium 2–3 days · 🔴 Large ≥4 days. Status and verification evidence describe progress; effort is an estimate of work still required. A `---` line ends every item.
