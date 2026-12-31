// The MCP server: four tools, simulation only. `node src/mcp.ts <folder for the reports>` speaks JSON-RPC 2.0 over
// standard input and output, one message per line. A cancelled call, or the end of the input, stops its simulation.
import { randomUUID } from 'node:crypto';
import { Ajv2020, type ValidateFunction } from 'ajv/dist/2020.js';
import { BridgeError, runSimulation } from './bridge.ts';
import { BOTS, choose, chooseController, Refusal, SCENARIOS } from './catalogue.ts';
import { keepReport, readReport } from './ledger.ts';
import { readLines } from './lines.ts';

const MAX_LINE_BYTES = 64 * 1024;
const PROTOCOLS = ['2025-11-25', '2025-06-18', '2025-03-26'];
const ONLY_SIMULATES =
  'This project only simulates. It cannot reach a real robot, and no setting of this tool changes that.';

interface RunArguments {
  bot: string;
  scenario: string;
  seed: number;
  durationS?: number;
  controller?: string;
  on?: string;
}

interface Tool {
  name: string;
  description: string;
  inputSchema: object;
  annotations: object;
  /** Undefined when the call was stopped. */
  call: (args: never, signal: AbortSignal) => object | undefined | Promise<object | undefined>;
}

const reads = { readOnlyHint: true, openWorldHint: false };
const object = (properties: object, required: string[] = []) => ({
  type: 'object',
  properties,
  required,
  additionalProperties: false,
});

const [folder] = process.argv.slice(2);
if (!folder) {
  console.error('Say where the reports are kept: node src/mcp.ts <folder>');
  process.exit(2);
}

/** One simulation at a time: they share the computer with everything else. */
let running = false;

async function runScenario(args: RunArguments, signal: AbortSignal) {
  if (args.on !== undefined && args.on !== 'simulation') throw new Refusal(ONLY_SIMULATES);
  const { seed } = args;
  const chosen = choose(args.bot, args.scenario, args.durationS);
  const { id: scenario, simulator, physics, durationS } = chosen;
  const controller = chooseController(chosen, args.controller);
  if (running) throw new Refusal('Another simulation is running. Wait for its report, or cancel it.');
  running = true;
  try {
    const result = await runSimulation(
      { run: randomUUID(), bot: args.bot, simulator, scenario, seed, durationS, controller },
      { signal },
    );
    if (result.outcome === 'stopped') return undefined;
    // The bot is the one the simulation says it ran.
    const { bot, meaning, versions, passed, why, measures } = result.report;
    const report = {
      bot,
      meaning,
      scenario,
      simulator,
      physics,
      seed,
      durationS,
      controller,
      versions,
      passed,
      why,
      measures,
    };
    return { hash: keepReport(folder!, report), report };
  } finally {
    running = false;
  }
}

function runReport({ hash }: { hash: string }) {
  const report = readReport(folder!, hash);
  if (!report) throw new Refusal(`There is no report ${hash}.`);
  return { hash, report };
}

const TOOLS: Tool[] = [
  {
    name: 'list_bots',
    description: 'The bots of this project.',
    inputSchema: object({}),
    annotations: reads,
    call: () => ({ bots: BOTS }),
  },
  {
    name: 'list_scenarios',
    description:
      'The scenarios, with the bots each is for and what a pass in it says. physics false: it proves nothing about how a robot moves.',
    inputSchema: object({}),
    annotations: reads,
    call: () => ({ scenarios: SCENARIOS }),
  },
  {
    name: 'run_scenario',
    description:
      'Simulates a bot in a scenario and keeps the report; answers with the report and its hash. Only a simulation: it cannot move a real robot. The same bot, scenario, seed, duration and controller give the same report. One at a time; cancel the call to stop it.',
    inputSchema: object(
      {
        bot: { type: 'string', description: 'An id of list_bots' },
        scenario: { type: 'string', description: 'An id of list_scenarios' },
        seed: { type: 'integer', minimum: 0, maximum: 2147483647, description: 'Which of the varied runs' },
        durationS: {
          type: 'number',
          exclusiveMinimum: 0,
          maximum: 3600,
          description: 'Simulated seconds; when left out 30, or the least the scenario needs',
        },
        controller: { type: 'string', description: 'One of the scenario; its first when left out. idle does nothing.' },
        on: { type: 'string', description: '"simulation", also when left out. Anything else is refused.' },
      },
      ['bot', 'scenario', 'seed'],
    ),
    annotations: { readOnlyHint: false, destructiveHint: false, idempotentHint: true, openWorldHint: false },
    call: runScenario,
  },
  {
    name: 'run_report',
    description: 'A kept report, by the hash run_scenario gave. One that was changed since is refused.',
    inputSchema: object({ hash: { type: 'string', pattern: '^[0-9a-f]{64}$' } }, ['hash']),
    annotations: reads,
    call: runReport,
  },
];

