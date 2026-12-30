import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BOTS, choose, SCENARIOS } from '../src/catalogue.ts';

const scenario = { ...SCENARIOS[0]!, id: 'route', bots: ['wheels'], minDurationS: 60 };
const bots = [
  { id: 'wheels', description: 'a bot of this scenario' },
  { id: 'wings', description: 'a bot of another one' },
  { id: 'legs', description: 'a bot of none yet', waitsFor: 'its legs' },
];
const pick =
  (bot: string, durationS = 60, name = 'route') =>
  () =>
    choose(bot, name, durationS, bots, [scenario]);

test('a scenario runs the bots it names, for as long as it needs', () => {
  assert.equal(pick('wheels')(), scenario);
  assert.throws(pick('wings'), { message: 'The scenario route is not for wings. It is for wheels.' });
  assert.throws(pick('legs'), { message: 'legs cannot be simulated: its legs.' });
  assert.throws(pick('tail'), { message: 'There is no bot called tail. list_bots names them.' });
  assert.throws(pick('wheels', 60, 'moon'), {
    message: 'There is no scenario called moon. list_scenarios names them.',
  });
  assert.throws(pick('wheels', 59.9), { message: 'route needs at least 60 simulated seconds.' });
});

test('every scenario of the catalogue names bots that are there and can run, and its least duration', () => {
  for (const { bots, minDurationS } of SCENARIOS) {
    assert.ok(minDurationS > 0 && bots.length > 0);
    for (const id of bots) assert.ok(BOTS.some((bot) => bot.id === id && !bot.waitsFor));
  }
});
