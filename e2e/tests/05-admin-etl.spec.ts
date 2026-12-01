/*
 * The admin's data import view (D-032, D-033). The report and the overlaps are seeded: starting an
 * import would call the university's servers, so no test presses that button.
 */
import { expect, test } from "../helpers/test";

test.use({ scenario: "etl" });

test("shows the last import, and an accepted conflict stays dismissed", async ({ as }) => {
  const page = await as("admin");
  await page.goto("/admin/");
  await page.getByRole("tab", { name: "Data import" }).click();

  await expect(page.getByRole("heading", { name: "Result of the last import" })).toBeVisible();
  await expect(page.getByText("Classes added: 4 · updated: 2 · unchanged: 7")).toBeVisible();
  await expect(page.getByText("To resolve: 2 · accepted: 0")).toBeVisible();
  const first = page.getByRole("row").filter({ hasText: "Fizica" });
  await expect(first).toContainText("Chimie");
  await expect(first).toContainText("room A101");

  await first.getByRole("button", { name: "Accept", exact: true }).click();

  await expect(page.getByText("To resolve: 1 · accepted: 1")).toBeVisible();
  await expect(first).toHaveCount(0);

  await page.reload();
  await page.getByRole("tab", { name: "Data import" }).click();
  await expect(page.getByText("To resolve: 1 · accepted: 1")).toBeVisible();
  await expect(first).toHaveCount(0);
  await expect(page.getByRole("row").filter({ hasText: "Istorie" })).toContainText("Geografie");
});
