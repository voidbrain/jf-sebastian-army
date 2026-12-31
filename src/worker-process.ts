// One Python process per run, one JSON message per line, both ways. Only src/bridge.ts and the tests come here, for
// `args` can run anything; check:simulation-only refuses every other file of src/.
// Every message is checked here and in sim/jf_sim/worker.py against the same schema/run-messages.schema.json.
import { spawn } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { Ajv2020, type ValidateFunction } from 'ajv/dist/2020.js';

const SIM_FOLDER = fileURLToPath(new URL('../sim/', import.meta.url));
const PYTHON = `${SIM_FOLDER}.venv/bin/python`;
const STDERR_KEPT = 2000;
/** How long the output may stay silent once the worker has ended, before a run stops waiting for its end. */
const DRAIN_MS = 250;
/** The longest it is waited for: a process that left the group may go on writing. */
const DRAIN_MAX_MS = 2000;

export interface RunRequest {
  run: string;
  bot: string;
  simulator: 'stand-in' | 'mujoco';
  scenario: string;
  /** The same seed gives the same report. */
  seed: number;
  durationS: number;
  /** Who drives; left out where nothing is driven. */
  controller?: string;
}

export interface Progress {
  type: 'progress';
  run: string;
  simulatedS: number;
}

export interface Report {
  type: 'report';
  run: string;
  /** The bot that ran. */
  bot: string;
  simulator: 'stand-in' | 'mujoco';
  scenario: string;
  seed: number;
  controller?: string;
  /** What a result of this simulation is worth, in its own words. */
  meaning: string;
  /** The SHA-256 of model, controller, scenario and code, and the simulator with its version. */
  versions?: Record<string, string>;
  passed: boolean;
  /** Why it did not pass. */
  why?: string;
  measures: Record<string, number>;
}

export type ToWorker = (RunRequest & { type: 'run' }) | { type: 'stop'; run: string };

export type FromWorker = Progress | Report | { type: 'stopped'; run: string } | { type: 'failed'; message: string };

export type RunResult = { outcome: 'finished'; report: Report } | { outcome: 'stopped' };

export interface RunOptions {
  /** Aborting asks the simulation to stop; one that does not is killed after `graceMs`. */
  signal?: AbortSignal;
  /** An error it throws ends the run and is given back; so does a promise it rejects while the run goes on. */
  onProgress?: (progress: Progress) => unknown;
  limits?: Partial<Limits>;
}

interface Limits {
  timeMs: number;
  graceMs: number;
  messageBytes: number;
  outputBytes: number;
}

const LIMITS: Limits = { timeMs: 60_000, graceMs: 2_000, messageBytes: 64 * 1024, outputBytes: 4 * 1024 * 1024 };

/** What an answer repeats of its request. */
const ASKED = ['run', 'bot', 'simulator', 'scenario', 'seed', 'controller'] as const;

/** What went wrong: a limit (time, or the size of one message or of all of them), a wrong message, a failure the simulation reported, or its process. */
export type BridgeErrorCode = 'request' | 'time' | 'size' | 'message' | 'simulation' | 'process';

export class BridgeError extends Error {
  readonly code: BridgeErrorCode;
  constructor(code: BridgeErrorCode, message: string) {
    super(message);
    this.name = 'BridgeError';
    this.code = code;
  }
}

const ajv = new Ajv2020();
ajv.addSchema(JSON.parse(readFileSync(new URL('../schema/run-messages.schema.json', import.meta.url), 'utf8')));
const isRequest: ValidateFunction = ajv.compile({ $ref: 'run-messages#/$defs/run' });
const isFromWorker: ValidateFunction<FromWorker> = ajv.compile({ $ref: 'run-messages#/$defs/fromWorker' });

