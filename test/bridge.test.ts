import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';
import { BridgeError, runSimulation, type BridgeErrorCode, type RunRequest } from '../src/bridge.ts';

const request: RunRequest = { run: 'run-1', scenario: 'stand-in', seed: 7, durationS: 5 };

const refuses = (code: BridgeErrorCode, text: RegExp) => (error: unknown) => {
  assert.ok(error instanceof BridgeError, String(error));
  assert.equal(error.code, code);
  assert.match(error.message, text);
  return true;
};

/** A worker that reads its request and then does what `python` says, to see how Node takes it. */
const worker = (python: string) => ({
  workerArgs: ['-c', `import json, os, sys, time\nrequest = json.loads(sys.stdin.readline())\n${python}`],
});

const alive = (pid: number) => {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
};

// The real worker, across the join.

test('a run gives progress and then a report that names its simulator', async () => {
  const progress: number[] = [];
  const result = await runSimulation(request, { onProgress: ({ simulatedS }) => progress.push(simulatedS) });
  assert.deepEqual(progress, [1, 2, 3, 4, 5]);
  assert.ok(result.outcome === 'finished');
  const { measures, ...report } = result.report;
  assert.deepEqual(report, {
    type: 'report',
    run: 'run-1',
    simulator: 'stand-in',
    scenario: 'stand-in',
    seed: 7,
    passed: true,
  });
  assert.ok(measures.finalTiltRad! > 0 && measures.finalTiltRad! < 0.09);
});

test('the same request gives the same report, another seed another one', async () => {
  const [first, again, other] = await Promise.all([
    runSimulation(request),
    runSimulation(request),
    runSimulation({ ...request, seed: 8 }),
  ]);
  assert.deepEqual(first, again);
  assert.notDeepEqual(first, other);
});

test('a scenario that does not exist is told in the words of the simulation', async () => {
  await assert.rejects(
    runSimulation({ ...request, scenario: 'moon' }),
    refuses('simulation', /no scenario called moon/),
  );
});

/** The real worker with an invented simulation in place of the stand-in. */
const simulating = (python: string) => ({
  workerArgs: [
    '-c',
    `import os, time\nfrom jf_sim import stand_in, worker\ndef simulate(request, stopping):\n${python}\nos._exit(worker.main(simulate))`,
  ],
});

test('a stop ends the real worker by itself, long before the grace time', async () => {
  const stop = new AbortController();
  const started = performance.now();
  const result = await runSimulation(request, {
    ...simulating(`    while not stopping():
        yield {"type": "progress", "run": request["run"], "simulatedS": 0}
        time.sleep(0.01)`),
    signal: stop.signal,
    onProgress: () => stop.abort(),
    limits: { graceMs: 30_000 },
  });
  assert.deepEqual(result, { outcome: 'stopped' });
  assert.ok(performance.now() - started < 20_000);
});

test('a run that is stopped before it starts does not start', async () => {
  assert.deepEqual(await runSimulation(request, { signal: AbortSignal.abort() }), { outcome: 'stopped' });
});

test('what a library prints does not reach the messages', async () => {
  const noisy = simulating(`    print("from a library", flush=True)
    yield from stand_in.simulate(request, stopping)`);
  assert.equal((await runSimulation(request, noisy)).outcome, 'finished');
});

// Both sides read the one schema: what Node would refuse to send, the worker refuses to take.

const wrong: [string, object][] = [
  ['a run without a name', { ...request, run: '' }],
  ['a field nobody knows', { ...request, robot: 'real' }],
  ['a seed that is not whole', { ...request, seed: 1.5 }],
  ['no duration', { ...request, durationS: 0 }],
  ['a duration in words', { ...request, durationS: '5' }],
];
for (const [name, message] of wrong)
  test(`both sides refuse ${name}`, async () => {
    await assert.rejects(runSimulation(message as RunRequest), refuses('request', /The request is wrong/));
    const answer = execWorker(JSON.stringify({ type: 'run', ...message }));
    assert.deepEqual(answer, {
      type: 'failed',
      message: 'ValueError: A message does not fit the schema (toWorker).',
    });
  });

function execWorker(line: string): unknown {
  try {
    execFileSync('.venv/bin/python', ['-m', 'jf_sim.worker'], { cwd: 'sim', input: `${line}\n`, stdio: 'pipe' });
  } catch (error) {
    return JSON.parse((error as { stdout: Buffer }).stdout.toString());
  }
  return assert.fail('The worker took the message.');
}

