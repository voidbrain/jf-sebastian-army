import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';
import { BridgeError, runSimulation, type BridgeErrorCode, type RunOptions, type RunRequest } from '../src/bridge.ts';
import { runWorker } from '../src/worker-process.ts';

const request: RunRequest = {
  run: 'run-1',
  bot: 'stand-in',
  simulator: 'stand-in',
  scenario: 'stand-in',
  seed: 7,
  durationS: 5,
};

const refuses = (code: BridgeErrorCode, text: RegExp) => (error: unknown) => {
  assert.ok(error instanceof BridgeError, String(error));
  assert.equal(error.code, code);
  assert.match(error.message, text);
  return true;
};

/** Runs a worker that reads its request and then does what `python` says, to see how Node takes it. */
const misbehave = (python: string, options?: RunOptions) =>
  runWorker(
    ['-c', `import json, os, sys, time\nrequest = json.loads(sys.stdin.readline())\n${python}`],
    request,
    options,
  );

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
    bot: 'stand-in',
    simulator: 'stand-in',
    scenario: 'stand-in',
    seed: 7,
    meaning: 'Arithmetic, not physics: it says nothing about a robot.',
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

/** Runs the real worker with an invented simulation in place of the stand-in. */
const simulate = (python: string, options?: RunOptions, before = '') =>
  runWorker(
    [
      '-c',
      `import os, time\nfrom jf_sim import stand_in, worker\n${before}\ndef simulate(request, stopping):\n${python}\nworker.main(simulate)`,
    ],
    request,
    options,
  );

test('a stop ends the real worker by itself, long before the grace time', async () => {
  const stop = new AbortController();
  const started = performance.now();
  const result = await simulate(
    `    while not stopping():
        yield {"type": "progress", "run": request["run"], "simulatedS": 0}
        time.sleep(0.01)`,
    { signal: stop.signal, onProgress: () => stop.abort(), limits: { graceMs: 30_000 } },
  );
  assert.deepEqual(result, { outcome: 'stopped' });
  assert.ok(performance.now() - started < 20_000);
});

test('a run that is stopped before it starts does not start', async () => {
  assert.deepEqual(await runSimulation(request, { signal: AbortSignal.abort() }), { outcome: 'stopped' });
});

test('what a library prints does not reach the messages', async () => {
  const result = await simulate(`    print("from a library", flush=True)
    yield from stand_in.simulate(request, stopping)`);
  assert.equal(result.outcome, 'finished');
});

// Both sides read the one schema: what Node would refuse to send, the worker refuses to take.

test('the simulation refuses a bot it does not run', async () => {
  await assert.rejects(
    runSimulation({ ...request, bot: 'invented-balancer' }),
    refuses('simulation', /The stand-in runs no bot called invented-balancer/),
  );
});

const wrong: [string, object][] = [
  ['a run without a name', { ...request, run: '' }],
  ['a run without a bot', { ...request, bot: undefined }],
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
    misbehave(
      `print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": os.getpid()}), flush=True)
time.sleep(60)`,
      { onProgress: ({ simulatedS }) => (pid = simulatedS), limits: { timeMs: 1500, graceMs: 100 } },
    ),
    refuses('time', /longer than 1.5 s/),
  );
  assert.ok(pid > 0);
  assert.equal(alive(pid), false);
});

const sendsItsPid = 'print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": os.getpid()}), flush=True)';

test('a message over the limit is refused, with or without its end, and its process is gone', async () => {
  for (const end of ['\\n', '']) {
    let pid = 0;
    await assert.rejects(
      misbehave(`${sendsItsPid}\nsys.stdout.write("x" * 5000 + "${end}")\nsys.stdout.flush()\ntime.sleep(60)`, {
        onProgress: ({ simulatedS }) => (pid = simulatedS),
        limits: { messageBytes: 1000 },
      }),
      refuses('size', /longer than 1000 bytes/),
    );
    assert.ok(pid > 0);
    assert.equal(alive(pid), false);
  }
});

