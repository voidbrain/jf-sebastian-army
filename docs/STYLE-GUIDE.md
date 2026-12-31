# Writing style

The project has no UI and no colour tokens. Its text is messages, reports, README and comments. A page in 𖣂 NERV that shows a run starts in 🧱 Bricks, not here.

- Plain English, short sentences. A message says what happened, then what to do: `The simulation took longer than 60 s and was stopped.`
- A report names its simulator. A stand-in is called a stand-in, and a passed simulation is never called a working robot.
- Numbers carry their unit: `0.3 m`, `20°`, `30 s`. An estimate says that it is one.
- Dates are absolute (`2026-12-30`). One owner per fact: link to it instead of repeating it.

## Errors in code

- A program says what it could not do. Never catch an error and drop it: answer it (show it, return it, throw it on) or leave a comment beside it that says why nothing is done. `check:rules` refuses a new one in JavaScript and TypeScript and counts those that stand; the list only gets shorter.
- A list that was cut says so, with the number that is left ("… and 5 more"): a part is never shown as the whole. Cut with `cut` and `cutLine` from `tools/cut-lists.mjs`, and point `cutListProblems` at each of the project's own lists in a test.
