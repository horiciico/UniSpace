/*
 * The `test` every spec uses. Before each test the database is reset; `as(role)` opens a signed-in
 * page in its own browser context, so one test can act as several people. Every console error and
 * uncaught page error of those pages is collected in `consoleErrors`.
 */
import { test as base, type BrowserContext, type Page } from "@playwright/test";
import { resetDb, type Role, type Scenario, type Seed } from "./db";
import { BASE_URL, SLOWMO } from "./stack";

/** What a browser context starts with: the session cookie, and the interface in English. */
export function storageStateFor(role: Role, seed: Seed) {
  return {
    cookies: [
      {
        name: "session",
        value: seed.cookies[role],
        domain: "localhost",
        path: "/",
        expires: -1,
        httpOnly: true,
        secure: false,
        sameSite: "Lax" as const,
      },
    ],
    origins: [{ origin: BASE_URL, localStorage: [{ name: "unispace-lang", value: "en" }] }],
  };
}

interface Fixtures {
  scenario: Scenario;
  seed: Seed;
  consoleErrors: string[];
  as: (role: Role) => Promise<Page>;
}

export const test = base.extend<Fixtures>({
  scenario: ["base", { option: true }],

  seed: [
    async ({ scenario }, use) => {
      await use(resetDb(scenario));
    },
    { auto: true },
  ],

  consoleErrors: async ({}, use) => {
    await use([]);
  },

  as: async ({ browser, seed, consoleErrors, contextOptions }, use) => {
    const contexts: BrowserContext[] = [];
    await use(async (role) => {
      const context = await browser.newContext({
        ...contextOptions,
        storageState: storageStateFor(role, seed),
      });
      contexts.push(context);
      const page = await context.newPage();
      page.on("console", (message) => {
        if (message.type() === "error") {
          consoleErrors.push(`${role} ${message.text()} (${message.location().url})`);
        }
      });
      page.on("pageerror", (error) => consoleErrors.push(`${role} ${error.message}`));
      return page;
    });
    // Watched runs: leave the last screen up for a moment before the windows close.
    const last = contexts.at(-1)?.pages()[0];
    if (SLOWMO && last) await last.waitForTimeout(3000);
    for (const context of contexts) await context.close();
  },
});

export { expect } from "@playwright/test";
