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

export interface RunRequest {
  run: string;
  simulator: 'stand-in';
  scenario: string;
  /** The same seed gives the same report. */
  seed: number;
  durationS: number;
}

export interface Progress {
  type: 'progress';
  run: string;
  simulatedS: number;
}

export interface Report {
  type: 'report';
  run: string;
  simulator: 'stand-in';
  scenario: string;
  seed: number;
  passed: boolean;
  measures: Record<string, number>;
}

type FromWorker = Progress | Report | { type: 'stopped'; run: string } | { type: 'failed'; message: string };

export type RunResult = { outcome: 'finished'; report: Report } | { outcome: 'stopped' };

export interface RunOptions {
  /** Aborting asks the simulation to stop; one that does not is killed after `graceMs`. */
  signal?: AbortSignal;
  onProgress?: (progress: Progress) => void;
  limits?: Partial<Limits>;
}

interface Limits {
  timeMs: number;
  graceMs: number;
  messageBytes: number;
  outputBytes: number;
}

const LIMITS: Limits = { timeMs: 60_000, graceMs: 2_000, messageBytes: 64 * 1024, outputBytes: 4 * 1024 * 1024 };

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

/** Runs one simulation in the Python process these arguments start. Settles only after its process has ended, so a run never leaves one behind. */
export async function runWorker(args: string[], request: RunRequest, options: RunOptions = {}): Promise<RunResult> {
  const { signal, onProgress } = options;
  const limits = { ...LIMITS, ...options.limits };
  const message = { type: 'run', ...request };
  if (!isRequest(message))
    throw new BridgeError('request', `The request is wrong: ${ajv.errorsText(isRequest.errors)}.`);
  if (signal?.aborted) return { outcome: 'stopped' };
  if (!existsSync(PYTHON))
    throw new BridgeError('process', 'The Python packages are not installed. Run `npm run sim:install`.');

  // The worker gets PATH and nothing else of this environment: no key or token reaches a simulation.
  // It leads a process group of its own, so whatever it starts ends with it.
  const worker = spawn(PYTHON, args, { cwd: SIM_FOLDER, env: { PATH: process.env.PATH }, detached: true });

  return new Promise((resolve, reject) => {
    let failure: unknown;
    let last: Exclude<FromWorker, Progress> | undefined;
    let unread = Buffer.alloc(0);
    let received = 0;
    let stderr = '';
    let grace: NodeJS.Timeout | undefined;
    let killed = false;

    const kill = () => {
      try {
        if (worker.pid) process.kill(-worker.pid, 'SIGKILL');
      } catch {
        // The whole group has ended already.
      }
    };

    const fail = (code: BridgeErrorCode, text: string) => {
      failure ??= new BridgeError(code, text);
      kill();
    };
    const stop = () => {
      if (grace) return;
      worker.stdin.end(`${JSON.stringify({ type: 'stop', run: request.run })}\n`);
      grace = setTimeout(() => {
        killed = true;
        kill();
      }, limits.graceMs);
    };
    const stopForCaller = () => {
      clearTimeout(timer);
      stop();
    };
    // First of all: without a listener, a process that cannot start would end Node.
    worker.on('error', (error) => {
      failure ??= new BridgeError('process', `The simulation could not start: ${error.message}`);
    });

    const timer = setTimeout(() => {
      failure ??= new BridgeError('time', `The simulation took longer than ${limits.timeMs / 1000} s and was stopped.`);
      stop();
    }, limits.timeMs);

    const readLine = (line: string) => {
      let parsed: unknown;
      try {
        parsed = JSON.parse(line);
      } catch {
        return fail('message', 'The simulation sent a line that is not JSON.');
      }
      if (!isFromWorker(parsed))
        return fail('message', `The simulation sent a wrong message: ${ajv.errorsText(isFromWorker.errors)}.`);
      if (last) return fail('message', 'The simulation sent a message after its last one.');
      if ('run' in parsed && parsed.run !== request.run)
        return fail('message', 'The simulation answered for another run.');
      if (parsed.type !== 'progress') {
        last = parsed;
        return;
      }
      try {
        onProgress?.(parsed);
      } catch (error) {
        failure = error;
        kill();
      }
    };

    worker.stdout.on('data', (chunk: Buffer) => {
      if (failure) return;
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

    worker.on('exit', kill);
    worker.on('close', (code) => {
      clearTimeout(timer);
      clearTimeout(grace);
      signal?.removeEventListener('abort', stopForCaller);
      if (failure) reject(failure);
      else if (last?.type === 'failed') reject(new BridgeError('simulation', last.message));
      else if (last?.type === 'report' && code === 0) resolve({ outcome: 'finished', report: last });
      else if (signal?.aborted && (killed || (last?.type === 'stopped' && code === 0))) resolve({ outcome: 'stopped' });
      else
        reject(
          new BridgeError('process', `The simulation ended without a report (exit code ${code}). ${stderr}`.trim()),
        );
    });

    signal?.addEventListener('abort', stopForCaller, { once: true });
    worker.stdin.write(`${JSON.stringify(message)}\n`);
  });
}
