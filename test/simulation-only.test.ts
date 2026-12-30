import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { findLinks } from '../tools/check-simulation-only.mjs';

/** What `look` makes of an invented project with this one file. */
function inProject<Answer>(file: string, text: string, look: (root: string) => Answer): Answer {
  const root = mkdtempSync(path.join(tmpdir(), 'jf-simulation-only-'));
  try {
    const files = { 'package.json': '{}', 'sim/pyproject.toml': '[project]\ndependencies = []\n', [file]: text };
    for (const [name, content] of Object.entries(files)) {
      mkdirSync(path.dirname(path.join(root, name)), { recursive: true });
      writeFileSync(path.join(root, name), content);
    }
    return look(root);
  } finally {
    rmSync(root, { recursive: true });
  }
}

/** What the check finds there. */
const linksOf = (file: string, text: string) => inProject(file, text, findLinks);

test('this project has no way to reach a real robot', () => {
  assert.deepEqual(findLinks('.'), []);
});

const links: [string, string, string][] = [
  ['src/a.ts', "import { connect } from 'node:net';", 'imports node:net'],
  ['src/a.ts', "import 'serialport';", 'imports serialport'],
  ['src/a.ts', "export * from 'mqtt';", 'imports mqtt'],
  ['src/a.ts', "import { spawn } from 'node:child_process';", 'imports node:child_process'],
  ['src/a.ts', "await import('node:dgram');", 'uses import('],
  ['src/a.ts', "await fetch('http://robot.example');", 'uses fetch'],
  ['src/a.ts', "process.getBuiltinModule('net');", 'uses getBuiltinModule'],
  ['src/a.ts', "openSync('/dev/ttyUSB0');", 'uses /dev'],
  ['src/a.ts', "import '../lib/radio.mjs';", 'imports ../lib/radio.mjs'],
  ['src/a.ts', "new WebSocket('ws://robot.example');", 'uses WebSocket'],
  ['src/a.ts', "new EventSource('/robot');", 'uses EventSource'],
  ['src/a.ts', 'new XMLHttpRequest();', 'uses XMLHttpRequest'],
  ['src/a.ts', "require('net');", 'uses require'],
  ['src/a.ts', 'createRequire(import.meta.url);', 'uses createRequire'],
  ['src/a.ts', "eval('1');", 'uses eval'],
  ['src/a.ts', "new Function('1');", 'uses Function'],
  ['src/a.ts', "process.binding('tcp_wrap');", 'uses process.binding'],
  ['src/a.ts', "process.dlopen(module, 'radio.node');", 'uses process.dlopen'],
  ['sim/jf_sim/a.py', 'import serial', 'imports serial'],
  ['sim/jf_sim/a.py', 'import json, socket', 'imports socket'],
  ['sim/jf_sim/a.py', 'def f():\n    from pymavlink import mavutil', 'imports pymavlink'],
  ['sim/jf_sim/a.py', "import os\nos.system('x')", 'uses os.system'],
  ['sim/jf_sim/a.py', "__import__('socket')", 'uses __import__'],
  ['sim/jf_sim/a.py', "open('/dev/ttyUSB0')", 'uses /dev'],
  ['sim/jf_sim/a.py', "Path('/dev').glob('ttyUSB*')", 'uses /dev'],
  ['sim/jf_sim/a.py', "eval('1')", 'uses eval'],
  ['sim/jf_sim/a.py', "exec('1')", 'uses exec'],
  ['sim/jf_sim/a.py', 'from os import system', 'uses from os'],
  ['sim/jf_sim/a.py', "os.popen('x')", 'uses os.popen'],
  ['sim/drive.py', 'import serial', 'imports serial'],
  ['package.json', '{"dependencies": {"serialport": "1.0.0"}}', 'depends on serialport'],
  ['package.json', '{"optionalDependencies": {"serialport": "1.0.0"}}', 'depends on serialport'],
  [
    'sim/pyproject.toml',
    '[project]\ndependencies = ["jsonschema[format]==4.26.0", "pyserial==3.5"]\n',
    'depends on pyserial',
  ],
];
links.push(
  ['src/a.ts', "import { runWorker } from './worker-process.ts';", 'imports ./worker-process.ts'],
  ['src/bridge.ts', "export * from './worker-process.ts';", 'uses export *'],
  ['src/bridge.ts', "export { runWorker as run } from './worker-process.ts';", 'uses runWorker'],
  [
    'src/bridge.ts',
    "import { runWorker } from './worker-process.ts';\nexport const run = (args) => runWorker(args);",
    'uses runWorker',
  ],
  [
    'src/bridge.ts',
    "import { runWorker } from './worker-process.ts';\nrunWorker(['-c', 'import socket'], request);",
    'uses runWorker',
  ],
  ['src/bridge.ts', "import { spawn } from 'node:child_process';", 'imports node:child_process'],
  ['src/a.ts', "Function('1')();", 'uses Function'],
  ['src/a.ts', "globalThis['fet' + 'ch']('http://robot.example');", 'uses globalThis'],
  ['src/a.ts', "(() => {}).constructor('1')();", 'uses constructor'],
  ['src/a.ts', 'const { dlopen } = process;', 'uses process'],
  ['src/a.ts', 'navigator.serial.requestPort();', 'uses navigator'],
  ['src/a.ts', 'const use = { fetch };', 'uses fetch'],
  [
    'src/a.ts',
    "import { Client } from '@modelcontextprotocol/sdk/client/index.js';",
    'imports @modelcontextprotocol/sdk/client/index.js',
  ],
  ['src/a.ts', "import { createInterface } from 'node:readline';", 'imports node:readline'],
  ['sim/jf_sim/a.py', "import random\nrandom._os.system('x')", 'uses ._os'],
  ['sim/jf_sim/a.py', 'import collections.abc\ncollections.abc._sys.exit()', 'uses ._sys'],
  ['sim/jf_sim/a.py', 'from random import _os', 'uses ._os'],
  ['sim/jf_sim/a.py', 'import xml.sax', 'imports xml.sax'],
  ['sim/jf_sim/a.py', 'import jsonx', 'imports jsonx'],
  ['sim/jf_sim/a.py', "import random\nq = random\nq._os.system('x')", 'uses ._os'],
  ['sim/jf_sim/a.py', 'import random\n[q._os for q in [random]]', 'uses ._os'],
  ['sim/jf_sim/a.py', 'from collections import abc\nabc._sys.exit()', 'uses ._sys'],
  ['sim/jf_sim/a.py', 'def f(q): q()._socket', 'uses ._socket'],
  ['sim/jf_sim/a.py', 'def f(q): q.importlib', 'uses .importlib'],
  ['sim/jf_sim/a.py', 'import mujoco', 'imports mujoco'],
  ['sim/jf_sim/physics.py', 'import mujoco.viewer', 'imports mujoco.viewer'],
  ['sim/jf_sim/physics.py', 'from mujoco.plugin import x', 'imports mujoco.plugin'],
  ['sim/jf_sim/physics.py', 'import mujoco\nmujoco.ctypes.CDLL', 'uses .ctypes'],
  ['sim/jf_sim/physics.py', 'import mujoco\nmujoco.subprocess.run', 'uses .subprocess'],
  ['sim/jf_sim/physics.py', "import mujoco\nmujoco.mj_loadPluginLibrary('x')", 'uses .mj_loadPluginLibrary'],
  ['sim/jf_sim/a.py', 'import numpy', 'imports numpy'],
  ['sim/jf_sim/a.py', 'def f(q): q.np.ctypeslib', 'uses .ctypeslib'],
  ['sim/jf_sim/a.py', 'from pathlib import importlib', 'uses .importlib'],
  ['sim/jf_sim/a.py', 'from sys import modules', 'uses .modules'],
  ['sim/jf_sim/a.py', 'import sys as s; s.modules', 'uses .modules'],
  ['sim/jf_sim/a.py', "import sys\ngetattr(sys, 'modules')", 'uses sys'],
  ['sim/pyproject.toml', '[project]\ndynamic = ["dependencies"]\n', 'depends on dynamic dependencies'],
  [
    'sim/pyproject.toml',
    '[project]\ndynamic = ["optional-dependencies"]\n',
    'depends on dynamic optional-dependencies',
  ],
  ['src/a.ts', "openSync(join('/', 'dev', 'ttyUSB0'));", 'uses dev'],
  ['sim/jf_sim/a.py', "Path('/') / 'dev' / 'ttyUSB0'", 'uses dev'],
  ['sim/jf_sim/a.py', "Path('/', 'dev')", 'uses dev'],
  ['sim/jf_sim/a.py', "import os as o; o.system('x')", 'uses os.system'],
  ['sim/jf_sim/a.py', "import os\nrun = os\nrun.system('x')", 'uses os'],
  ['sim/jf_sim/a.py', "import os\ngetattr(os, 'system')('x')", 'uses os'],
  ['sim/jf_sim/a.py', 'import os\nos.fork()', 'uses os.fork'],
  ['sim/jf_sim/a.py', "import pathlib\npathlib.os.system('x')", 'uses .os'],
  ['sim/jf_sim/a.py', "import sys\nsys.modules['os'].system('x')", 'uses .modules'],
  ['sim/jf_sim/a.py', 'import json; import socket', 'imports socket'],
  ['sim/jf_sim/a.py', 'x = 1; import socket', 'imports socket'],
  ['sim/jf_sim/a.py', 'if True: import socket', 'imports socket'],
  ['sim/jf_sim/a.py', 'import (', 'is not Python this check can read'],
  ['package.json', '{"peerDependencies": {"serialport": "1.0.0"}}', 'depends on serialport'],
  ['package.json', '{"dependencies": {"ajv": "npm:serialport@1.0.0"}}', 'depends on npm:serialport@1.0.0'],
  ['package.json', '{"overrides": {"ajv": {"x": "npm:serialport@1.0.0"}}}', 'depends on npm:serialport@1.0.0'],
  ['sim/pyproject.toml', '[project]\ndependencies = ["pyserial==3.5"] # radio\n', 'depends on pyserial'],
  ['sim/pyproject.toml', '[project.optional-dependencies]\na = ["pyserial==3.5"]\n', 'depends on pyserial'],
  [
    'sim/pyproject.toml',
    '[project]\ndependencies = ["jsonschema @ git+https://x.example/y"]\n',
    'depends on jsonschema @ git+https://x.example/y',
  ],
  [
    'sim/pyproject.toml',
    '[tool.uv.sources]\njsonschema = { path = "../x" }\n',
    'depends on jsonschema from tool.uv.sources',
  ],
);
for (const [file, text, found] of links)
  test(`${file} with "${text.replaceAll('\n', ' ')}" is refused`, () => {
    assert.deepEqual(linksOf(file, text), [`${file}: ${found}`]);
  });

