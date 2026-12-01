/* The admin's academic calendar, and what it does to the timetable (D-028, D-029). */
import type { Locator, Page } from "@playwright/test";
import { addDays } from "../helpers/db";
import { expect, test } from "../helpers/test";
import { chooseTimetable } from "../helpers/timetable";

async function openCalendarTab(page: Page): Promise<void> {
  await page.goto("/admin/");
  await page.getByRole("tab", { name: "Academic calendar" }).click();
  await expect(page.getByRole("row", { name: /Predare E2E/ })).toBeVisible();
}

async function fillPeriod(page: Page, name: string, start: string, end: string): Promise<void> {
  await page.getByRole("textbox", { name: "Name" }).fill(name);
  await page.getByLabel("Start date").fill(start);
  await page.getByLabel("End date").fill(end);
}

test("the admin adds, edits and deletes a period, and an overlap is refused", async ({
  as,
  seed,
}) => {
  const page = await as("admin");
  await openCalendarTab(page);
  const free = seed.weeks.free;
  const save = page.getByRole("button", { name: "Save" });

  await page.getByRole("button", { name: "Add period" }).click();
  await fillPeriod(page, "Perioada noua", free, addDays(free, 4));
  await save.click();
  await expect(page.getByRole("row", { name: /Perioada noua/ })).toBeVisible();

  await page.getByRole("button", { name: "Edit Perioada noua" }).click();
  await fillPeriod(page, "Perioada editata", free, addDays(free, 6));
  await save.click();
  const edited = page.getByRole("row", { name: /Perioada editata/ });
  await expect(edited).toContainText(addDays(free, 6));

  // The teaching weeks are taken: the server answers 409 and the form says why.
  await page.getByRole("button", { name: "Add period" }).click();
  await fillPeriod(page, "Suprapusa", seed.weeks.next, addDays(seed.weeks.next, 1));
  const refused = page.waitForResponse(
    (answer) =>
      answer.url().includes("/admin/academic-periods") && answer.request().method() === "POST",
  );
  await save.click();
  expect((await refused).status()).toBe(409);
  await expect(page.getByRole("alert").filter({ hasText: "These dates overlap" })).toBeVisible();
  await page.getByRole("button", { name: "Cancel", exact: true }).click();
  await expect(page.getByRole("row", { name: /Suprapusa/ })).toHaveCount(0);

  await page.getByRole("button", { name: "Delete Perioada editata" }).click();
  await page.getByRole("button", { name: "Delete", exact: true }).click();
  await expect(edited).toHaveCount(0);
});

const grid = (page: Page): Locator => page.getByRole("grid");
const banner = (page: Page, text: string): Locator =>
  page.getByRole("status").filter({ hasText: text });
const freeSlots = (page: Page): Locator => grid(page).getByRole("button", { name: /^Book / });

test("teaching weeks use modules and show the classes; the exam session uses hours", async ({
  as,
  seed,
}) => {
  const page = await as("student");
  await page.goto("/timetable");
  await chooseTimetable(page, "By group", "E2E-A1");
  const course = grid(page).getByRole("button", { name: /Algoritmi/ });

  await expect(course).toBeVisible();
  // The time column comes first; the class block repeats the same times.
  await expect(grid(page).getByText("08:00–09:30", { exact: true }).first()).toBeVisible();
  await expect(grid(page).getByText("19:40–21:10", { exact: true })).toBeVisible();
  await expect(banner(page, "Exam session")).toHaveCount(0);

  await page.getByRole("button", { name: "Exam session" }).click();

  await expect(page).toHaveURL(new RegExp(`date=${seed.weeks.exam}`));
  await expect(banner(page, "Exam session")).toBeVisible();
  await expect(grid(page).getByText("08:00–09:00", { exact: true })).toBeVisible();
  await expect(grid(page).getByText("21:00–22:00", { exact: true })).toBeVisible();
  await expect(grid(page).getByText("08:00–09:30", { exact: true })).toHaveCount(0);
  await expect(course).toHaveCount(0);
});

test("a holiday week has its banner and takes no booking", async ({ as, seed }) => {
  const page = await as("student");
  await page.goto("/timetable");
  await chooseTimetable(page, "By room", "A103");
  await page.getByRole("button", { name: "Next →" }).click();
  await expect(page).toHaveURL(new RegExp(`date=${seed.weeks.next}`));
  // A teaching week offers free slots to book; the holiday below offers none.
  await expect(freeSlots(page).first()).toBeVisible();

  await page.getByRole("button", { name: "Next →" }).click();
  await page.getByRole("button", { name: "Next →" }).click();

  await expect(page).toHaveURL(new RegExp(`date=${seed.weeks.holiday}`));
  await expect(banner(page, "Holiday")).toBeVisible();
  await expect(freeSlots(page)).toHaveCount(0);

  await page.goto("/bookings/");
  await page.getByLabel("Date", { exact: true }).fill(seed.weeks.holiday);
  await expect(page.getByText("Holiday: bookings are closed on this day.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Request to book" })).toBeDisabled();
});
