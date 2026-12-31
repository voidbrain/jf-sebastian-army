#!/usr/bin/env node
// `npm run check:simulation-only`: this code only simulates and can reach no real robot (AGENTS.md, "Architecture").
// It holds the imports of src/ and sim/ (its tests and its installed packages left out) and the dependencies they ship
// with to the lists below, and refuses the usual ways round them. Each language is read with its own parser, so a remark
// is never mistaken for code; check-simulation-only.py is the half for Python. It is a guard against mistakes: a name or
// a device path put together from pieces, or one that comes from outside the code, is for the reviewer to see.
// Adding to a list is a reviewed change with its reason; a link to a machine (radio, serial port, Bluetooth, network,
// GPIO, MAVLink) is never added before the owner's yes to phase 2 and its four gates.
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

// A list after a name: only these files.
const NODE_IMPORTS = {
  'node:child_process': ['src/worker-process.ts'], // starts the Python worker, and only there
  'node:crypto': null,
  'node:fs': null,
  'node:url': null,
  'ajv/dist/2020.js': null,
};
const PROCESS_FILE = 'src/worker-process.ts'; // can start any Python: the bridge alone comes to it
const BRIDGE = 'src/bridge.ts';
const WORKER = "['-m', 'jf_sim.worker']"; // all the bridge may start
const PROCESS_MEMBERS = [
  ...['argv', 'cwd', 'env', 'exit', 'exitCode', 'kill', 'on', 'once', 'pid', 'stderr', 'stdin', 'stdout'],
];
const PYTHON_IMPORTS = [
  ...[
    'collections',
    'dataclasses',
    'hashlib',
    'json',
    'math',
    'os',
    'pathlib',
    'random',
    'select',
    'signal',
    'struct',
    'sys',
    'threading',
    'time',
    'zlib',
  ],
  ...['typing', 'jsonschema', 'jf_sim'],
];
// Without their parts, or those they are a part of. A list after a name: only these files.
const PYTHON_ALONE = {
  mujoco: ['sim/jf_sim/physics.py'], // physics; its viewer and its plugins start programs
  'xml.etree.ElementTree': null, // other parts of xml open addresses
};
const inWorker = ['sim/jf_sim/worker.py'];
const OS_MEMBERS = {
  path: null,
  ...Object.fromEntries(
    ['_exit', 'close', 'closerange', 'dup', 'dup2', 'fdopen', 'pipe', 'read', 'write'].map((name) => [name, inWorker]),
  ),
  ...{ fork: inWorker, getpgrp: inWorker, getpid: inWorker, killpg: inWorker, setpgid: inWorker }, // its guard
};
const DEPENDENCIES = ['ajv', 'jsonschema', 'mujoco-core', 'numpy']; // numpy: MuJoCo needs it, our code does not

// What the language and Node give every file, refused as a value; the same word as the name of a field is honest.
const NODE_GLOBALS = new Set([
  ...['fetch', 'WebSocket', 'EventSource', 'XMLHttpRequest', 'navigator', 'require', 'eval', 'Function'],
  ...['globalThis', 'global', 'process'],
]);
// Ways to code or to a module that hang on another value, refused as the name of a field too.
const NODE_FIELDS = new Set(['constructor', 'createRequire', 'getBuiltinModule']);
const DEVICE = '(?:^|/)dev(?=/|$)'; // `/dev/…`, or the part `dev` of a path that is put together

/** The ways round the lists in one file of src/, and its imports. */
function readNode(file, text) {
  const tree = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true);
  const imports = [];
  const ways = [];
  const visit = (node) => {
    // A type is gone when the code runs; `extends X` counts as one for the parser and is not.
    if (ts.isTypeNode(node) && !ts.isExpressionWithTypeArguments(node)) return;
    if ((ts.isImportDeclaration(node) || ts.isExportDeclaration(node)) && node.moduleSpecifier) {
      imports.push(node.moduleSpecifier.text);
      const all = ts.isExportDeclaration(node) ? !node.exportClause : ts.isNamespaceImport(namedOf(node) ?? node);
      if (all && resolved(file, node.moduleSpecifier.text) === PROCESS_FILE)
        ways.push(ts.isExportDeclaration(node) ? 'export *' : 'import *');
    }
    if (ts.isExternalModuleReference(node)) ways.push('require');
    if (node.kind === ts.SyntaxKind.ImportKeyword && ts.isCallExpression(node.parent)) ways.push('import(');
    if (ts.isPropertyAccessExpression(node) && node.expression.getText() === 'process') {
      const name = node.name.text;
      if (!PROCESS_MEMBERS.includes(name)) ways.push(NODE_FIELDS.has(name) ? name : `process.${name}`);
      return;
    }
    if (ts.isIdentifier(node)) {
      if (NODE_FIELDS.has(node.text) || (NODE_GLOBALS.has(node.text) && !namesAField(node))) ways.push(node.text);
      if (node.text === 'runWorker' && file !== PROCESS_FILE && !startsTheWorker(node)) ways.push(node.text);
    }
    if (ts.isStringLiteralLike(node) || ts.isTemplateLiteralToken(node) || ts.isRegularExpressionLiteral(node)) {
      const device = node.text.match(DEVICE);
      if (device) ways.push(device[0]);
      if (ts.isElementAccessExpression(node.parent) && NODE_FIELDS.has(node.text)) ways.push(node.text);
    }
    ts.forEachChild(node, visit);
  };
  visit(tree);
  return { imports, ways };
}

