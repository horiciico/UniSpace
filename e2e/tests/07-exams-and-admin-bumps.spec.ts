/* Cancelling an exam, and the two bump previews the cascade spec does not open (D-037). */
import { fillBooking } from "../helpers/booking";
import { query } from "../helpers/db";
import { openMySchedule, roomChoice, startExam } from "../helpers/professor";
import { expect, test } from "../helpers/test";

const booking = (id: string) =>
  query(`SELECT status || ' ' || start_time FROM bookings WHERE id = '${id}'`)[0];

test.describe("a professor's own exam", () => {
  test.use({ scenario: "own_exam" });

  test("is cancelled from My schedule", async ({ as, seed }) => {
    const professor = await as("professor");
    await openMySchedule(professor, seed.weeks.exam);
    const block = professor.getByRole("grid").getByRole("button", { name: /Algoritmi.*A103/ });
    await block.click();
    const dialog = professor.getByRole("dialog");
    const cancel = dialog.getByRole("button", { name: "Cancel the exam" });
    await cancel.click();
    await expect(dialog.getByRole("alert")).toContainText("Cancel this exam?");
    // Keeping it goes back to the details.
    await dialog.getByRole("button", { name: "Keep it" }).click();
    await cancel.click();
    await expect(dialog.getByRole("alert")).toBeVisible();
    await cancel.click();

    await expect(professor.getByText("The exam was cancelled.")).toBeVisible();
    await expect(block).toHaveCount(0);
    expect(query(`SELECT status FROM activities WHERE id = '${seed.scenario.exam}'`)).toEqual([
      "CANCELLED",
    ]);
  });
});

test.describe("an exam over a student booking", () => {
  test.use({ scenario: "exam_over_booking" });

  test("previews the move, then schedules the exam", async ({ as, seed }) => {
    const professor = await as("professor");
    await openMySchedule(professor, seed.weeks.exam);
    const dialog = await startExam(professor, {
      groups: ["E2E-A1"],
      date: seed.scenario.date,
      start: "10:00",
      end: "13:00",
    });
    await roomChoice(dialog).selectOption(seed.rooms.A103);
    const plan = dialog.getByRole("region", { name: "Preview of the changes" });
    await expect(plan.getByRole("listitem").filter({ hasText: "Seara de film" })).toBeVisible();
    expect(booking(seed.scenario.booking)).toBe("approved 10:00:00");

    await plan.getByRole("button", { name: "Confirm and schedule" }).click();

    await expect(professor.getByText("Exam scheduled.")).toBeVisible();
    expect(booking(seed.scenario.booking)).not.toBe("approved 10:00:00");
  });
});

test.describe("an admin booking over a student's", () => {
  test.use({ scenario: "student_booking" });

  test("previews the move, then books", async ({ as, seed }) => {
    const admin = await as("admin");
    await fillBooking(admin, { room: seed.rooms.A103, date: seed.scenario.date, title: "Senat" });
    await admin.getByRole("button", { name: "Book the room" }).click();
    const plan = admin.getByRole("region", { name: "Preview of the changes" });
    await expect(plan.getByRole("listitem").filter({ hasText: "Seara de film" })).toBeVisible();

    await plan.getByRole("button", { name: "Confirm and book" }).click();

    await expect(admin.getByText("The booking was approved.")).toBeVisible();
    expect(booking(seed.scenario.booking)).not.toBe("approved 08:00:00");
  });

  test("saves nothing when the plan changed after the preview", async ({ as, seed }) => {
    const admin = await as("admin");
    await fillBooking(admin, {
      room: seed.rooms.A103,
      date: seed.scenario.date,
      title: "Senat",
      from: 0,
      to: 1,
    });
    await admin.getByRole("button", { name: "Book the room" }).click();
    const plan = admin.getByRole("region", { name: "Preview of the changes" });
    await expect(plan.getByRole("heading", { name: "Moving (1)" })).toBeVisible();

    // Someone else takes the second module before the admin confirms.
    query(
      `INSERT INTO bookings SELECT (jsonb_populate_record(b, jsonb_build_object(
         'id', gen_random_uuid(), 'title', 'Alta seara',
         'start_time', '09:40', 'end_time', '11:10'))).*
       FROM bookings b WHERE b.id = '${seed.scenario.booking}'`,
    );
    await plan.getByRole("button", { name: "Confirm and book" }).click();

    await expect(plan.getByRole("alert")).toBeVisible();
    await expect(plan.getByRole("heading", { name: "Moving (2)" })).toBeVisible();
    expect(query("SELECT count(*) FROM bookings WHERE title = 'Senat'")).toEqual(["0"]);
    expect(booking(seed.scenario.booking)).toBe("approved 08:00:00");
  });
});
