/* "My schedule" for a student: the week of the group saved on their account, with no faculty or
 * group to pick. Screenshots go to docs/design/screens/. */
import path from "node:path";
import { REPO } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const SCREENS = path.join(REPO, "docs", "design", "screens");

test("a student opens My schedule and sees their group's week without filtering", async ({
  as,
  seed,
}) => {
  const student = await as("student");
  await student.goto(`/timetable?date=${seed.weeks.teaching}`);
  await student.getByRole("tab", { name: "My schedule" }).click();

  await expect(student.getByRole("grid")).toBeVisible();
  await expect(student.getByRole("grid")).toContainText("Algoritmi");
  await expect(student.locator("#tt-mine-line")).toContainText("Showing group E2E-A1");
  await expect(student.locator("#tt-filter-faculty")).toBeHidden();
  await expect(student.locator("#tt-filter-entity")).toBeHidden();
  await expect(student.locator("#tt-move-bar")).toBeHidden();
  await expect(student).toHaveURL(/mode=mine/);

  await student.getByRole("button", { name: "Next →" }).click();
  await expect(student.locator("#tt-week-label")).toBeVisible();
  await expect(student.getByRole("grid")).toBeVisible();
});

test("a link to the tab opens it straight away", async ({ as, seed }) => {
  const student = await as("student");
  await student.goto(`/timetable?mode=mine&date=${seed.weeks.teaching}`);
  await expect(student.getByRole("tab", { name: "My schedule" })).toHaveAttribute(
    "aria-selected",
    "true",
  );
  await expect(student.getByRole("grid")).toContainText("Algoritmi");
});

test("only a professor and a student have the tab", async ({ as }) => {
  for (const role of ["admin", "student_org"] as const) {
    const page = await as(role);
    await page.goto("/timetable");
    await expect(page.getByRole("tab", { name: "By group" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "My schedule" })).toBeHidden();
  }
  const professor = await as("professor");
  await professor.goto("/timetable");
  await expect(professor.getByRole("tab", { name: "My schedule" })).toBeVisible();
});

test.describe("a student who has not chosen a group", () => {
  test.use({ scenario: "new_student" });

  // The first-login dialog (D-022) covers the page until a group is chosen; behind it the tab
  // points to Profile, which is where the choice can be changed later.
  test("is pointed to Profile, and asks the timetable for nothing", async ({ as }) => {
    const student = await as("student");
    const asked: string[] = [];
    student.on("request", (request) => {
      if (request.url().includes("/api/schedule")) asked.push(request.url());
    });
    await student.goto("/timetable?mode=mine");
    await expect(student.locator("#tt-no-group")).toBeVisible();
    await expect(student.locator("#tt-no-group a")).toHaveAttribute("href", "/profile");
    await expect(student.getByRole("grid")).toBeHidden();
    expect(asked).toEqual([]);
  });
});

test("screenshots of My schedule, light and dark", async ({ as, seed }) => {
  const student = await as("student");
  await student.setViewportSize({ width: 1100, height: 800 });
  for (const theme of ["light", "dark"] as const) {
    await student.addInitScript((mode) => localStorage.setItem("unispace-theme", mode), theme);
    await student.goto(`/timetable?mode=mine&date=${seed.weeks.teaching}`);
    await expect(student.getByRole("grid")).toContainText("Algoritmi");
    await expect(student.locator("#tt-mine-line")).toBeVisible();
    await student.screenshot({
      path: path.join(SCREENS, `DS-unispace-timetable-student-mine.${theme}.png`),
    });
  }
});
