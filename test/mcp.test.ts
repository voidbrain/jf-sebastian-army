import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { createInterface } from 'node:readline';
import { test, type TestContext } from 'node:test';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { getDefaultEnvironment, StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js';

const root = path.join(import.meta.dirname, '..');
const run = { bot: 'stand-in', scenario: 'stand-in', seed: 7 };

interface Kept {
  hash: string;
  report: {
    passed: boolean;
    physics: boolean;
    meaning: string;
    durationS: number;
    controller?: string;
    versions?: Record<string, string>;
    why?: string;
    measures: Record<string, number>;
  };
}

/** The server as a program of its own, and the official client that talks to it. */
async function connect(t: TestContext) {
  const folder = mkdtempSync(path.join(tmpdir(), 'jf-reports-'));
  const transport = new StdioClientTransport({
    command: process.execPath,
    args: ['src/mcp.ts', folder],
    cwd: root,
    // So that the coverage counts what runs in the server.
    env: { ...getDefaultEnvironment(), NODE_V8_COVERAGE: process.env.NODE_V8_COVERAGE ?? '' },
  });
  const client = new Client({ name: 'test', version: '1.0.0' });
  await client.connect(transport);
  t.after(async () => {
    await client.close();
    rmSync(folder, { recursive: true });
  });
  const call = async <Answer>(name: string, args: object = {}) => {
    const answer = await client.callTool({ name, arguments: { ...args } });
    assert.ok(!answer.isError, JSON.stringify(answer.content));
    assert.deepEqual(JSON.parse((answer.content as { text: string }[])[0]!.text), answer.structuredContent);
    return answer.structuredContent as Answer;
  };
  const refusal = async (name: string, args: object) => {
    const answer = await client.callTool({ name, arguments: { ...args } });
    assert.equal(answer.isError, true);
    return (answer.content as { text: string }[])[0]!.text;
  };
  return { client, transport, folder, call, refusal, reports: () => readdirSync(folder) };
}

const python = (code: string) =>
  execFileSync(path.join(root, 'sim/.venv/bin/python'), ['-c', code], {
    cwd: path.join(root, 'sim'),
    encoding: 'utf8',
  });

test('there are four tools, and only one of them does more than read', async (t) => {
  const { client } = await connect(t);
  const { tools } = await client.listTools();
  assert.deepEqual(
    tools.map(({ name, annotations }) => [name, annotations?.readOnlyHint]),
    [
      ['list_bots', true],
      ['list_scenarios', true],
      ['run_scenario', false],
      ['run_report', true],
    ],
  );
  assert.match(client.getInstructions()!, /only simulates/);
});

test('the lists say what runs in which bot, and that the stand-in is not physics', async (t) => {
  const { call } = await connect(t);
  const { bots } = await call<{ bots: { id: string; description: string }[] }>('list_bots');
  assert.deepEqual(
    bots.map(({ id }) => id),
    ['stand-in', 'invented-balancer'],
  );
  assert.match(bots[1]!.description, /guesses/);
  assert.equal(python('from jf_sim.invented import design; print(design()["name"])').trim(), bots[1]!.id);
  const { scenarios } = await call<{ scenarios: { id: string; physics: boolean; bots: string[] }[] }>('list_scenarios');
  assert.deepEqual(
    scenarios.map(({ id, physics, bots }) => [id, physics, bots]),
    [
      ['stand-in', false, ['stand-in']],
      ['motors-off', true, ['invented-balancer']],
      ['balance', true, ['invented-balancer']],
      ['route', true, ['invented-balancer']],
      ['ramp', true, ['invented-balancer']],
      ['stand-up', true, ['invented-balancer']],
      ['crouch', true, ['invented-balancer']],
      ['crouch-driving', true, ['invented-balancer']],
      ['bump', true, ['invented-balancer']],
    ],
  );
});

test('every scenario runs, and its report is read again by its hash', async (t) => {
  const { call, folder } = await connect(t);
  const { scenarios } = await call<{
    scenarios: { id: string; bots: string[]; simulator: string; physics: boolean }[];
  }>('list_scenarios');
  for (const { id, bots, simulator, physics } of scenarios)
    for (const bot of bots) {
      const kept = await call<Kept>('run_scenario', { bot, scenario: id, seed: 7 });
      const { measures, versions, controller, durationS, meaning, ...report } = kept.report;
      assert.match(meaning, physics ? /^Simulated, with invented sizes/ : /^Arithmetic, not physics/);
      assert.equal(
        controller,
        { 'stand-in': undefined, 'motors-off': 'idle', balance: 'stage-1', route: 'stage-1', ramp: 'stage-1' }[id] ??
          (id === 'stand-in' ? undefined : 'stage-2'),
      );
      assert.equal(durationS, id === 'route' ? 60 : 30);
      if (physics)
        for (const name of ['model', 'controller', 'scenario', 'code'])
          assert.match(versions![name]!, /^[0-9a-f]{64}$/);
      assert.deepEqual(report, {
        bot,
        scenario: id,
        simulator,
        physics,
        seed: 7,
        passed: true,
      });
      assert.ok(measures.finalTiltRad! > 0);
      const bytes = readFileSync(path.join(folder, `${kept.hash}.json`));
      assert.equal(createHash('sha256').update(bytes).digest('hex'), kept.hash);
      assert.deepEqual(await call('run_report', { hash: kept.hash }), kept);
    }
});

test('a controller that does nothing fails the balance, and the report says why', async (t) => {
  const { call } = await connect(t);
  const { report } = await call<Kept>('run_scenario', {
    bot: 'invented-balancer',
    scenario: 'balance',
    seed: 7,
    controller: 'idle',
  });
  assert.equal(report.controller, 'idle');
  assert.equal(report.passed, false);
  assert.match(report.why!, /^It ended after /);
});

test('the same request gives the same hash, another seed another one', async (t) => {
  const { call, reports } = await connect(t);
  const first = await call<Kept>('run_scenario', run);
  const again = await call<Kept>('run_scenario', { ...run, on: 'simulation', durationS: 30 });
  const other = await call<Kept>('run_scenario', { ...run, seed: 8 });
  assert.equal(again.hash, first.hash);
  assert.notEqual(other.hash, first.hash);
  assert.deepEqual(reports().sort(), [`${first.hash}.json`, `${other.hash}.json`].sort());
});

test('a real robot is refused in words that say so, and nothing runs', async (t) => {
  const { refusal, reports } = await connect(t);
  for (const on of ['real', 'robot', 'hardware', ''])
    assert.match(await refusal('run_scenario', { ...run, on }), /only simulates\. It cannot reach a real robot/);
  assert.deepEqual(reports(), []);
});

test('what is not there, cannot run or is asked wrongly is refused by name', async (t) => {
  const { client, refusal, reports } = await connect(t);
  const wrong: [object, RegExp][] = [
    [{ ...run, bot: 'invented-balancer' }, /The scenario stand-in is not for invented-balancer\. It is for stand-in/],
    [{ ...run, bot: 'tail' }, /no bot called tail/],
    [{ ...run, scenario: 'moon' }, /no scenario called moon/],
    [{ ...run, seed: -1 }, /it\/seed must be >= 0/],
    [{ ...run, controller: 'idle' }, /stand-in has no controller to choose/],
    [{ ...run, bot: 'invented-balancer', scenario: 'balance', controller: 'pilot' }, /pilot.*stage-1, idle/],
    [{ ...run, bot: 'invented-balancer', scenario: 'route', durationS: 30 }, /route needs at least 60/],
    [{ ...run, durationS: 0.5 }, /stand-in needs at least 1 simulated second/],
    [{ ...run, durationS: 4000 }, /it\/durationS must be <= 3600/],
    [{ ...run, port: 'x' }, /must NOT have additional properties/],
    [{ bot: 'stand-in', scenario: 'stand-in' }, /'seed'/],
  ];
  for (const [args, words] of wrong) assert.match(await refusal('run_scenario', args), words);
  assert.match(await refusal('run_report', { hash: '0'.repeat(64) }), /There is no report 0{64}/);
  assert.match(await refusal('run_report', { hash: '../../package' }), /it\/hash must match pattern/);
  await assert.rejects(client.callTool({ name: 'drive_robot', arguments: {} }), /There is no tool drive_robot/);
  assert.deepEqual(reports(), []);
});

test('a report that was changed is not given back as the one that was kept', async (t) => {
  const { call, refusal, folder } = await connect(t);
  const { hash } = await call<Kept>('run_scenario', run);
  const file = path.join(folder, `${hash}.json`);
  writeFileSync(file, readFileSync(file, 'utf8').replace('"physics": false', '"physics": true'));
  assert.match(await refusal('run_report', { hash }), /was changed after it was kept/);
});

test('one simulation at a time; a cancelled one stops, leaves no report and makes room', async (t) => {
  const { client, call, refusal, reports } = await connect(t);
  const cancel = new AbortController();
  const long = client.callTool({ name: 'run_scenario', arguments: { ...run, seed: 1, durationS: 3600 } }, undefined, {
    signal: cancel.signal,
  });
  long.catch(() => {});
  assert.match(await refusal('run_scenario', run), /Another simulation is running/);
  cancel.abort('enough');
  await assert.rejects(long);
  // The room is free only once the process has ended.
  let kept: Kept | undefined;
  for (const until = Date.now() + 10_000; !kept && Date.now() < until;)
    kept = await call<Kept>('run_scenario', run).catch(() => undefined);
  assert.deepEqual(reports(), [`${kept!.hash}.json`]);
});

test('a client that closes leaves no server and no report', async (t) => {
  const { client, transport, reports } = await connect(t);
  const pid = transport.pid!;
  const long = client.callTool({ name: 'run_scenario', arguments: { ...run, durationS: 3600 } });
  long.catch(() => {});
  await client.ping();
  await client.close();
  await assert.rejects(long);
  assert.throws(() => process.kill(pid, 0), { code: 'ESRCH' });
  assert.deepEqual(reports(), []);
});

/** What the server answers to these lines, and how it ends. */
async function say(args: string[], lines: string[]) {
  const server = spawn(process.execPath, ['src/mcp.ts', ...args], { cwd: root });
  let out = '';
  let err = '';
  server.stdout.on('data', (chunk) => (out += chunk));
  server.stderr.on('data', (chunk) => (err += chunk));
  server.stdin.end(lines.map((line) => `${line}\n`).join(''));
  const code = await new Promise((done) => server.on('close', done));
  return {
    code,
    err,
    answers: out
      .split('\n')
      .filter(Boolean)
      .map((line) => JSON.parse(line)),
  };
}

test('a broken line and an unknown method get an error, a notification gets nothing', async () => {
  const { code, answers } = await say(
    ['unused'],
    [
      'not json',
      'null',
      '{"jsonrpc":"2.0","method":"notifications/initialized"}',
      '{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":9}}',
      '{"jsonrpc":"2.0","id":1,"method":"resources/list"}',
      '{"jsonrpc":"2.0","id":2,"method":"initialize","params":{"protocolVersion":"1999-01-01"}}',
    ],
  );
  assert.equal(code, 0);
  assert.deepEqual(
    answers.map(({ id, error }) => [id, error?.code]),
    [
      [null, -32700],
      [1, -32601],
      [2, undefined],
    ],
  );
  assert.equal(answers[2].result.protocolVersion, '2025-11-25');
});

test('at the end of its input the server stops its simulation and ends by itself', async () => {
  const args = { ...run, durationS: 3600 };
  const params = { name: 'run_scenario', arguments: args };
  const { code, answers } = await say(
    ['unused'],
    [JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params })],
  );
  // Killed, it would have no code; it waits for the end of the simulation, which leaves no answer.
  assert.equal(code, 0);
  assert.deepEqual(answers, []);
  assert.equal(existsSync(path.join(root, 'unused')), false);
});

