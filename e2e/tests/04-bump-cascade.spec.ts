/*
 * The priority bump (D-035, D-037): the preview, the commit and its refusals. The scenarios are in
 * backend/scripts/seed_e2e.py; they all happen on the Wednesday of week 2.
 */
import type { Locator, Page } from "@playwright/test";
import { addDays, query, type Seed } from "../helpers/db";
import { openMySchedule, roomChoice, startMove } from "../helpers/professor";
import { expect, test } from "../helpers/test";

const preview = (scope: Page | Locator) =>
  scope.getByRole("region", { name: "Preview of the changes" });
const entry = (scope: Locator, title: string) =>
  scope.getByRole("listitem").filter({ hasText: title });

/** `[room, status, start]` of a booking. */
const booking = (id: string) =>
  query(
    `SELECT c.name || ' ' || b.status || ' ' || b.start_time FROM bookings b
     JOIN classrooms c ON c.id = b.classroom_id WHERE b.id = '${id}'`,
  )[0];

/** Where the live copy of the faculty B exam is. */
const exam = () =>
  query(
    `SELECT c.name || ' ' || a.start_time FROM activities a JOIN classrooms c
     ON c.id = a.classroom_id WHERE a.name = 'Examen B' AND a.status = 'APPROVED'`,
  );

/** The professor moves the A1 class onto the exam: 09:40–11:10 in A102 on the scenario's day. */
async function moveOntoTheExam(page: Page, seed: Seed): Promise<Locator> {
  await openMySchedule(page, seed.weeks.next);
  const dialog = await startMove(page, {
    activity: seed.classes["algo-a1"],
    from: seed.weeks.next,
    to: seed.scenario.date,
    module: "09:40–11:10",
  });
  await roomChoice(dialog).selectOption(seed.rooms.A102);
  await expect(preview(dialog)).toBeVisible();
  return dialog;
}

async function confirmMove(page: Page, dialog: Locator): Promise<void> {
  await preview(dialog).getByRole("button", { name: "Confirm and move" }).click();
  await expect(page.getByText("The activity has been moved.")).toBeVisible();
  // Tuesday's class of the other group has the same room and times, so there are two.
  await expect(
    page.getByRole("grid").getByRole("button", { name: /Algoritmi.*A102 09:40–11:10/ }),
  ).toHaveCount(2);
}

test.describe("a cascade with a relocation", () => {
  test.use({ scenario: "cascade" });

  test("moving a class sends the exam to B201 and the booking there elsewhere", async ({
    as,
    seed,
  }) => {
    const professor = await as("professor");
    const dialog = await moveOntoTheExam(professor, seed);
    const plan = preview(dialog);

    await expect(plan.getByRole("heading", { name: "Moving (2)" })).toBeVisible();
    await expect(plan.getByRole("heading", { name: /Cancelled/ })).toHaveCount(0);
    await expect(entry(plan, "Examen B")).toContainText(/Moves to: B201 · .*10:00–11:00/);
    await expect(entry(plan, "Club de dezbateri")).toContainText("Moves to:");
    // Nothing is written by the preview.
    expect(exam()).toEqual(["A102 10:00:00"]);

    await confirmMove(professor, dialog);

    expect(exam()).toEqual(["B201 10:00:00"]);
    const moved = booking(seed.scenario.booking);
    expect(moved).toContain(" approved ");
    expect(moved).not.toBe("B201 approved 10:00:00");

    const student = await as("student");
    await student.goto(
      `/timetable?mode=group&faculty_id=${seed.faculties.fb}&id=${seed.groups["E2E-B1"]}` +
        `&date=${seed.weeks.next}`,
    );
    await expect(
      student.getByRole("grid").getByRole("button", { name: /Examen B.*B201 10:00–11:00/ }),
    ).toBeVisible();
    await student.goto("/bookings/");
    await expect(
      student.getByRole("listitem").filter({ hasText: "Club de dezbateri" }),
    ).toContainText("Approved");
  });
});

test.describe("a cascade with a cancellation", () => {
  test.use({ scenario: "cascade_full" });

  test("a booking with nowhere left to go is cancelled", async ({ as, seed }) => {
    const professor = await as("professor");
    const dialog = await moveOntoTheExam(professor, seed);
    const plan = preview(dialog);

    await expect(plan.getByRole("heading", { name: "Moving (1)" })).toBeVisible();
    await expect(plan.getByRole("heading", { name: "Cancelled (1)" })).toBeVisible();
    await expect(entry(plan, "Club de dezbateri")).toContainText("Will be cancelled");

    await confirmMove(professor, dialog);

    expect(exam()).toEqual(["B201 10:00:00"]);
    expect(booking(seed.scenario.booking)).toBe("B201 cancelled 10:00:00");
    const student = await as("student");
    await student.goto("/bookings/");
    const mine = student.getByRole("listitem").filter({ hasText: "Club de dezbateri" });
    await expect(mine).toContainText("Cancelled");
    await expect(mine).toContainText("This booking was cancelled automatically.");
  });
});

