/* The other half of approval: refusals, taken slots, and the admin's cancellation (C-006, C-007). */
import { fillBooking } from "../helpers/booking";
import { addDays, query } from "../helpers/db";
import { expect, test } from "../helpers/test";

const status = (id: string) => query(`SELECT status FROM bookings WHERE id = '${id}'`)[0];

test.describe("a waiting request", () => {
  test.use({ scenario: "pending_booking" });

  test("the admin rejects it with a message and the student sees why", async ({ as, seed }) => {
    const admin = await as("admin");
    await admin.goto("/admin/");
    const request = admin.getByRole("row").filter({ hasText: "Seara de film" });
    await request.getByRole("button", { name: "Reject" }).click();
    await admin.getByLabel("Message to Student E2E (optional)").fill("Sala este in renovare.");
    await admin.getByRole("button", { name: "Reject request" }).click();
    await expect(admin.getByText("The request was rejected.")).toBeVisible();
    await expect(request).toHaveCount(0);

    const student = await as("student");
    await student.goto("/bookings/");
    const mine = student.getByRole("listitem").filter({ hasText: "Seara de film" });
    await expect(mine).toContainText("Rejected");
    await expect(mine).toContainText("Note from the administrator: Sala este in renovare.");
    expect(status(seed.scenario.booking)).toBe("rejected");
  });
});

test.describe("an approved booking", () => {
  test.use({ scenario: "student_booking" });

  test("the admin cancels it from the history", async ({ as, seed }) => {
    const admin = await as("admin");
    await admin.goto("/admin/");
    await admin.getByRole("tab", { name: "Booking history" }).click();
    const row = admin.getByRole("row").filter({ hasText: "Seara de film" });
    await row.getByRole("button", { name: "Cancel the booking Seara de film" }).click();
    await admin.getByLabel("Message to the requester (optional)").fill("Eveniment oficial.");
    await admin.getByRole("button", { name: "Cancel booking", exact: true }).click();
    await expect(admin.getByText("The booking was cancelled and marked rejected.")).toBeVisible();
    await expect(row.first()).toContainText("Rejected");

    const student = await as("student");
    await student.goto("/bookings/");
    const mine = student.getByRole("listitem").filter({ hasText: "Seara de film" });
    await expect(mine).toContainText("Rejected");
    await expect(mine).toContainText("Eveniment oficial.");
    expect(status(seed.scenario.booking)).toBe("rejected");
  });
});

test("a slot that is already taken is refused and nothing is saved", async ({ as, seed }) => {
  const student = await as("student");
  // The A1 class is in A101 on Monday, 08:00 to 09:30.
  await fillBooking(student, { room: seed.rooms.A101, date: seed.weeks.next, title: "Seara" });
  await student.getByRole("button", { name: "Request to book" }).click();

  await expect(
    student.getByText("The room is taken at that time. Choose another time or another room."),
  ).toBeVisible();
  expect(query("SELECT count(*) FROM bookings")).toEqual(["0"]);

  // Wednesday of that week is free in the same room.
  await student.getByLabel("Date", { exact: true }).fill(addDays(seed.weeks.next, 2));
  await student.getByRole("button", { name: "Request to book" }).click();
  await expect(student.getByText(/The request was sent/)).toBeVisible();
});
