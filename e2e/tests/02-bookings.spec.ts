/* A student's booking from request to cancellation (C-005, C-006, D-037 rule 7). */
import type { Page } from "@playwright/test";
import { addDays, type Seed } from "../helpers/db";
import { expect, test } from "../helpers/test";

const TITLE = "Seara de sah";

async function openRoomWeek(page: Page, seed: Seed): Promise<void> {
  await page.goto(
    `/timetable?mode=room&faculty_id=${seed.faculties.fa}&id=${seed.rooms.A103}` +
      `&date=${seed.weeks.next}`,
  );
  await expect(page.getByRole("grid")).toBeVisible();
}

test("a student books, the admin approves, the student cancels and the room is free again", async ({
  as,
  seed,
}) => {
  const student = await as("student");
  const admin = await as("admin");
  const wednesday = addDays(seed.weeks.next, 2);
  const mine = student.getByRole("listitem").filter({ hasText: TITLE });
  const slot = { name: "Book 08:00–09:30, Wed" };
  const booked = { name: new RegExp(TITLE) };

  await student.goto("/bookings/");
  await student.getByLabel("Faculty").selectOption({ label: "Facultatea A (E2E)" });
  const room = student.getByLabel("Room", { exact: true });
  await expect(room.getByRole("option", { name: /A103/ })).toBeAttached();
  await expect(room.getByRole("option", { name: /fara sala/ })).toHaveCount(0);
  await room.selectOption(seed.rooms.A103);
  await student.getByLabel("Date", { exact: true }).fill(wednesday);
  await student.getByLabel("From module").selectOption("0");
  await student.getByLabel("To module").selectOption("0");
  await student.getByLabel("Title or reason").fill(TITLE);
  await student.getByRole("button", { name: "Request to book" }).click();

  await expect(student.getByText("The request was sent.")).toBeVisible();
  await expect(mine).toContainText("Pending");

  await admin.goto("/admin/");
  const request = admin.getByRole("row").filter({ hasText: TITLE });
  await request.getByRole("button", { name: "Accept" }).click();
  await expect(admin.getByText("The booking is approved.")).toBeVisible();
  await expect(request).toHaveCount(0);

  await openRoomWeek(student, seed);
  await expect(student.getByRole("grid").getByRole("button", booked)).toBeVisible();
  await expect(student.getByRole("grid").getByRole("button", slot)).toHaveCount(0);

  await student.goto("/bookings/");
  await expect(mine).toContainText("Approved");
  await mine.getByRole("button", { name: `Cancel the request ${TITLE}` }).click();
  await expect(mine.getByRole("alert")).toHaveText("Cancel this booking? This cannot be undone.");
  await mine.getByRole("button", { name: "Cancel the booking" }).click();
  await expect(mine).toContainText("Cancelled");

  await openRoomWeek(student, seed);
  await expect(student.getByRole("grid").getByRole("button", slot)).toBeVisible();
  await expect(student.getByRole("grid").getByRole("button", booked)).toHaveCount(0);
});
