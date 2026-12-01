/* Moving a class and scheduling an exam from "My schedule" (D-026, D-030, D-037 rule 2). */
import type { Page } from "@playwright/test";
import { addDays, query } from "../helpers/db";
import { openMySchedule, roomChoice, startExam, startMove } from "../helpers/professor";
import { expect, test } from "../helpers/test";

const block = (page: Page, name: RegExp) => page.getByRole("grid").getByRole("button", { name });

test("a professor moves one occurrence of a weekly class to a free slot", async ({ as, seed }) => {
  const page = await as("professor");
  const monday = seed.weeks.next;
  await openMySchedule(page, monday);
  await expect(block(page, /Algoritmi.*A101 08:00–09:30/)).toBeVisible();

  const dialog = await startMove(page, {
    activity: seed.classes["algo-a1"],
    from: monday,
    to: addDays(monday, 2),
    module: "11:20–12:50",
  });
  await roomChoice(dialog).selectOption(seed.rooms.A103);
  await dialog.getByRole("button", { name: "Move activity" }).click();

  await expect(page.getByText("The activity has been moved.")).toBeVisible();
  await expect(block(page, /Algoritmi.*A103 11:20–12:50/)).toBeVisible();
  await expect(block(page, /Algoritmi.*A101 08:00–09:30/)).toHaveCount(0);
  await block(page, /Algoritmi.*A103 11:20–12:50/).click();
  // Wednesday of that week.
  await expect(page.getByRole("dialog")).toContainText("Wednesday");
});

test("a class can join the professor's own class of another group, in the same room", async ({
  as,
  seed,
}) => {
  const page = await as("professor");
  const monday = seed.weeks.next;
  await openMySchedule(page, monday);

  // The other group's class is on Tuesday, 09:40–11:10, in A102.
  const dialog = await startMove(page, {
    activity: seed.classes["algo-a1"],
    from: monday,
    to: addDays(monday, 1),
    module: "09:40–11:10",
  });
  await roomChoice(dialog).selectOption(seed.rooms.A102);
  await expect(dialog.getByRole("region", { name: "Preview of the changes" })).toHaveCount(0);
  await dialog.getByRole("button", { name: "Move activity" }).click();

  await expect(page.getByText("The activity has been moved.")).toBeVisible();
  await expect(block(page, /Algoritmi.*A102 09:40–11:10/)).toHaveCount(2);
});

test("a professor schedules an exam for two groups, approved at once", async ({ as, seed }) => {
  const page = await as("professor");
  const wednesday = addDays(seed.weeks.exam, 2);
  await openMySchedule(page, seed.weeks.exam);

  const dialog = await startExam(page, {
    groups: ["E2E-A1", "E2E-A2"],
    date: wednesday,
    start: "10:00",
    end: "13:00",
  });
  await expect(dialog.getByText("The professor and the groups are free.")).toBeVisible();
  await roomChoice(dialog).selectOption(seed.rooms.A103);
  const saved = page.waitForResponse(
    (answer) =>
      answer.url().endsWith("/api/professors/me/exams") && answer.request().method() === "POST",
  );
  await dialog.getByRole("button", { name: "Schedule the exam" }).click();

  const { id } = await (await saved).json();
  // The answer holds no status, so the stored one is read.
  expect(query(`SELECT status FROM activities WHERE id = '${id}'`)).toEqual(["APPROVED"]);
  await expect(page.getByText("Exam scheduled.")).toBeVisible();
  const exam = block(page, /Algoritmi.*Exam · A103 10:00–13:00/);
  await expect(exam).toBeVisible();
  // The exam session is drawn by the hour.
  await expect(page.getByRole("grid").getByText("21:00–22:00", { exact: true })).toBeVisible();
  await exam.click();
  await expect(page.getByRole("dialog")).toContainText("E2E-A1, E2E-A2");

  // A student of one of the groups sees it too.
  const student = await as("student");
  await student.goto(
    `/timetable?mode=group&faculty_id=${seed.faculties.fa}&id=${seed.groups["E2E-A1"]}` +
      `&date=${seed.weeks.exam}`,
  );
  await expect(block(student, /Algoritmi.*Exam · A103 10:00–13:00/)).toBeVisible();
});