const ajv = new Ajv2020();
const checks = new Map<string, ValidateFunction>(TOOLS.map((tool) => [tool.name, ajv.compile(tool.inputSchema)]));

interface Message {
  id?: string | number;
  method?: string;
  params?: { name?: string; arguments?: unknown; protocolVersion?: string; requestId?: string | number };
}

const calls = new Map<string | number, AbortController>();
const send = (message: object) => process.stdout.write(`${JSON.stringify({ jsonrpc: '2.0', ...message })}\n`);

const refuse = (message: string) => send({ id: null, error: { code: -32600, message } });

async function callTool(id: string | number, tool: Tool, args: unknown) {
  const check = checks.get(tool.name)!;
  const stop = new AbortController();
  calls.set(id, stop);
  try {
    if (!check(args)) throw new Refusal(`The request is wrong: ${ajv.errorsText(check.errors, { dataVar: 'it' })}.`);
    const answer = await tool.call(args as never, stop.signal);
    // Whoever cancels a call waits for no answer.
    if (!answer) return;
    send({ id, result: { content: [{ type: 'text', text: JSON.stringify(answer) }], structuredContent: answer } });
  } catch (error) {
    if (!(error instanceof Refusal || error instanceof BridgeError)) console.error(error);
    send({ id, result: { isError: true, content: [{ type: 'text', text: (error as Error).message }] } });
  } finally {
    calls.delete(id);
  }
}

function receive(line: string) {
  let message: Message | null;
  try {
    message = JSON.parse(line) as Message | null;
  } catch {
    return send({ id: null, error: { code: -32700, message: 'This line is not JSON.' } });
  }
  const { id, method, params } = message ?? {};
  if (method === 'notifications/cancelled') return calls.get(params?.requestId ?? '')?.abort();
  // Other notifications, and answers to questions this server never asks.
  if (id === undefined || !method) return;
  if (calls.has(id))
    // Without the id: the answer would pass for that of the first call.
    return refuse(`The id ${id} belongs to a call that has not ended.`);
  if (method === 'ping') return send({ id, result: {} });
  if (method === 'tools/list')
    return send({ id, result: { tools: TOOLS.map(({ call: _call, ...listed }) => listed) } });
  if (method === 'initialize') {
    const asked = params?.protocolVersion ?? '';
    return send({
      id,
      result: {
        protocolVersion: PROTOCOLS.includes(asked) ? asked : PROTOCOLS[0],
        capabilities: { tools: {} },
        serverInfo: { name: 'jf-sebastian-army', version: '0.0.0' },
        instructions: ONLY_SIMULATES,
      },
    });
  }
  if (method !== 'tools/call') return send({ id, error: { code: -32601, message: `There is no method ${method}.` } });
  const tool = TOOLS.find(({ name }) => name === params?.name);
  if (!tool) return send({ id, error: { code: -32602, message: `There is no tool ${params?.name}.` } });
  void callTool(id, tool, params?.arguments ?? {});
}

readLines(process.stdin, MAX_LINE_BYTES, receive, () => refuse(`A line is longer than ${MAX_LINE_BYTES} bytes.`));
// The client is gone: its simulations stop, and Node ends once they have.
process.stdin.on('end', () => calls.forEach((stop) => stop.abort()));
