/* The admin's Users and Rooms tabs (D-025, C-007). */
import { query } from "../helpers/db";
import { expect, test } from "../helpers/test";

test("the admin changes a user's role", async ({ as, seed }) => {
  const admin = await as("admin");
  await admin.goto("/admin/");
  await admin.getByRole("tab", { name: "Users" }).click();
  const role = admin.getByRole("combobox", { name: "Role of student@e2e.local" });
  await role.selectOption({ label: "Teacher" });
  await expect(admin.getByText("Role saved.")).toBeVisible();

  await admin.reload();
  await admin.getByRole("tab", { name: "Users" }).click();
  await expect(role).toHaveValue("PROFESSOR");
  expect(query(`SELECT role FROM users WHERE id = '${seed.users.student}'`)).toEqual([
    "PROFESSOR",
  ]);
});

test("the admin invites someone, copies the link and revokes it", async ({ as }) => {
  const email = "invitat@e2e.local";
  const admin = await as("admin");
  await admin.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await admin.goto("/admin/");
  await admin.getByRole("tab", { name: "Users" }).click();
  const field = admin.getByLabel("Email", { exact: true });
  const send = admin.getByRole("button", { name: "Send invitation" });
  await field.fill(email);
  await send.click();
  await expect(admin.getByText(`Invitation created for ${email}.`)).toBeVisible();
  await admin.getByRole("button", { name: "Copy invite link" }).click();
  await expect(admin.getByText("Link copied.")).toBeVisible();
  expect(await admin.evaluate(() => navigator.clipboard.readText())).toMatch(
    /^http:\/\/localhost:\d+\/.+/,
  );

  // The same address cannot be invited twice, nor can a registered one.
  await field.fill(email);
  await send.click();
  await expect(admin.getByText("An invitation for this email is already waiting.")).toBeVisible();
  await field.fill("student@e2e.local");
  await send.click();
  await expect(admin.getByText(/student@e2e.local is already a registered user/)).toBeVisible();

  const row = admin.getByRole("row").filter({ hasText: email });
  await row.getByRole("button", { name: `Revoke the invitation for ${email}` }).click();
  await expect(admin.getByText("Invitation revoked.")).toBeVisible();
  await expect(row).toHaveCount(0);
});

test("a room the admin makes non-bookable leaves the booking form", async ({ as, seed }) => {
  const student = await as("student");
  const choose = async () => {
    await student.goto("/bookings/");
    await student.getByLabel("Faculty").selectOption({ label: "Facultatea A (E2E)" });
    const room = student.getByLabel("Room", { exact: true });
    await expect(room.getByRole("option", { name: /A102/ })).toBeAttached();
    return room.getByRole("option", { name: /A103/ });
  };
  await expect(await choose()).toHaveCount(1);

  const admin = await as("admin");
  await admin.goto("/admin/");
  await admin.getByRole("tab", { name: "Rooms" }).click();
  await admin.getByRole("button", { name: "Edit room A103" }).click();
  await admin.getByLabel("Students can request this room").uncheck();
  await admin.getByRole("button", { name: "Save" }).click();
  await expect(admin.getByText("Room saved.")).toBeVisible();

  await expect(await choose()).toHaveCount(0);
  expect(query(`SELECT is_bookable FROM classrooms WHERE id = '${seed.rooms.A103}'`)).toEqual([
    "f",
  ]);
});