/** Runs one simulation in the Python process these arguments start. Settles only after its process has ended. */
export async function runWorker(args: string[], request: RunRequest, options: RunOptions = {}): Promise<RunResult> {
  const { signal, onProgress } = options;
  const limits = { ...LIMITS, ...options.limits };
  const message: ToWorker = { ...request, type: 'run' };
  if (!isRequest(message))
    throw new BridgeError('request', `The request is wrong: ${ajv.errorsText(isRequest.errors)}.`);
  if (signal?.aborted) return { outcome: 'stopped' };
  if (!existsSync(PYTHON))
    throw new BridgeError('process', 'The Python packages are not installed. Run `npm run sim:install`.');

  // The worker gets PATH and nothing else of this environment: no key or token reaches a simulation.
  // It leads a process group of its own, which is killed as a whole.
  const worker = spawn(PYTHON, args, { cwd: SIM_FOLDER, env: { PATH: process.env.PATH }, detached: true });

  return new Promise((resolve, reject) => {
    // First of all: without a listener, a process that cannot start would end Node.
    worker.on('error', (error) =>
      reject(new BridgeError('process', `The simulation could not start: ${error.message}`)),
    );
    // No process: the error above is on its way, and with no file left to open there are no streams either.
    if (!worker.pid) return;

    let failure: { error: unknown } | undefined;
    let last: Exclude<FromWorker, Progress> | undefined;
    let unread = Buffer.alloc(0);
    let received = 0;
    let stderr = '';
    let grace: NodeJS.Timeout | undefined;
    let killed = false;
    let drain: NodeJS.Timeout | undefined;
    let endedAt: number | undefined;

    const kill = () => {
      // Once the worker has ended, its group's number may belong to others.
      if (endedAt !== undefined) return;
      try {
        process.kill(-worker.pid!, 'SIGKILL');
      } catch {
        // The whole group has ended already.
      }
    };

    const failWith = (error: unknown) => {
      failure ??= { error };
      kill();
    };
    const fail = (code: BridgeErrorCode, text: string) => failWith(new BridgeError(code, text));
    const line = (toWorker: ToWorker) => `${JSON.stringify(toWorker)}\n`;
    const stop = () => {
      if (grace) return;
      // The input stays open: it ends with Node, and then the guard counts its own grace time.
      worker.stdin.write(line({ type: 'stop', run: request.run }));
      grace = setTimeout(() => {
        killed = endedAt === undefined;
        kill();
      }, limits.graceMs);
    };
    const stopForCaller = () => {
      clearTimeout(timer);
      stop();
    };
    const timer = setTimeout(() => {
      failure ??= {
        error: new BridgeError('time', `The simulation took longer than ${limits.timeMs / 1000} s and was stopped.`),
      };
      stop();
    }, limits.timeMs);

    const readLine = (text: string) => {
      let parsed: unknown;
      try {
        parsed = JSON.parse(text);
      } catch {
        return fail('message', 'The simulation sent a line that is not JSON.');
      }
      if (!isFromWorker(parsed))
        return fail('message', `The simulation sent a wrong message: ${ajv.errorsText(isFromWorker.errors)}.`);
      if (last) return fail('message', 'The simulation sent a message after its last one.');
      const answered = parsed as Partial<Report>;
      if (ASKED.some((name) => name in answered && request[name] !== undefined && answered[name] !== request[name]))
        return fail('message', 'The simulation answered for another run.');
      if (parsed.type !== 'progress') {
        last = parsed;
        return;
      }
      try {
        Promise.resolve(onProgress?.(parsed)).catch(failWith);
      } catch (error) {
        failWith(error);
      }
    };

    worker.stdout.on('data', (chunk: Buffer) => {
      if (failure) return;
      if (endedAt !== undefined && performance.now() - endedAt < DRAIN_MAX_MS) drain?.refresh();
      received += chunk.length;
      if (received > limits.outputBytes)
        return fail('size', `The simulation sent more than ${limits.outputBytes} bytes in all.`);
      unread = Buffer.concat([unread, chunk]);
      let end = unread.indexOf(10);
      while (end !== -1 && end <= limits.messageBytes && !failure) {
        readLine(unread.toString('utf8', 0, end));
        unread = unread.subarray(end + 1);
        end = unread.indexOf(10);
      }
      if (!failure && unread.length > limits.messageBytes)
        fail('size', `The simulation sent a message longer than ${limits.messageBytes} bytes.`);
    });
    worker.stderr.on('data', (chunk: Buffer) => {
      stderr = (stderr + chunk.toString('utf8')).slice(-STDERR_KEPT);
    });
    // A worker that ended early closes its input; how it ended is told by `close`.
    worker.stdin.on('error', () => {});

    worker.on('exit', () => {
      kill();
      endedAt = performance.now();
      // A process that left the group may hold the output open for ever: `close` comes once both are destroyed.
      drain = setTimeout(() => {
        worker.stdout.destroy();
        worker.stderr.destroy();
      }, DRAIN_MS);
    });
    worker.on('close', (code) => {
      clearTimeout(timer);
      clearTimeout(grace);
      clearTimeout(drain);
      signal?.removeEventListener('abort', stopForCaller);
      if (failure) reject(failure.error);
      else if (last?.type === 'failed') reject(new BridgeError('simulation', last.message));
      else if (last?.type === 'report' && code === 0) resolve({ outcome: 'finished', report: last });
      else if (signal?.aborted && (killed || (last?.type === 'stopped' && code === 0))) resolve({ outcome: 'stopped' });
      else
        reject(
          new BridgeError('process', `The simulation ended without a report (exit code ${code}). ${stderr}`.trim()),
        );
    });

    signal?.addEventListener('abort', stopForCaller, { once: true });
    worker.stdin.write(line(message));
  });
}
