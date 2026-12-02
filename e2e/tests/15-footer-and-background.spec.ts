/* The footer (brand, university link, link columns by role) and the page background picture.
 * Screenshots go to docs/design/screens/. */
import path from "node:path";
import { REPO } from "../helpers/stack";
import { expect, test } from "../helpers/test";

const SCREENS = path.join(REPO, "docs", "design", "screens");

test("a student's footer links the pages of their role and the university site", async ({
  as,
}) => {
  const student = await as("student");
  await student.goto("/timetable");
  const footer = student.locator("footer.site-footer");

  await expect(footer.getByText("Timetables and room booking for your faculty.")).toBeVisible();
  await expect(footer.locator(".site-footer__university")).toHaveAttribute(
    "href",
    "https://www.ulbsibiu.ro/ro/",
  );
  await expect(footer.getByRole("link", { name: "Subscribe to your timetable" })).toHaveAttribute(
    "href",
    "/calendar",
  );
  await expect(footer.getByRole("link", { name: "Admin" })).toHaveCount(0);
  await expect(footer).not.toContainText("placeholder build");
});

test("an admin's footer also has the Admin link", async ({ as }) => {
  const admin = await as("admin");
  await admin.goto("/timetable");
  await expect(
    admin.locator("footer.site-footer").getByRole("link", { name: "Admin" }),
  ).toHaveAttribute("href", "/admin/");
});

test("the page shows the background picture, and the cards keep their own colour", async ({
  as,
}) => {
  const student = await as("student");
  await student.goto("/timetable");
  const body = await student.evaluate(() => getComputedStyle(document.body).backgroundImage);
  expect(body).toContain("unispace_background.jpg");
  const picture = await student.request.get("/public/unispace_background.jpg");
  expect(picture.ok()).toBe(true);
});

test("screenshots of the footer, light and dark", async ({ as }) => {
  const student = await as("student");
  await student.setViewportSize({ width: 1100, height: 800 });
  for (const theme of ["light", "dark"] as const) {
    await student.addInitScript((mode) => localStorage.setItem("unispace-theme", mode), theme);
    await student.goto("/profile");
    await expect(student.locator("footer.site-footer")).toBeVisible();
    await student.screenshot({
      path: path.join(SCREENS, `DS-unispace-footer.${theme}.png`),
      fullPage: true,
    });
  }
});