test('a line that is too long is refused, with or without its end, and the next one is read', async () => {
  const ping = '{"jsonrpc":"2.0","id":1,"method":"ping"}';
  const long = 'x'.repeat(300_000);
  const { answers } = await say(['unused'], [long, ping, long + long]);
  assert.deepEqual(
    answers.map(({ id, error }) => [id, error?.code, error?.message]),
    [
      [null, -32600, 'A line is longer than 65536 bytes.'],
      [1, undefined, undefined],
      [null, -32600, 'A line is longer than 65536 bytes.'],
    ],
  );
  const { answers: whole } = await say(['unused'], [ping.padEnd(65_536)]);
  assert.deepEqual(whole, [{ jsonrpc: '2.0', id: 1, result: {} }]);
});

test('an id in use is refused, and cancelling it still stops the first call', async () => {
  const folder = mkdtempSync(path.join(tmpdir(), 'jf-reports-'));
  const server = spawn(process.execPath, ['src/mcp.ts', folder], { cwd: root });
  try {
    const answers = createInterface({ input: server.stdout })[Symbol.asyncIterator]();
    const next = async () => JSON.parse((await answers.next()).value as string);
    const write = (message: object) => server.stdin.write(`${JSON.stringify({ jsonrpc: '2.0', ...message })}\n`);
    const start = (id: number, durationS: number) =>
      write({ id, method: 'tools/call', params: { name: 'run_scenario', arguments: { ...run, durationS } } });
    start(1, 3600);
    start(1, 5);
    // Its answer carries no id, or it would pass for the answer of the first.
    assert.deepEqual(await next(), {
      jsonrpc: '2.0',
      id: null,
      error: { code: -32600, message: 'The id 1 belongs to a call that has not ended.' },
    });
    write({ id: 1, method: 'ping' });
    assert.equal((await next()).id, null);
    write({ method: 'notifications/cancelled', params: { requestId: 1 } });
    let answer;
    let id = 2;
    do {
      start(id, 5);
      answer = await next();
      assert.equal(answer.id, id++);
    } while (answer.result.isError);
    assert.deepEqual(readdirSync(folder), [`${answer.result.structuredContent.hash}.json`]);
  } finally {
    server.stdin.end();
    await new Promise((done) => server.on('close', done));
    rmSync(folder, { recursive: true });
  }
});

test('without a folder for the reports it does not start', async () => {
  const { code, err } = await say([], []);
  assert.equal(code, 2);
  assert.match(err, /Say where the reports are kept/);
});
