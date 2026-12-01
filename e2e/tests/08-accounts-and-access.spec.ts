/* First sign-in (D-022), log out, and what a non-admin is refused by the server. */
import { query } from "../helpers/db";
import { expect, test } from "../helpers/test";

test.describe("a student's first sign-in", () => {
  test.use({ scenario: "new_student" });

  test("asks for faculty and group, and cannot be skipped", async ({ as, seed }) => {
    const student = await as("student");
    await student.goto("/");
    const dialog = student.getByRole("dialog", { name: "Your study details" });
    await expect(dialog).toBeVisible();
    await student.keyboard.press("Escape");
    await expect(dialog).toBeVisible();
    const save = dialog.getByRole("button", { name: "Save and continue" });
    await expect(save).toBeDisabled();

    await dialog.getByLabel("Faculty").selectOption(seed.faculties.fa);
    await dialog.getByLabel("Study formation").selectOption(seed.groups["E2E-A1"]);
    await save.click();
    await expect(dialog).toHaveCount(0);

    // Saved: it is not asked again.
    await student.reload();
    await student.waitForLoadState("networkidle");
    await expect(dialog).toHaveCount(0);
    expect(
      query(`SELECT study_formation_id FROM users WHERE id = '${seed.users.student}'`),
    ).toEqual([seed.groups["E2E-A1"]]);
  });
});

test("after logging out the pages are closed", async ({ as }) => {
  const page = await as("professor");
  await page.goto("/");
  await page.getByRole("button", { name: "User profile" }).click();
  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page).toHaveURL(/\/login$/);

  await page.goto("/timetable");
  await expect(page).toHaveURL(/\/login$/);
  expect((await page.request.get("/api/bookings/my")).status()).toBe(401);
});

test.describe("a user who is not an admin", () => {
  test.use({ scenario: "pending_booking" });

  for (const role of ["student", "professor", "student_org"] as const) {
    test(`${role}: the server refuses every admin action`, async ({ as, seed }) => {
      const { request } = await as(role);
      const booking = seed.scenario.booking;
      const refused = [
        await request.get("/api/admin/bookings/pending"),
        await request.get("/api/admin/bookings"),
        await request.post(`/api/admin/bookings/${booking}/decision`, {
          data: { decision: "approve" },
        }),
        await request.post(`/api/admin/bookings/${booking}/cancel`, { data: {} }),
        await request.get("/api/admin/users"),
        await request.patch(`/api/admin/users/${seed.users.student}/role`, {
          data: { role: "PROFESSOR" },
        }),
        await request.post("/api/admin/invitations", {
          data: { email: "nou@e2e.local", role: "PROFESSOR" },
        }),
        await request.patch(`/api/admin/classrooms/${seed.rooms.A103}`, {
          data: { is_bookable: false },
        }),
        await request.get("/api/admin/academic-periods"),
        await request.get("/api/admin/data-import"),
      ];

      expect(refused.map((answer) => answer.status())).toEqual(refused.map(() => 403));
      expect(query(`SELECT status FROM bookings WHERE id = '${booking}'`)).toEqual(["pending"]);
      expect(query("SELECT count(*) FROM user_invitations")).toEqual(["0"]);
      expect(query(`SELECT is_bookable FROM classrooms WHERE id = '${seed.rooms.A103}'`)).toEqual([
        "t",
      ]);
    });
  }
});
