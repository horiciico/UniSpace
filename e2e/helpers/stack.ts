/*
 * The E2E stack (docker-compose.e2e.yml). Its secrets are made up here, once per run: the main
 * Playwright process sets them in the environment, and its workers and Docker inherit them.
 */
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import path from "node:path";

for (const name of ["E2E_DB_PASSWORD", "E2E_SESSION_SECRET", "E2E_ADMIN_PASSWORD"]) {
  process.env[name] ||= randomBytes(24).toString("hex");
}
process.env.E2E_PORT ||= "8081";
// A headed run is meant to be watched, so each action waits (milliseconds). Set E2E_SLOWMO to
// choose the delay, or 0 for full speed. Only the main process sees --headed; workers inherit it.
if (process.argv.includes("--headed")) process.env.E2E_SLOWMO ||= "800";

export const REPO = path.resolve(__dirname, "..", "..");
export const SLOWMO = Number(process.env.E2E_SLOWMO || 0);
export const BASE_URL = `http://localhost:${process.env.E2E_PORT}`;
export const ADMIN = {
  username: "admin@e2e.local",
  password: process.env.E2E_ADMIN_PASSWORD as string,
};
export const COMPOSE = ["compose", "-f", "docker-compose.e2e.yml"];

export function compose(...args: string[]): string {
  return execFileSync("docker", [...COMPOSE, ...args], {
    cwd: REPO,
    encoding: "utf-8",
    stdio: ["ignore", "pipe", "pipe"],
  });
}
