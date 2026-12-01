import type { Role } from "../helpers/db";
import { ADMIN } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const HOME = "Know where your lecture is. Find a free room in seconds.";

for (const role of ["admin", "professor", "student_org", "student"] as Role[]) {
  test(`${role}: the home page and the timetable open without console errors`, async ({
    as,
    consoleErrors,
  }) => {
    const page = await as(role);

    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: HOME })).toBeVisible();
    await page.goto("/timetable");
    await expect(page.getByRole("heading", { level: 1, name: "Weekly timetable" })).toBeVisible();
    await page.waitForLoadState("networkidle");
    // Only a professor gets "My schedule".
    await expect(page.getByRole("tab", { name: "My schedule" })).toBeVisible({
      visible: role === "professor",
    });
    // Only an admin is let into the admin pages.
    await page.goto("/admin/");
    await expect(page).toHaveURL(role === "admin" ? /\/admin\/$/ : /\/$/);
    await page.waitForLoadState("networkidle");

    expect(consoleErrors).toEqual([]);
  });
}

test("the admin signs in with the form on the login page", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: /administrator access|acces administrator/i }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel(/username|utilizator/i).fill(ADMIN.username);
  await dialog.getByLabel(/password|parol/i).fill(ADMIN.password);
  await dialog.getByRole("button", { name: /sign in|autentific|intr/i }).click();

  await expect(page.getByRole("heading", { level: 1, name: HOME })).toBeVisible();
});

test("a visitor without a session is sent to the login page", async ({ page }) => {
  await page.goto("/timetable");

  await expect(page).toHaveURL(/\/login$/);
});
