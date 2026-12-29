#!/usr/bin/env node
// `npm run check:simulation-only`: this code only simulates and can reach no real robot (AGENTS.md, "Architecture").
// It reads the imports of src/ and sim/ (its tests and its installed packages left out) and the dependencies they ship
// with against the lists below, and refuses the usual ways round them. It is a guard against mistakes: a device path
// that comes from outside the code is for the reviewer to see. Adding to a list is a reviewed change with its reason; a link to a machine (radio, serial
// port, Bluetooth, network, GPIO, MAVLink) is never added before the owner's yes to phase 2 and its four gates.
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import path from 'node:path';

const NODE_IMPORTS = {
  'node:child_process': ['src/bridge.ts'], // starts the Python worker, and only there
  'node:crypto': null,
  'node:fs': null,
  'node:url': null,
  'ajv/dist/2020.js': null,
};
const PYTHON_IMPORTS = [
  ...['collections', 'json', 'math', 'os', 'pathlib', 'random', 'sys', 'threading', 'time', 'typing'],
  ...['jsonschema', 'jf_sim'],
];
const DEPENDENCIES = ['ajv', 'jsonschema'];

const NODE_WAYS_ROUND =
  /\b(?:fetch|WebSocket|EventSource|XMLHttpRequest|require|createRequire|getBuiltinModule|eval)\b|\bnew Function\b|\bimport\s*\(|\bprocess\.(?:binding|dlopen)\b|\/dev\b/;
const PYTHON_WAYS_ROUND =
  /(?<!\.)\b(?:__import__|importlib|eval|exec|compile)\b|\bos\s*\.\s*(?:system|popen|posix_spawnp?|spawn\w+|exec\w+|fork\w*|openpty)\b|^\s*from\s+os\b|\/dev\b/m;

/** Everything in the project at `root` that could reach a robot, one line each. */
export function findLinks(root) {
  const found = [];
  const files = (folder, ending) =>
    existsSync(path.join(root, folder))
      ? readdirSync(path.join(root, folder), { recursive: true })
          .filter((name) => ending.test(name))
          .map((name) => path.posix.join(folder, name.split(path.sep).join('/')))
      : [];
  const read = (file) => readFileSync(path.join(root, file), 'utf8');

  for (const file of files('src', /\.[cm]?[jt]sx?$/)) {
    const text = read(file);
    for (const [, name] of text.matchAll(/\b(?:from|import)\s*['"]([^'"]+)['"]/g)) {
      if (/^\.\.?\//.test(name) && path.posix.join(path.posix.dirname(file), name).startsWith('src/')) continue;
      const only = NODE_IMPORTS[name];
      if (only === undefined || (only && !only.includes(file))) found.push(`${file}: imports ${name}`);
    }
    const way = text.match(NODE_WAYS_ROUND);
    if (way) found.push(`${file}: uses ${way[0]}`);
  }

  for (const file of files('sim', /^(?!\.venv[\\/]|tests[\\/]).*\.pyw?$/)) {
    const text = read(file);
    for (const [, from, list] of text.matchAll(/^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import\b|import[ \t]+([^\n#]+))/gm)) {
      const names = from ? [from] : list.split(',').map((name) => name.trim().split(/\s/)[0]);
      for (const name of names)
        if (!PYTHON_IMPORTS.includes(name.split('.')[0])) found.push(`${file}: imports ${name}`);
    }
    const way = text.match(PYTHON_WAYS_ROUND);
    if (way) found.push(`${file}: uses ${way[0].trim()}`);
  }

  const { dependencies, optionalDependencies } = JSON.parse(read('package.json'));
  for (const name of Object.keys({ ...dependencies, ...optionalDependencies }))
    if (!DEPENDENCIES.includes(name)) found.push(`package.json: depends on ${name}`);
  const list = read('sim/pyproject.toml').match(/^dependencies\s*=\s*\[([\s\S]*?)\]\s*$/m)?.[1] ?? '';
  for (const [, name] of list.matchAll(/["']([A-Za-z0-9_.-]+)/g))
    if (!DEPENDENCIES.includes(name)) found.push(`sim/pyproject.toml: depends on ${name}`);
  return found;
}

if (import.meta.main) {
  const found = findLinks(process.cwd());
  for (const line of found) console.error(line);
  if (found.length) {
    console.error('This code only simulates. See AGENTS.md, "Architecture", before you allow anything here.');
    process.exit(1);
  }
  console.log('Simulation only: nothing in the code opens a link to a real robot.');
}
