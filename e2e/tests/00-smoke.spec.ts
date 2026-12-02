import type { Role } from "../helpers/db";
import { ADMIN } from "../helpers/stack";
import { expect, test } from "../helpers/test";

// The home page greets each role in its own words.
const HOME: Record<string, string> = {
  admin: "Requests waiting for you.",
  professor: "Your week and your rooms.",
  student_org: "Find a room for your activity.",
  student: "Know where your lecture is.",
};

for (const role of ["admin", "professor", "student_org", "student"] as Role[]) {
  test(`${role}: the home page and the timetable open without console errors`, async ({
    as,
    consoleErrors,
  }) => {
    const page = await as(role);

    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1, name: HOME[role] })).toBeVisible();
    await page.goto("/timetable");
    await expect(page.getByRole("heading", { level: 1, name: "Weekly timetable" })).toBeVisible();
    await page.waitForLoadState("networkidle");
    // Only a professor and a student get "My schedule".
    await expect(page.getByRole("tab", { name: "My schedule" })).toBeVisible({
      visible: role === "professor" || role === "student",
    });
    // Only an admin is let into the admin pages.
    await page.goto("/admin/");
    await expect(page).toHaveURL(role === "admin" ? /\/admin\/$/ : /\/$/);
    await page.waitForLoadState("networkidle");

    expect(consoleErrors).toEqual([]);
  });
}

for (const role of ["admin", "professor", "student_org", "student"] as Role[]) {
  test(`${role}: bookings and free rooms open without console errors`, async ({
    as,
    seed,
    consoleErrors,
  }) => {
    const page = await as(role);

    await page.goto("/bookings/");
    await page.getByLabel("Faculty").selectOption(seed.faculties.fa);
    await page.waitForLoadState("networkidle");
    await page.goto("/rooms/free");
    await page.getByLabel("Faculty").selectOption(seed.faculties.fa);
    await page.waitForLoadState("networkidle");

    expect(consoleErrors).toEqual([]);
  });
}

test("the Changes page is gone: no link in the menu or the footer, and its address gives the 404 page", async ({
  as,
}) => {
  const page = await as("student");
  await page.goto("/timetable");
  await expect(page.getByRole("link", { name: "Changes", exact: true })).toHaveCount(0);

  const response = await page.goto("/changes");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { level: 1, name: "This room is not on the map" })).toBeVisible();
});

test("the placeholder rooms pages are gone: their addresses give the 404 page, and Rooms opens the free-rooms page", async ({
  as,
}) => {
  const page = await as("student");
  await page.goto("/timetable");
  const nav = page.getByRole("navigation").first();
  await expect(nav.getByRole("link", { name: "Rooms", exact: true })).toHaveAttribute(
    "href",
    "/rooms/free",
  );

  for (const path of ["/rooms/", "/rooms/detail"]) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBe(404);
  }
  expect((await page.goto("/rooms/free"))?.status()).toBe(200);
});

test("every admin tab opens without console errors", async ({ as, consoleErrors }) => {
  const page = await as("admin");
  await page.goto("/admin/");
  const tabs = page.getByRole("tab");
  await expect(tabs).toHaveCount(6);
  for (const tab of await tabs.all()) {
    await tab.click();
    await expect(tab).toHaveAttribute("aria-selected", "true");
    await page.waitForLoadState("networkidle");
  }

  expect(consoleErrors).toEqual([]);
});

test("the admin signs in with the form on the login page", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: /administrator access|acces administrator/i }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel(/username|utilizator/i).fill(ADMIN.username);
  await dialog.getByLabel(/password|parol/i).fill(ADMIN.password);
  await dialog.getByRole("button", { name: /sign in|autentific|intr/i }).click();

  await expect(page.getByRole("heading", { level: 1, name: HOME.admin })).toBeVisible();
});

test("a visitor without a session is sent to the login page", async ({ page }) => {
  await page.goto("/timetable");

  await expect(page).toHaveURL(/\/login$/);
});
