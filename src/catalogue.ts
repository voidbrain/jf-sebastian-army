// What there is to simulate, said as plainly as what each result is worth.

interface Bot {
  id: string;
  description: string;
  /** Why it cannot be simulated yet. */
  waitsFor?: string;
}

interface Scenario {
  id: string;
  description: string;
  bots: string[];
  simulator: 'stand-in';
  /** False: its result says nothing about how a robot moves. */
  physics: boolean;
  /** Simulated seconds. A shorter run would end before the scenario has asked anything. */
  minDurationS: number;
}

/** A refusal in words for the one who asked. */
export class Refusal extends Error {}

export const BOTS: Bot[] = [
  { id: 'stand-in', description: 'No robot: arithmetic that proves the way from a request to its report.' },
  {
    id: 'invented-balancer',
    description: 'A two-wheeler with legs and six driven joints. Its sizes, masses and motors are guesses.',
    waitsFor: 'no simulator has loaded its model yet',
  },
];

export const SCENARIOS: Scenario[] = [
  {
    id: 'stand-in',
    description: 'A number that shrinks, called a tilt. Not physics: a pass proves nothing about a robot.',
    bots: ['stand-in'],
    simulator: 'stand-in',
    physics: false,
    minDurationS: 1,
  },
];

/** The scenario of this name, when it may run this bot for so long. */
export function choose(botId: string, id: string, durationS: number, bots = BOTS, scenarios = SCENARIOS): Scenario {
  const bot = bots.find((bot) => bot.id === botId);
  if (!bot) throw new Refusal(`There is no bot called ${botId}. list_bots names them.`);
  const scenario = scenarios.find((scenario) => scenario.id === id);
  if (!scenario) throw new Refusal(`There is no scenario called ${id}. list_scenarios names them.`);
  if (bot.waitsFor) throw new Refusal(`${botId} cannot be simulated: ${bot.waitsFor}.`);
  if (!scenario.bots.includes(botId))
    throw new Refusal(`The scenario ${id} is not for ${botId}. It is for ${scenario.bots.join(', ')}.`);
  const { minDurationS } = scenario;
  if (durationS < minDurationS)
    throw new Refusal(`${id} needs at least ${minDurationS} simulated second${minDurationS === 1 ? '' : 's'}.`);
  return scenario;
}