test('endless output is refused, and its process is gone', async () => {
  let pid = 0;
  await assert.rejects(
    misbehave(`while True: ${sendsItsPid}`, {
      onProgress: ({ simulatedS }) => (pid = simulatedS),
      // More than a pipe gives at once (64 KiB): the first messages are read before the limit is passed.
      limits: { outputBytes: 200_000 },
    }),
    refuses('size', /more than 200000 bytes/),
  );
  assert.ok(pid > 0);
  assert.equal(alive(pid), false);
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
  [
    'a report for another bot',
    'del request["durationS"]\nprint(json.dumps({**request, "type": "report", "bot": "tail", "meaning": "x", "passed": True, "measures": {}}))',
    'message',
    /another run/,
  ],
  ['a message after the last one', `print('${report}')\nprint('${report}')`, 'message', /after its last/],
  ['an end without a report', 'sys.exit("out of memory")', 'process', /exit code 1\). out of memory/],
];
for (const [name, python, code, text] of misbehaviour)
  test(`Node refuses ${name}`, async () => {
    await assert.rejects(misbehave(python), refuses(code, text));
  });

test('what the worker starts ends with it, and the run does not wait for it', async () => {
  for (const output of ['', ', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL']) {
    let pid = 0;
    const started = performance.now();
    await assert.rejects(
      misbehave(
        `import subprocess
child = subprocess.Popen(["sleep", "30"]${output})
print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": child.pid}), flush=True)
sys.exit(3)`,
        { onProgress: ({ simulatedS }) => (pid = simulatedS) },
      ),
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
  const result = await misbehave(
    `print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 0}), flush=True)
sys.stdin.readline()
time.sleep(1.5)
print('{"type": "stopped", "run": "run-1"}')`,
    { signal: stop.signal, onProgress: () => stop.abort(), limits: { timeMs: 1000, graceMs: 30_000 } },
  );
  assert.deepEqual(result, { outcome: 'stopped' });
});

test('a crash after a stop is told as a crash', async () => {
  const stop = new AbortController();
  await assert.rejects(
    misbehave(
      `print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 0}), flush=True)
sys.stdin.readline()
sys.exit("disk full")`,
      { signal: stop.signal, onProgress: () => stop.abort() },
    ),
    refuses('process', /disk full/),
  );
});

test('the worker does not see the environment of Node', async () => {
  process.env.JF_TEST_TOKEN = 'invented';
  try {
    await assert.rejects(
      misbehave('sys.exit(f"token: {os.environ.get(\'JF_TEST_TOKEN\')}")'),
      refuses('process', /token: None/),
    );
  } finally {
    delete process.env.JF_TEST_TOKEN;
  }
});

test('a process that left the group and holds the output does not hold the run', async () => {
  // One worker ends by itself, the other one at the time limit.
  for (const [end, code, text] of [
    ['sys.exit(3)', 'process', /exit code 3\). last words/],
    ['time.sleep(30)', 'time', /longer than 1.5 s/],
  ] as const) {
    let pid = 0;
    const started = performance.now();
    try {
      await assert.rejects(
        misbehave(
          `import subprocess
child = subprocess.Popen(["sleep", "25"], start_new_session=True)
print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": child.pid}), flush=True)
print("last words", file=sys.stderr, flush=True)
${end}`,
          { onProgress: ({ simulatedS }) => (pid = simulatedS), limits: { timeMs: 1500, graceMs: 100 } },
        ),
        refuses(code, text),
      );
      assert.ok(performance.now() - started < 15_000);
    } finally {
      if (pid) process.kill(pid, 'SIGKILL');
    }
  }
});

test('a report for another scenario or seed is refused', async () => {
  for (const other of [{ scenario: 'moon' }, { seed: 8 }])
    await assert.rejects(
      simulate(`    for message in stand_in.simulate(request, stopping):
        yield {**message, **${JSON.stringify(other)}} if message["type"] == "report" else message`),
      refuses('message', /another run/),
    );
});

test('whatever the caller throws or rejects while it takes progress ends the run and is given back', async () => {
  const own = new Error('the disk is full');
  const endless = `    while not stopping():
        yield {"type": "progress", "run": request["run"], "simulatedS": 0}
        time.sleep(0.01)`;
  const callbacks: [() => unknown, unknown][] = [
    [() => Promise.reject(own), own],
    [
      () => {
        throw undefined;
      },
      undefined,
    ],
  ];
  for (const [onProgress, expected] of callbacks) {
    const outcome = await simulate(endless, { onProgress, limits: { timeMs: 10_000 } }).then(
      () => assert.fail('The run went on.'),
      (error: unknown) => ({ error }),
    );
    assert.deepEqual(outcome, { error: expected });
  }
});

test('a computer with no file left to open gives a BridgeError, and Node lives on', () => {
  const script = `
import { openSync } from 'node:fs';
import { runSimulation } from './src/bridge.ts';
void [process.stdout, process.stderr]; // opened now: later there is no file left for them
try { for (;;) openSync('package.json'); } catch {}
await runSimulation(${JSON.stringify(request)}, { limits: { timeMs: 200 } }).catch((error) => console.log(error.name, error.code));
await new Promise((done) => setTimeout(done, 600));
console.log('alive');`;
  const output = execFileSync(
    'sh',
    ['-c', 'ulimit -n 128 && exec "$0" --input-type=module -e "$1"', process.execPath, script],
    { encoding: 'utf8', stdio: 'pipe' },
  );
  assert.equal(output, 'BridgeError process\nalive\n');
});

test('of standard error the last 2,000 characters are kept', async () => {
  await assert.rejects(
    misbehave('sys.exit("lost" + "x" * 1999)'),
    (error: Error) => error.message.endsWith(` ${'x'.repeat(1999)}`) && !error.message.includes('lost'),
  );
});

test('a worker that closed its input can still be stopped', async () => {
  const stop = new AbortController();
  const result = await misbehave(
    `os.close(0)
print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 0}), flush=True)
time.sleep(30)`,
    { signal: stop.signal, onProgress: () => stop.abort(), limits: { graceMs: 500 } },
  );
  assert.deepEqual(result, { outcome: 'stopped' });
});

test('once the time limit has passed, neither a stop nor more progress changes the outcome', async () => {
  const stop = new AbortController();
  let taken = 0;
  let takenAtStop = 0;
  const later = setTimeout(() => {
    takenAtStop = taken;
    stop.abort();
  }, 1300);
  await assert.rejects(
    misbehave(
      `while True:
    print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": 1}), flush=True)
    time.sleep(0.02)`,
      { signal: stop.signal, onProgress: () => taken++, limits: { timeMs: 1000, graceMs: 800 } },
    ),
    refuses('time', /longer than 1 s/),
  );
  clearTimeout(later);
  assert.ok(stop.signal.aborted);
  assert.ok(takenAtStop > 0);
  assert.equal(taken, takenAtStop);
});

test('the grace time of the caller counts, also when it is longer than the one of the guard', async () => {
  const stop = new AbortController();
  const result = await simulate(
    `    yield {"type": "progress", "run": request["run"], "simulatedS": 0}
    while not stopping(): time.sleep(0.01)
    time.sleep(1)`,
    { signal: stop.signal, onProgress: () => stop.abort(), limits: { graceMs: 30_000 } },
    'worker.GRACE_S = 0.2',
  );
  // Killed after 0.2 s, it would have ended without this last message.
  assert.deepEqual(result, { outcome: 'stopped' });
});

test('a promise the caller rejects after the run has settled signals nobody', async (t) => {
  let fail = (_error: Error) => {};
  const late = new Promise((_resolve, reject) => (fail = reject));
  await runSimulation({ ...request, durationS: 1 }, { onProgress: () => late });
  const kill = t.mock.method(process, 'kill', () => true);
  fail(new Error('too late'));
  await new Promise((done) => setImmediate(done));
  assert.equal(kill.mock.callCount(), 0);
});

test('a process that left the group and keeps writing after a stop does not hold the run', async () => {
  const stop = new AbortController();
  const started = performance.now();
  let pid = 0;
  try {
    const result = await misbehave(
      `import subprocess
child = subprocess.Popen([sys.executable, "-c", """import json, os, time
for _ in range(1000):
    print(json.dumps({"type": "progress", "run": "run-1", "simulatedS": os.getpid()}), flush=True)
    time.sleep(0.02)
"""], start_new_session=True)
time.sleep(30)`,
      {
        signal: stop.signal,
        onProgress: ({ simulatedS }) => {
          pid = simulatedS;
          stop.abort();
        },
        limits: { graceMs: 200 },
      },
    );
    assert.deepEqual(result, { outcome: 'stopped' });
    assert.ok(performance.now() - started < 10_000);
  } finally {
    if (pid && alive(pid)) process.kill(pid, 'SIGKILL');
  }
});

test('a simulation that asks Python to exit is a failure like any other', async () => {
  await assert.rejects(
    simulate('    yield __import__("sys").exit("no model")'),
    refuses('simulation', /SystemExit: no model/),
  );
});
