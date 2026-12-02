/* The home page: what each role sees at first glance, from real data and no sample numbers.
 * Screenshots go to docs/design/screens/. */
import path from "node:path";
import { REPO } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const SCREENS = path.join(REPO, "docs", "design", "screens");
const SAMPLE = /sample data|placeholder|coming soon|CS-2A/i;

test("a student sees today, their requests, free rooms and announcements", async ({ as }) => {
  const student = await as("student");
  await student.goto("/");

  await expect(student.locator("#hero-title")).toHaveText("Know where your lecture is.");
  await expect(student.locator("#home-today-title")).toContainText("Today · Group E2E-A1");
  await expect(student.locator("#home-today-body")).not.toContainText("could not be loaded");
  await expect(student.locator("#home-mine-body")).toContainText("You have not requested a room yet.");
  await expect(student.locator("#home-free-body")).not.toContainText("could not be loaded");
  await expect(student.locator("#home-ann")).toBeVisible();
  await expect(student.locator("#home-how")).toBeVisible();
  await expect(student.locator("#home-pending")).toBeHidden();
  await expect(student.locator("#home-stats")).toBeHidden();
  await expect(student.locator("main")).not.toContainText(SAMPLE);
});

test.describe("a student with a waiting request", () => {
  test.use({ scenario: "pending_booking" });

  test("sees it in the last requests, and the admin sees it waiting", async ({ as }) => {
    const student = await as("student");
    await student.goto("/");
    const mine = student.locator("#home-mine-body li").filter({ hasText: "Seara de film" });
    await expect(mine).toContainText("Pending");
    await expect(mine).toContainText("A103");

    const admin = await as("admin");
    await admin.goto("/");
    await expect(admin.locator("#hero-title")).toHaveText("Requests waiting for you.");
    await expect(admin.locator("#home-stat-pending")).toHaveText("1");
    await expect(admin.locator("#home-pending-title")).toHaveText("Pending requests · 1 waiting");
    const waiting = admin.locator("#home-pending-body li").filter({ hasText: "Seara de film" });
    await expect(waiting).toContainText("Student E2E (Student)");
    await expect(admin.locator("#home-stat-free")).not.toHaveText("–");
    await expect(admin.locator("#home-stat-rooms")).not.toHaveText("–");
    await admin.getByRole("link", { name: "Review requests", exact: true }).first().click();
    await expect(admin).toHaveURL(/\/admin\/?$/);
  });
});

test("an admin has no booking steps and no own requests", async ({ as }) => {
  const admin = await as("admin");
  await admin.goto("/");

  await expect(admin.locator("#home-stats")).toBeVisible();
  await expect(admin.locator("#home-pending-body")).toContainText("No request is waiting.");
  await expect(admin.locator("#home-mine")).toBeHidden();
  await expect(admin.locator("#home-today")).toBeHidden();
  await expect(admin.locator("#home-how")).toBeHidden();
  await expect(admin.locator("main")).not.toContainText(SAMPLE);
});

test("a professor sees their own classes today", async ({ as }) => {
  const professor = await as("professor");
  await professor.goto("/");

  await expect(professor.locator("#hero-title")).toHaveText("Your week and your rooms.");
  await expect(professor.locator("#home-today-title")).toHaveText("Today");
  await expect(professor.locator("#home-today-body")).not.toContainText("could not be loaded");
  await expect(professor.locator("#home-mine")).toBeVisible();
  await expect(professor.locator("main")).not.toContainText(SAMPLE);
});

test("a student organization is led to request a room", async ({ as }) => {
  const org = await as("student_org");
  await org.goto("/");

  await expect(org.locator("#hero-title")).toHaveText("Find a room for your activity.");
  await expect(org.locator("#home-primary")).toHaveAttribute("href", "/bookings/");
  await expect(org.locator("#home-today")).toBeHidden();
  await expect(org.locator("#home-ann")).toBeHidden();
  await expect(org.locator("#home-mine")).toBeVisible();
});

test.describe("a student with no group yet", () => {
  test.use({ scenario: "new_student" });

  test("is pointed to Profile in the Today block", async ({ as }) => {
    const student = await as("student");
    await student.goto("/");
    await expect(student.locator("#home-today-body a")).toHaveAttribute("href", "/profile");
  });
});

test("screenshots of the home page, light and dark", async ({ as }) => {
  for (const role of ["student", "admin"] as const) {
    const page = await as(role);
    await page.setViewportSize({ width: 1100, height: 800 });
    for (const theme of ["light", "dark"] as const) {
      await page.addInitScript((mode) => localStorage.setItem("unispace-theme", mode), theme);
      await page.goto("/");
      await expect(page.locator("#home-free-body")).not.toContainText("Loading");
      await page.screenshot({
        path: path.join(SCREENS, `DS-unispace-home.${role}.${theme}.png`),
        fullPage: true,
      });
    }
  }
});