// Workers that misbehave.

test('a run that takes too long is stopped, and killed when it does not listen', async () => {
  let pid = 0;
  await assert.rejects(
    runSimulation(request, {
      ...worker(`print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": os.getpid()}), flush=True)
time.sleep(60)`),
      onProgress: ({ simulatedS }) => (pid = simulatedS),
      limits: { timeMs: 1500, graceMs: 100 },
    }),
    refuses('time', /longer than 1.5 s/),
  );
  assert.ok(pid > 0);
  assert.equal(alive(pid), false);
});

test('a message over the limit is refused, with or without its end', async () => {
  const limits = { messageBytes: 1000 };
  for (const end of ['\\n', ''])
    await assert.rejects(
      runSimulation(request, { ...worker(`sys.stdout.write("x" * 5000 + "${end}")`), limits }),
      refuses('size', /longer than 1000 bytes/),
    );
});

test('endless output is refused', async () => {
  await assert.rejects(
    runSimulation(request, {
      ...worker('while True: print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 1}))'),
      limits: { outputBytes: 10_000 },
    }),
    refuses('size', /more than 10000 bytes/),
  );
});

const report = '{"type": "stopped", "run": "run-1"}';
const misbehaviour: [string, string, BridgeErrorCode, RegExp][] = [
  ['a line that is not JSON', 'print("hello")', 'message', /not JSON/],
  [
    'NaN, which Python writes and JSON does not know',
    'print(json.dumps({"simulatedS": float("nan")}))',
    'message',
    /not JSON/,
  ],
  ['a message outside the schema', 'print(json.dumps({"type": "drive"}))', 'message', /wrong message/],
  ['an answer for another run', `print('{"type": "stopped", "run": "run-2"}')`, 'message', /another run/],
  ['a message after the last one', `print('${report}')\nprint('${report}')`, 'message', /after its last/],
  ['an end without a report', 'sys.exit("out of memory")', 'process', /exit code 1\). out of memory/],
];
for (const [name, python, code, text] of misbehaviour)
  test(`Node refuses ${name}`, async () => {
    await assert.rejects(runSimulation(request, worker(python)), refuses(code, text));
  });

test('what the worker starts ends with it, and the run does not wait for it', async () => {
  for (const output of ['', ', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL']) {
    let pid = 0;
    const started = performance.now();
    await assert.rejects(
      runSimulation(request, {
        ...worker(`import subprocess
child = subprocess.Popen(["sleep", "30"]${output})
print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": child.pid}), flush=True)
sys.exit(3)`),
        onProgress: ({ simulatedS }) => (pid = simulatedS),
      }),
      refuses('process', /exit code 3/),
    );
    assert.ok(performance.now() - started < 20_000);
    assert.ok(pid > 0);
    // The system removes a killed orphan a moment later.
    for (let i = 0; alive(pid) && i < 100; i++) await new Promise((done) => setTimeout(done, 50));
    assert.equal(alive(pid), false);
  }
});

test('an error of the caller while it takes progress ends the run and is given back', async () => {
  const own = new Error('the page is gone');
  const onProgress = () => {
    throw own;
  };
  await assert.rejects(runSimulation(request, { onProgress }), (error) => error === own);
});

test('a stop is a stop, also when the time limit passes meanwhile', async () => {
  const stop = new AbortController();
  const result = await runSimulation(request, {
    ...worker(`print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 0}), flush=True)
sys.stdin.readline()
time.sleep(1.5)
print('{"type": "stopped", "run": "run-1"}')`),
    signal: stop.signal,
    onProgress: () => stop.abort(),
    limits: { timeMs: 1000, graceMs: 30_000 },
  });
  assert.deepEqual(result, { outcome: 'stopped' });
});

test('a crash after a stop is told as a crash', async () => {
  const stop = new AbortController();
  await assert.rejects(
    runSimulation(request, {
      ...worker(`print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 0}), flush=True)
sys.stdin.readline()
sys.exit("disk full")`),
      signal: stop.signal,
      onProgress: () => stop.abort(),
    }),
    refuses('process', /disk full/),
  );
});

test('the worker does not see the environment of Node', async () => {
  process.env.JF_TEST_TOKEN = 'invented';
  try {
    await assert.rejects(
      runSimulation(request, worker('sys.exit(f"token: {os.environ.get(\'JF_TEST_TOKEN\')}")')),
      refuses('process', /token: None/),
    );
  } finally {
    delete process.env.JF_TEST_TOKEN;
  }
});