const honest: [string, string][] = [
  ['src/a.ts', '// Callers require a report; nothing goes to /dev/null.\nexport const a = 1;'],
  ['src/a.ts', 'type F = Function;\nexport const pid = process.pid;'],
  ['src/a.ts', "import { runSimulation } from './bridge.ts';"],
  [
    'src/bridge.ts',
    "import { runWorker } from './worker-process.ts';\nexport const run = (r) => runWorker(['-m', 'jf_sim.worker'], r);",
  ],
  ['src/a.ts', 'process.cwd();\nprocess.stdin.resume();'],
  ['src/a.ts', 'export const flags = { global: 1 };\nflags.global;'],
  ['sim/jf_sim/a.py', 'robot.modules'],
  ['sim/jf_sim/physics.py', 'import mujoco\nmujoco.mj_step(1, 2)'],
  ['sim/pyproject.toml', '[project]\ndependencies = ["mujoco-core==4.2.0", "numpy==2.6.0"]\n'],
  ['sim/jf_sim/a.py', 'from xml.etree.ElementTree import Element'],
  ['sim/jf_sim/a.py', 'class A:\n    def f(self): return self._time'],
  ['sim/jf_sim/a.py', 'self._os_name = robot._mass'],
  ['sim/jf_sim/a.py', 'import sys\nsys.stderr.flush()'],
  ['sim/pyproject.toml', '[project]\ndynamic = ["version"]\n'],
  ['sim/jf_sim/a.py', 'from .stand_in import simulate'],
  ['sim/jf_sim/a.py', 'from . import stand_in'],
  ['sim/jf_sim/a.py', 'from os.path import join'],
  ['sim/jf_sim/a.py', 'from os import path'],
  ['sim/jf_sim/a.py', '# compile the model, then eval it; not to /dev/null'],
  ['sim/jf_sim/a.py', '"""Steps.\n\nimport the model\nfrom Blueprints, never from /dev/null\n"""'],
  ['sim/jf_sim/worker.py', 'import os\nos.fork()'],
  ['package.json', '{"devDependencies": {"typescript": "6.0.3"}}'],
];
for (const [file, text] of honest)
  test(`${file} with "${text.replaceAll('\n', ' ')}" is allowed`, () => {
    assert.deepEqual(linksOf(file, text), []);
  });

test('who reads a private name of another object is told what to write instead', () => {
  const check = path.resolve('tools/check-simulation-only.mjs');
  const said = (text: string) =>
    inProject('sim/jf_sim/a.py', text, (cwd) => spawnSync(process.execPath, [check], { cwd, encoding: 'utf8' }));
  const { status, stderr } = said('class A:\n    def __eq__(self, other): return self._time == other._time');
  assert.equal(status, 1);
  assert.match(stderr, /uses \._time\n/);
  assert.match(stderr, /give it a name without the underscore, `other\.time`/);
  assert.doesNotMatch(said('import socket').stderr, /underscore/);
});
