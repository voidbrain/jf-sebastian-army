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
}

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
  },
];
