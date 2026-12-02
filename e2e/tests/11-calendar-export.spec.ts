/* The Calendar page (C-013, D-040): a downloaded .ics file, and the personal feed that calendar
 * apps read without a session. Screenshots of the page go to docs/design/screens/. */
import { readFileSync } from "node:fs";
import path from "node:path";
import { request } from "@playwright/test";
import { BASE_URL, REPO } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const SCREENS = path.join(REPO, "docs", "design", "screens");

/** The address of a feed on the E2E stack (the link shows the site's public address). */
function feedPath(url: string): string {
  return new URL(url).pathname;
}

test("a student downloads a file with the class days of the group", async ({ as, seed }) => {
  const student = await as("student");
  await student.goto("/calendar");
  await student.getByRole("button", { name: "Custom" }).click();
  await student.getByLabel("From", { exact: true }).fill(seed.weeks.next);
  const end = new Date(`${seed.weeks.next}T00:00:00Z`);
  end.setUTCDate(end.getUTCDate() + 6);
  await student.getByLabel("To", { exact: true }).fill(end.toISOString().slice(0, 10));

  const [download] = await Promise.all([
    student.waitForEvent("download"),
    student.getByRole("button", { name: "Download .ics" }).click(),
  ]);

  expect(download.suggestedFilename()).toBe("unispace-timetable.ics");
  const text = readFileSync((await download.path()) as string, "utf-8");
  expect(text).toContain("BEGIN:VCALENDAR");
  expect(text).toContain("X-WR-TIMEZONE:Europe/Bucharest");
  expect(text).toMatch(/BEGIN:VEVENT/);
  expect(text).toMatch(/UID:class-[0-9a-f-]+-\d{4}-\d{2}-\d{2}@/);
});

test("a professor downloads the classes they teach", async ({ as, seed }) => {
  const professor = await as("professor");
  await professor.goto("/calendar");
  await professor.getByRole("button", { name: "Custom" }).click();
  await professor.getByLabel("From", { exact: true }).fill(seed.weeks.next);
  const end = new Date(`${seed.weeks.next}T00:00:00Z`);
  end.setUTCDate(end.getUTCDate() + 6);
  await professor.getByLabel("To", { exact: true }).fill(end.toISOString().slice(0, 10));

  const [download] = await Promise.all([
    professor.waitForEvent("download"),
    professor.getByRole("button", { name: "Download .ics" }).click(),
  ]);

  const text = readFileSync((await download.path()) as string, "utf-8");
  expect(text).toMatch(/BEGIN:VEVENT/);
  expect(text).toContain("Teacher: Prof E2E");
  expect(text).not.toContain("Teacher: Prof B E2E");
});

test("the personal feed works without a session, and a new link replaces the old", async ({
  as,
}) => {
  const student = await as("student");
  await student.goto("/calendar");
  await student.getByRole("tab", { name: "Subscribe (auto-updating)" }).click();
  const link = student.getByLabel("Subscription URL");
  await expect(link).toHaveValue(/\/api\/calendar\/feed\/.+\.ics$/);
  const first = feedPath(await link.inputValue());

  // A calendar app sends no cookie: a fresh context with none.
  const anonymous = await request.newContext({ baseURL: BASE_URL });
  const feed = await anonymous.get(first);
  expect(feed.status()).toBe(200);
  expect(feed.headers()["content-type"]).toContain("text/calendar");
  expect(feed.headers()["cache-control"]).toBe("no-cache, must-revalidate");
  expect(await feed.text()).toContain("X-WR-CALNAME:UniSpace Timetable");

  await student.getByRole("button", { name: "Regenerate link" }).click();
  await student.getByRole("button", { name: "Yes, make a new link" }).click();
  await expect(link).not.toHaveValue(new RegExp(first.split("/").pop() as string));
  const second = feedPath(await link.inputValue());

  expect((await anonymous.get(first)).status()).toBe(404);
  expect((await anonymous.get(second)).status()).toBe(200);
  expect((await anonymous.get("/api/calendar/export.ics?start_date=2026-01-01&end_date=2026-01-02")).status()).toBe(401);
  await anonymous.dispose();
});

test("screenshots of the Calendar page, light and dark", async ({ as }) => {
  const student = await as("student");
  await student.setViewportSize({ width: 1100, height: 800 });
  for (const theme of ["light", "dark"] as const) {
    await student.addInitScript((mode) => localStorage.setItem("unispace-theme", mode), theme);
    await student.goto("/calendar");
    await expect(student.getByRole("heading", { level: 1 })).toBeVisible();
    await student.screenshot({ path: path.join(SCREENS, `DS-unispace-calendar.download.${theme}.png`) });
    await student.getByRole("tab", { name: "Subscribe (auto-updating)" }).click();
    await expect(student.getByLabel("Subscription URL")).toHaveValue(/feed/);
    await student.screenshot({ path: path.join(SCREENS, `DS-unispace-calendar.subscribe.${theme}.png`) });
  }
});
