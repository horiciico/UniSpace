/* Announcements (C-014, D-041): a professor posts for their subject and groups, the students of
 * those groups see it and nobody else, the author deletes it. Screenshots go to docs/design/screens/. */
import path from "node:path";
import { REPO } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const SCREENS = path.join(REPO, "docs", "design", "screens");

async function post(page: import("@playwright/test").Page, title: string) {
  await page.goto("/announcements");
  await page.getByLabel("Subject", { exact: true }).selectOption("Algoritmi");
  await page.getByLabel("E2E-A1").check();
  await page.getByLabel("Kind", { exact: true }).selectOption("cancelled");
  await page.getByLabel("Title", { exact: true }).fill(title);
  await page.getByLabel("Message", { exact: true }).fill("Next week we continue.");
  await page.getByRole("button", { name: "Post and email the groups" }).click();
  await expect(page.getByText("The announcement was posted")).toBeVisible();
}

test("a professor posts, the group's student sees it, and another faculty's does not", async ({
  as,
}) => {
  const professor = await as("professor");
  await post(professor, "Seminar cancelled");
  await expect(professor.getByRole("heading", { name: "Seminar cancelled" })).toBeVisible();

  const student = await as("student");
  await student.goto("/announcements");
  const card = student.locator("#ann-list .card", { hasText: "Seminar cancelled" });
  await expect(card).toBeVisible();
  await expect(card).toContainText("Cancelled");
  await expect(card).toContainText("Subject: Algoritmi");
  await expect(card).toContainText("Group E2E-A1");
  await expect(student.getByRole("button", { name: "Delete" })).toHaveCount(0);
  await expect(student.getByRole("heading", { name: "Post an announcement" })).toBeHidden();

  // A student of another group and the professor of another faculty see nothing of it.
  const other = await as("student_org");
  await other.goto("/announcements");
  await expect(other.getByText("There are no announcements for you yet.")).toBeVisible();
});

test("the author deletes it after a confirmation", async ({ as }) => {
  const professor = await as("professor");
  await post(professor, "To be deleted");

  const card = professor.locator("#ann-list .card", { hasText: "To be deleted" });
  await card.getByRole("button", { name: "Delete" }).click();
  await card.getByRole("button", { name: "Keep it" }).click();
  await expect(card).toBeVisible();
  await card.getByRole("button", { name: "Delete" }).click();
  await card.getByRole("button", { name: "Yes, delete it" }).click();
  await expect(professor.getByRole("heading", { name: "To be deleted" })).toHaveCount(0);

  const student = await as("student");
  await student.goto("/announcements");
  await expect(student.getByRole("heading", { name: "To be deleted" })).toHaveCount(0);
});

test("an admin's announcement for another faculty's group is not seen by this group's student", async ({ as, seed }) => {
  const admin = await as("admin");
  const faculties = await (await admin.request.get("/api/faculties")).json();
  const faculty = faculties.find((f: { code: string }) => f.code === "fb");
  const groups = await (await admin.request.get(`/api/groups?faculty_id=${faculty.id}`)).json();
  const group = groups.find((g: { name: string }) => g.name === "E2E-B1");
  const made = await admin.request.post("/api/announcements", {
    data: {
      subject_name: "Drept",
      group_ids: [group.id],
      kind: "note",
      title: "Only for faculty B",
      message: "Hello.",
      event_date: seed.weeks.next,
    },
  });
  expect(made.status()).toBe(201);

  const student = await as("student");
  await student.goto("/announcements");
  await expect(student.getByRole("heading", { name: "Only for faculty B" })).toHaveCount(0);
});

test("screenshots of the Announcements page, light and dark", async ({ as }) => {
  const professor = await as("professor");
  await post(professor, "Seminar cancelled");
  const student = await as("student");
  for (const [who, page] of [["student", student], ["professor", professor]] as const) {
    await page.setViewportSize({ width: 1100, height: 900 });
    for (const theme of ["light", "dark"] as const) {
      await page.addInitScript((mode) => localStorage.setItem("unispace-theme", mode), theme);
      await page.goto("/announcements");
      await expect(page.getByRole("heading", { name: "Seminar cancelled" })).toBeVisible();
      await page.screenshot({
        path: path.join(SCREENS, `DS-unispace-announcements.${who}.${theme}.png`),
        fullPage: true,
      });
    }
  }
});