test.describe("an unresolvable chain", () => {
  test.use({ scenario: "unresolvable" });

  test("says why, cannot be confirmed and changes nothing", async ({ as, seed }) => {
    const professor = await as("professor");
    const dialog = await moveOntoTheExam(professor, seed);
    const plan = preview(dialog);

    await expect(plan.getByRole("heading", { name: "This slot cannot be used" })).toBeVisible();
    await expect(
      plan.getByText(
        "An activity that would have to move (exam, event or organization) has no other room or time.",
      ),
    ).toBeVisible();
    await expect(plan.getByRole("button", { name: "Confirm and move" })).toBeDisabled();
    await expect(dialog.getByRole("button", { name: "Move activity" })).toBeHidden();
    expect(exam()).toEqual(["A102 10:00:00"]);
    expect(query("SELECT count(*) FROM activity_exceptions")).toEqual(["0"]);
  });
});

test.describe("a student organization over a student", () => {
  test.use({ scenario: "student_booking" });

  test("sees the preview, then the admin sees it and approves", async ({ as, seed }) => {
    const title = "Targ de voluntariat";
    const org = await as("student_org");
    await org.goto("/bookings/");
    await org.getByLabel("Faculty").selectOption({ label: "Facultatea A (E2E)" });
    await org.getByLabel("Room", { exact: true }).selectOption(seed.rooms.A103);
    await org.getByLabel("Date", { exact: true }).fill(seed.scenario.date);
    await org.getByLabel("From module").selectOption("0");
    await org.getByLabel("To module").selectOption("0");
    await org.getByLabel("Title or reason").fill(title);
    await org.getByRole("button", { name: "Request to book" }).click();

    await expect(
      preview(org).getByRole("heading", { name: "What would change if the request is approved" }),
    ).toBeVisible();
    await expect(entry(preview(org), "Seara de film")).toBeVisible();
    await preview(org).getByRole("button", { name: "Send request" }).click();
    await expect(org.getByRole("listitem").filter({ hasText: title })).toContainText("Pending");
    // A pending request moves nothing.
    expect(booking(seed.scenario.booking)).toBe("A103 approved 08:00:00");

    const admin = await as("admin");
    await admin.goto("/admin/");
    await admin
      .getByRole("row")
      .filter({ hasText: title })
      .getByRole("button", { name: "Accept" })
      .click();
    await expect(
      preview(admin).getByRole("heading", { name: "What changes if you confirm" }),
    ).toBeVisible();
    await expect(entry(preview(admin), "Seara de film")).toContainText("Moves to: A103");
    await preview(admin).getByRole("button", { name: "Approve and move" }).click();
    await expect(admin.getByText("The booking is approved.")).toBeVisible();

    // Only A103 is large enough, so the student keeps the room at another time.
    const moved = booking(seed.scenario.booking);
    expect(moved).toMatch(/^A103 approved /);
    expect(moved).not.toBe("A103 approved 08:00:00");
    await org.reload();
    await expect(org.getByRole("listitem").filter({ hasText: title })).toContainText("Approved");
  });
});

test("a pending request is not shown to the professor and is then rejected", async ({
  as,
  seed,
}) => {
  const title = "Seara de sah";
  const wednesday = addDays(seed.weeks.next, 2);
  const student = await as("student");
  await student.goto("/bookings/");
  await student.getByLabel("Faculty").selectOption({ label: "Facultatea A (E2E)" });
  await student.getByLabel("Room", { exact: true }).selectOption(seed.rooms.A103);
  await student.getByLabel("Date", { exact: true }).fill(wednesday);
  await student.getByLabel("From module").selectOption("0");
  await student.getByLabel("To module").selectOption("0");
  await student.getByLabel("Title or reason").fill(title);
  await student.getByRole("button", { name: "Request to book" }).click();
  const mine = student.getByRole("listitem").filter({ hasText: title });
  await expect(mine).toContainText("Pending");

  const professor = await as("professor");
  await openMySchedule(professor, seed.weeks.next);
  const dialog = await startMove(professor, {
    activity: seed.classes["algo-a1"],
    from: seed.weeks.next,
    to: wednesday,
    module: "08:00–09:30",
  });
  await roomChoice(dialog).selectOption(seed.rooms.A103);
  await expect(preview(dialog)).toHaveCount(0);
  await dialog.getByRole("button", { name: "Move activity" }).click();
  await expect(professor.getByText("The activity has been moved.")).toBeVisible();

  await student.reload();
  await expect(mine).toContainText("Rejected");
  await expect(mine).toContainText("This request was rejected automatically.");
});
