// The bridge to the simulations: the one way in for the rest of the code. It starts the worker of sim/ and nothing else.
import { runWorker, type RunOptions, type RunRequest, type RunResult } from './worker-process.ts';

export { BridgeError } from './worker-process.ts';
export type { BridgeErrorCode, Progress, Report, RunOptions, RunRequest, RunResult } from './worker-process.ts';

/** Runs one simulation. */
export const runSimulation = (request: RunRequest, options?: RunOptions): Promise<RunResult> =>
  runWorker(['-m', 'jf_sim.worker'], request, options);
