// What there is to simulate, said as plainly as what each result is worth.

interface Bot {
  id: string;
  description: string;
}

interface Scenario {
  id: string;
  description: string;
  bots: string[];
  simulator: 'stand-in' | 'mujoco';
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
  {
    id: 'motors-off',
    description:
      'The robot is let go with its motors off, and falls over. A pass says that its model is sound: MuJoCo loads it, warns of nothing, and nothing sinks into anything. It does not say that the robot can stand; no controller exists yet.',
    bots: ['invented-balancer'],
    simulator: 'mujoco',
    physics: true,
    minDurationS: 2,
  },
];

/** The scenario of this name, when it may run this bot for so long. */
export function choose(botId: string, id: string, durationS: number, bots = BOTS, scenarios = SCENARIOS): Scenario {
  if (!bots.some((bot) => bot.id === botId))
    throw new Refusal(`There is no bot called ${botId}. list_bots names them.`);
  const scenario = scenarios.find((scenario) => scenario.id === id);
  if (!scenario) throw new Refusal(`There is no scenario called ${id}. list_scenarios names them.`);
  if (!scenario.bots.includes(botId))
    throw new Refusal(`The scenario ${id} is not for ${botId}. It is for ${scenario.bots.join(', ')}.`);
  const { minDurationS } = scenario;
  if (durationS < minDurationS)
    throw new Refusal(`${id} needs at least ${minDurationS} simulated second${minDurationS === 1 ? '' : 's'}.`);
  return scenario;
}
