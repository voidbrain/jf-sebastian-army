// `npm run simulate`: one run of the stand-in simulation through the bridge. Ctrl-C stops it cleanly.
import { randomUUID } from 'node:crypto';
import { runSimulation } from './bridge.ts';

const stop = new AbortController();
process.once('SIGINT', () => stop.abort());

const result = await runSimulation(
  { run: randomUUID(), bot: 'stand-in', simulator: 'stand-in', scenario: 'stand-in', seed: 1, durationS: 30 },
  { signal: stop.signal },
);
console.log(JSON.stringify(result, null, 2));
