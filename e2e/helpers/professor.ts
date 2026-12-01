/* The professor's dialogs on "My schedule": move an activity, schedule an exam. */
import { expect, type Locator, type Page } from "@playwright/test";

export async function openMySchedule(page: Page, monday: string): Promise<void> {
  await page.goto(`/timetable?mode=mine&date=${monday}`);
  await expect(page.getByRole("grid")).toBeVisible();
}

export interface Move {
  /** The activity's id. */
  activity: string;
  from: string;
  to: string;
  /** The module's range, such as "08:00–09:30". */
  module: string;
}

/** Walks the Move Activity steps up to the choice of room. Returns the dialog. */
export async function startMove(page: Page, move: Move): Promise<Locator> {
  await page.getByRole("button", { name: "Move activity" }).click();
  const dialog = page.getByRole("dialog", { name: "Move activity" });
  const next = dialog.getByRole("button", { name: "Continue" });
  await dialog.getByRole("combobox").selectOption(move.activity);
  await dialog.getByLabel("Original date").fill(move.from);
  await next.click();
  await dialog.getByLabel("New date").fill(move.to);
  await next.click();
  await dialog.getByRole("button", { name: new RegExp(`^${move.module}`) }).click();
  await next.click();
  return dialog;
}

export const roomChoice = (dialog: Locator): Locator =>
  dialog.getByRole("combobox", { name: "Room", exact: true });

export interface Exam {
  groups: string[];
  date: string;
  start: string;
  end: string;
}

/** Opens Schedule Exam and fills everything but the room. Returns the dialog. */
export async function startExam(page: Page, exam: Exam): Promise<Locator> {
  await page.getByRole("button", { name: "Schedule exam" }).click();
  const dialog = page.getByRole("dialog", { name: "Schedule exam" });
  await expect(dialog.getByRole("combobox", { name: "Subject" })).toHaveValue("Algoritmi");
  for (const group of exam.groups) await dialog.getByRole("checkbox", { name: group }).check();
  await dialog.getByLabel("Exam date").fill(exam.date);
  await dialog.getByRole("combobox", { name: "From" }).selectOption(exam.start);
  await dialog.getByRole("combobox", { name: "To" }).selectOption(exam.end);
  return dialog;
}
