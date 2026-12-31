// The ledger of reports: one file per report, named by the SHA-256 of its bytes, so that a changed one is noticed.
import { createHash, randomUUID } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';

/** What was asked and what came out. No time and no run number: the same request gives the same hash. */
export interface Entry {
  bot: string;
  scenario: string;
  simulator: string;
  meaning: string;
  physics: boolean;
  seed: number;
  durationS: number;
  controller?: string;
  versions?: Record<string, string>;
  passed: boolean;
  why?: string;
  measures: Record<string, number>;
}

const hashOf = (bytes: string | Buffer) => createHash('sha256').update(bytes).digest('hex');

/** Keeps a report and gives its hash. */
export function keepReport(folder: string, entry: Entry): string {
  const text = `${JSON.stringify(entry, null, 2)}\n`;
  const hash = hashOf(text);
  mkdirSync(folder, { recursive: true });
  // Written aside and renamed: a half-written report never carries a hash.
  const aside = `${folder}/${randomUUID()}.part`;
  writeFileSync(aside, text);
  renameSync(aside, `${folder}/${hash}.json`);
  return hash;
}

/** The report with this hash (64 hexadecimal digits); undefined when there is none, an error when it was changed. */
export function readReport(folder: string, hash: string): Entry | undefined {
  const file = `${folder}/${hash}.json`;
  if (!existsSync(file)) return undefined;
  const bytes = readFileSync(file);
  if (hashOf(bytes) !== hash) throw new Error(`The report ${hash} was changed after it was kept.`);
  return JSON.parse(bytes.toString('utf8')) as Entry;
}
