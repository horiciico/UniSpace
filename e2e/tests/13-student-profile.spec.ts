/* The Profile page: only a student has it, in the profile menu where Settings used to be. A student
 * changes their faculty and group there. Screenshots go to docs/design/screens/. */
import path from "node:path";
import { REPO } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const SCREENS = path.join(REPO, "docs", "design", "screens");

test("a student opens Profile from the menu and changes their group", async ({ as }) => {
  const student = await as("student");
  await student.goto("/");
  await student.locator(".profile-menu__trigger").click();
  await expect(student.getByRole("link", { name: "Settings" })).toHaveCount(0);
  await student.getByRole("link", { name: "Profile" }).click();

  await expect(student).toHaveURL(/\/profile$/);
  await expect(student.getByRole("heading", { level: 1, name: "Your profile" })).toBeVisible();
  await expect(student.locator("#pf-name")).toHaveText("Student E2E");
  await expect(student.getByLabel("Faculty", { exact: true })).toHaveValue(/.+/);
  await expect(student.getByLabel("Group", { exact: true })).toHaveValue(/.+/);
  await expect(student.getByRole("button", { name: "Save" })).toBeDisabled();

  await student.getByLabel("Group", { exact: true }).selectOption({ label: "E2E-A2" });
  await student.getByRole("button", { name: "Save" }).click();
  await expect(student.getByText("Saved. Your timetable now follows E2E-A2.")).toBeVisible();

  // The choice is kept: a new visit shows it.
  await student.reload();
  await expect(student.getByLabel("Group", { exact: true })).toHaveValue(/.+/);
  await expect(student.locator("#pf-group option:checked")).toHaveText("E2E-A2");
});

test("nobody else has a Profile page or a link to it", async ({ as }) => {
  for (const role of ["professor", "admin", "student_org"] as const) {
    const page = await as(role);
    await page.goto("/");
    await page.locator(".profile-menu__trigger").click();
    await expect(page.getByRole("link", { name: "Profile" })).toHaveCount(0);
    await expect(page.getByRole("link", { name: "Settings" })).toHaveCount(0);

    await page.goto("/profile");
    await expect(page).not.toHaveURL(/\/profile$/);
  }
});

test("the old Settings address leads to Profile", async ({ as }) => {
  const student = await as("student");
  await student.goto("/settings");
  await expect(student).toHaveURL(/\/profile$/);
});

test("screenshots of the Profile page, light and dark", async ({ as }) => {
  const student = await as("student");
  await student.setViewportSize({ width: 1100, height: 800 });
  for (const theme of ["light", "dark"] as const) {
    await student.addInitScript((mode) => localStorage.setItem("unispace-theme", mode), theme);
    await student.goto("/profile");
    await expect(student.locator("#pf-group option:checked")).not.toHaveText("Choose your group");
    await student.screenshot({ path: path.join(SCREENS, `DS-unispace-profile.${theme}.png`) });
  }
});