/** Whether this word only names a field: `x.global`, `{ global: 1 }`, `const { global: g } = x`. */
const namesAField = (node) =>
  (node.parent.name === node && !ts.isShorthandPropertyAssignment(node.parent)) ||
  (ts.isBindingElement(node.parent) && node.parent.propertyName === node);

const namedOf = (node) => node.importClause?.namedBindings;

/** Whether this mention of runWorker is its plain import, or a call that starts the worker of sim/. */
const startsTheWorker = ({ parent }) =>
  (ts.isImportSpecifier(parent) && !parent.propertyName) ||
  (ts.isCallExpression(parent) &&
    parent.expression.getText() === 'runWorker' &&
    parent.arguments[0]?.getText() === WORKER);

const resolved = (file, name) => (/^\.\.?\//.test(name) ? path.posix.join(path.posix.dirname(file), name) : undefined);

function isAllowed(file, name) {
  const own = resolved(file, name);
  if (own) return own.startsWith('src/') && (own !== PROCESS_FILE || file === BRIDGE);
  const only = NODE_IMPORTS[name];
  return only === null || Boolean(only?.includes(file));
}

/** Everything in the project at `root` that could reach a robot, one line each. */
export function findLinks(root) {
  const found = [];
  const src = path.join(root, 'src');
  for (const name of existsSync(src) ? readdirSync(src, { recursive: true }) : []) {
    if (!/\.[cm]?[jt]sx?$/.test(name)) continue;
    const file = `src/${name.split(path.sep).join('/')}`;
    const { imports, ways } = readNode(file, readFileSync(path.join(root, file), 'utf8'));
    for (const name of imports) if (!isAllowed(file, name)) found.push(`${file}: imports ${name}`);
    for (const way of new Set(ways)) found.push(`${file}: uses ${way}`);
  }

  const settings = JSON.parse(readFileSync(path.join(root, 'package.json'), 'utf8'));
  const shipped = { ...settings.dependencies, ...settings.optionalDependencies, ...settings.peerDependencies };
  for (const name of Object.keys(shipped))
    if (!DEPENDENCIES.includes(name)) found.push(`package.json: depends on ${name}`);
  const versions = (value) => (typeof value === 'string' ? [value] : Object.values(value).flatMap(versions));
  for (const version of versions({ ...shipped, overrides: settings.overrides ?? {} }))
    if (/[:/]/.test(version)) found.push(`package.json: depends on ${version}`); // an alias, an address or a folder

  const lists = {
    imports: PYTHON_IMPORTS,
    alone: PYTHON_ALONE,
    os: OS_MEMBERS,
    dependencies: DEPENDENCIES,
    device: DEVICE,
  };
  const here = (file) => fileURLToPath(new URL(file, import.meta.url));
  const python = here('../sim/.venv/bin/python');
  if (!existsSync(python)) throw new Error('The Python packages are not installed. Run `npm run sim:install`.');
  const half = [here('check-simulation-only.py'), path.resolve(root), JSON.stringify(lists)];
  return [...found, ...JSON.parse(execFileSync(python, ['-I', ...half], { encoding: 'utf8' }))];
}

if (import.meta.main) {
  const found = findLinks(process.cwd());
  for (const line of found) console.error(line);
  if (found.length) {
    if (found.some((line) => /: uses \._[a-z]/.test(line)))
      console.error(
        'If it is a value of your own, give it a name without the underscore, `other.time`: ._time is a module.',
      );
    console.error('This code only simulates. See AGENTS.md, "Architecture", before you allow anything here.');
    process.exit(1);
  }
  console.log('Simulation only: nothing in the code opens a link to a real robot.');
}
