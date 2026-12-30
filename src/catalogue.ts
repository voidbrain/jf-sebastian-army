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
  /** Who can drive, the usual one first; none where nothing is driven. */
  controllers: string[];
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

const GUESSES =
  'A pass is one varied run of a robot whose sizes, motors and sensors are guesses; the check is twenty of them.';
const HELD = `Its legs are held still. ${GUESSES}`;
const WITH_LEGS = `Its legs move. ${GUESSES}`;
const driven = {
  bots: ['invented-balancer'],
  simulator: 'mujoco' as const,
  physics: true,
  controllers: ['stage-1', 'idle'],
};
const onLegs = { ...driven, controllers: ['stage-2', 'stage-1', 'idle'] };

export const SCENARIOS: Scenario[] = [
  {
    id: 'stand-in',
    description: 'A number that shrinks, called a tilt. Not physics: a pass proves nothing about a robot.',
    bots: ['stand-in'],
    simulator: 'stand-in',
    physics: false,
    minDurationS: 1,
    controllers: [],
  },
  {
    id: 'motors-off',
    description:
      'The robot is let go with its motors off, and falls over. A pass says that its model is sound: MuJoCo loads it, warns of nothing, and nothing sinks into anything. It does not say that the robot can stand.',
    bots: ['invented-balancer'],
    simulator: 'mujoco',
    physics: true,
    minDurationS: 2,
    controllers: ['idle'],
  },
  {
    id: 'balance',
    description: `It starts tilted by 5 degrees and stays upright for 30 s, within 0.3 m. ${HELD}`,
    minDurationS: 30,
    ...driven,
  },
  {
    id: 'route',
    description: `It drives a square of 2 m, within 0.15 m of each corner, in under 60 s. ${HELD}`,
    minDurationS: 60,
    ...driven,
  },
  {
    id: 'ramp',
    description: `It climbs a slope of 10 degrees, 1 m long. ${HELD}`,
    minDurationS: 20,
    ...driven,
  },
  {
    id: 'stand-up',
    description: `From a full crouch it stands up within 3 s and stays up. ${WITH_LEGS}`,
    minDurationS: 6,
    ...onLegs,
  },
  {
    id: 'crouch',
    description: `Three times down and up while it balances, within 0.3 m. ${WITH_LEGS}`,
    minDurationS: 20,
    ...onLegs,
  },
  {
    id: 'crouch-driving',
    description: `Three times down and up while it drives 3 m. ${WITH_LEGS}`,
    minDurationS: 20,
    ...onLegs,
  },
  {
    id: 'bump',
    description: `One wheel climbs a step of 10 mm, and 2 s later the body is level within 1 degree. ${WITH_LEGS}`,
    minDurationS: 12,
    ...onLegs,
  },
];

/** The scenario of this name, when it may run this bot for so long; 30 s, or the least it needs, when left out. */
export function choose(botId: string, id: string, asked?: number, bots = BOTS, scenarios = SCENARIOS) {
  if (!bots.some((bot) => bot.id === botId))
    throw new Refusal(`There is no bot called ${botId}. list_bots names them.`);
  const scenario = scenarios.find((scenario) => scenario.id === id);
  if (!scenario) throw new Refusal(`There is no scenario called ${id}. list_scenarios names them.`);
  if (!scenario.bots.includes(botId))
    throw new Refusal(`The scenario ${id} is not for ${botId}. It is for ${scenario.bots.join(', ')}.`);
  const { minDurationS } = scenario;
  const durationS = asked ?? Math.max(30, minDurationS);
  if (durationS < minDurationS)
    throw new Refusal(`${id} needs at least ${minDurationS} simulated second${minDurationS === 1 ? '' : 's'}.`);
  return { ...scenario, durationS };
}

/** Who drives in this scenario: the one asked for, or the usual one. */
export function chooseController({ id, controllers }: Scenario, asked?: string): string | undefined {
  if (asked === undefined) return controllers[0];
  if (controllers.length === 0) throw new Refusal(`${id} has no controller to choose.`);
  if (!controllers.includes(asked))
    throw new Refusal(`${id} cannot be driven by ${asked}. Use ${controllers.join(', ')}.`);
  return asked;
}
