/* Resets the E2E database to the seeded dataset (backend/scripts/seed_e2e.py). */
import { compose } from "./stack";

export type Role = "admin" | "professor" | "student_org" | "student";
export type Scenario =
  | "base"
  | "cascade"
  | "cascade_full"
  | "unresolvable"
  | "student_booking"
  | "pending_booking"
  | "new_student"
  | "own_exam"
  | "exam_over_booking"
  | "etl";

export interface Seed {
  today: string;
  /** Mondays: weeks 1 and 2 teach, then the exam session, then a holiday. */
  weeks: Record<"teaching" | "next" | "exam" | "holiday" | "free", string>;
  faculties: Record<string, string>;
  rooms: Record<string, string>;
  groups: Record<string, string>;
  users: Record<Role, string>;
  classes: Record<string, string>;
  cookies: Record<Role, string>;
  /** What the scenario added: its date and the ids of its rows. */
  scenario: Record<string, string>;
}

export function resetDb(scenario: Scenario = "base"): Seed {
  const output = compose(
    "exec", "-T", "backend", "python", "scripts/seed_e2e.py", "--scenario", scenario,
  );
  const lines = output.trim().split("\n");
  return JSON.parse(lines[lines.length - 1]) as Seed;
}

/** The date `days` after an ISO date, as an ISO date. */
export function addDays(iso: string, days: number): string {
  const date = new Date(`${iso}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** Reads the E2E database, for what the interface does not show. One value per line. */
export function query(sql: string): string[] {
  const output = compose("exec", "-T", "db", "psql", "-U", "e2e", "-d", "unispace_e2e", "-tAc", sql);
  return output.trim().split("\n").filter(Boolean);
}
