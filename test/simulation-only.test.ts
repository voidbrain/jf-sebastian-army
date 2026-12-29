import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { findLinks } from '../tools/check-simulation-only.mjs';

/** What the check finds in an invented project with this one file. */
function linksOf(file: string, text: string): string[] {
  const root = mkdtempSync(path.join(tmpdir(), 'jf-simulation-only-'));
  try {
    const files = { 'package.json': '{}', 'sim/pyproject.toml': 'dependencies = []\n', [file]: text };
    for (const [name, content] of Object.entries(files)) {
      mkdirSync(path.dirname(path.join(root, name)), { recursive: true });
      writeFileSync(path.join(root, name), content);
    }
    return findLinks(root);
  } finally {
    rmSync(root, { recursive: true });
  }
}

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
  ['src/a.ts', "openSync('/dev/ttyUSB0');", 'uses /dev/'],
  ['sim/jf_sim/a.py', 'import serial', 'imports serial'],
  ['sim/jf_sim/a.py', 'import json, socket', 'imports socket'],
  ['sim/jf_sim/a.py', 'def f():\n    from pymavlink import mavutil', 'imports pymavlink'],
  ['sim/jf_sim/a.py', "import os\nos.system('x')", 'uses os.system'],
  ['sim/jf_sim/a.py', "__import__('socket')", 'uses __import__'],
  ['sim/jf_sim/a.py', "open('/dev/ttyUSB0')", 'uses /dev/'],
  ['package.json', '{"dependencies": {"serialport": "1.0.0"}}', 'depends on serialport'],
  ['sim/pyproject.toml', 'dependencies = ["pyserial==3.5"]\n', 'depends on pyserial'],
];
for (const [file, text, found] of links)
  test(`${file} with "${text.replaceAll('\n', ' ')}" is refused`, () => {
    assert.deepEqual(linksOf(file, text), [`${file}: ${found}`]);
  });
