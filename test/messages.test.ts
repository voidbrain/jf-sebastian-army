// The rule "a message or a field between the two parts": the schema, the types, the worker and the tests hold the same
// messages with the same fields. A field added to one of them alone fails here.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
import ts from 'typescript';
import { runSimulation, type RunRequest } from '../src/bridge.ts';

interface Shape {
  type?: string;
  const?: string;
  enum?: string[];
  $ref?: string;
  oneOf?: Shape[];
  required?: string[];
  properties?: Record<string, Shape>;
  additionalProperties?: Shape | false;
}
const { $defs } = JSON.parse(readFileSync('schema/run-messages.schema.json', 'utf8')) as {
  $defs: Record<string, Shape>;
};
const resolve = (shape: Shape): Shape => (shape.$ref ? resolve($defs[shape.$ref.replace('#/$defs/', '')]!) : shape);

/** The TypeScript a schema asks for. */
function typeOf(schema: Shape): string {
  const shape = resolve(schema);
  if (shape.const) return JSON.stringify(shape.const);
  if (shape.enum) return shape.enum.map((value) => JSON.stringify(value)).join(' | ');
  if (shape.type === 'integer') return 'number';
  if (shape.type === 'object' && shape.additionalProperties)
    return `Record<string, ${typeOf(shape.additionalProperties)}>`;
  return shape.type!;
}

const schemaMessages = (direction: 'ToWorker' | 'FromWorker') =>
  Object.fromEntries(
    $defs[direction[0]!.toLowerCase() + direction.slice(1)]!.oneOf!.map(resolve).map((shape) => [
      shape.properties!.type!.const!,
      Object.fromEntries(
        Object.entries(shape.properties!).map(([name, field]) =>
          // TypeScript writes `| undefined` behind the type of a field that may be left out.
          shape.required!.includes(name) ? [name, typeOf(field)] : [`${name}?`, `${typeOf(field)} | undefined`],
        ),
      ),
    ]),
  );

const program = ts.createProgram(['src/worker-process.ts'], { ...ts.getDefaultCompilerOptions(), strict: true });
const checker = program.getTypeChecker();
const source = program.getSourceFile('src/worker-process.ts')!;

const typeMessages = (direction: string) => {
  const alias = source.statements.find(
    (node): node is ts.TypeAliasDeclaration => ts.isTypeAliasDeclaration(node) && node.name.text === direction,
  );
  assert.ok(alias, `src/worker-process.ts has no type ${direction}`);
  const union = checker.getTypeAtLocation(alias) as ts.UnionType;
  return Object.fromEntries(
    union.types.map((type) => {
      const fields = Object.fromEntries(
        type.getProperties().map((field) => {
          const optional = (field.flags & ts.SymbolFlags.Optional) !== 0;
          const text = checker.typeToString(checker.getTypeOfSymbolAtLocation(field, alias));
          return [field.name + (optional ? '?' : ''), text];
        }),
      );
      return [JSON.parse(fields.type!) as string, fields];
    }),
  );
};

for (const direction of ['ToWorker', 'FromWorker'] as const)
  test(`the types of ${direction} are those of the schema`, () => {
    assert.deepEqual(typeMessages(direction), schemaMessages(direction));
  });

test('the worker reads every field of a request', () => {
  const python = readdirSync('sim/jf_sim')
    .filter((name) => name.endsWith('.py'))
    .map((name) => readFileSync(`sim/jf_sim/${name}`, 'utf8'))
    .join('\n');
  const read = new Set([...python.matchAll(/\brequest(?:\["|\.get\(")(\w+)"/g)].map(([, name]) => name));
  assert.deepEqual(
    [...read].sort(),
    Object.keys(schemaMessages('ToWorker').run!)
      .map((name) => name.replace('?', ''))
      .sort(),
  );
});

test('the real worker sends every message of the schema, with all its fields', async () => {
  const request: RunRequest = {
    run: 'run-1',
    bot: 'stand-in',
    simulator: 'stand-in',
    scenario: 'stand-in',
    seed: 7,
    durationS: 1,
  };
  const sent: object[] = [];
  // The second one names who drove and what ran, and says why it failed.
  const falls = { bot: 'invented-balancer', simulator: 'mujoco', scenario: 'balance', controller: 'idle' } as const;
  for (const run of [request, { ...request, ...falls, durationS: 30 }]) {
    const result = await runSimulation(run, { onProgress: (progress) => sent.push(progress) });
    assert.ok(result.outcome === 'finished');
    sent.push(result.report);
  }
  // The input ends at once: that stops a run of an hour, and a scenario nobody knows fails before.
  for (const [scenario, durationS] of [
    ['stand-in', 3600],
    ['moon', 1],
  ])
    sent.push(...answers({ type: 'run', ...request, scenario, durationS }));
  const fields: Record<string, string[]> = {};
  for (const message of sent as { type: string }[])
    fields[message.type] = [...new Set([...(fields[message.type] ?? []), ...Object.keys(message)])].sort();
  assert.deepEqual(
    fields,
    Object.fromEntries(
      Object.entries(schemaMessages('FromWorker')).map(([type, all]) => [
        type,
        Object.keys(all)
          .map((name) => name.replace('?', ''))
          .sort(),
      ]),
    ),
  );
});

function answers(message: object): object[] {
  return execFileSync('sh', ['-c', '.venv/bin/python -m jf_sim.worker || true'], {
    cwd: 'sim',
    input: `${JSON.stringify(message)}\n`,
    encoding: 'utf8',
    stdio: 'pipe',
  })
    .trim()
    .split('\n')
    .map((line) => JSON.parse(line) as object);
}
