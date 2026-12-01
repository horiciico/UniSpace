/* The free rooms search with its booking link (C-005), and the RO | EN switch. */
import { fillBooking } from "../helpers/booking";
import { expect, test } from "../helpers/test";

test("the free rooms match the timetable and lead to a filled-in booking", async ({
  as,
  seed,
}) => {
  const student = await as("student");
  await student.goto("/rooms/free");
  await student.getByRole("tab", { name: "Custom interval" }).click();
  // Monday of next week, first module: the A1 class is in A101.
  await student.getByLabel("Date", { exact: true }).fill(seed.weeks.next);
  await student.getByRole("combobox", { name: "From", exact: true }).selectOption("0");
  await student.getByRole("combobox", { name: "Until", exact: true }).selectOption("0");
  await student.getByLabel("Faculty").selectOption(seed.faculties.fa);

  const room = (name: string) => student.getByRole("heading", { name, exact: true });
  await expect(room("A102")).toBeVisible();
  await expect(room("A103")).toBeVisible();
  await expect(room("A101")).toHaveCount(0);
  await expect(room("fara sala")).toHaveCount(0);

  await student.getByLabel("Minimum capacity").fill("80");
  await student.getByLabel("Minimum capacity").press("Tab");
  await expect(room("A102")).toHaveCount(0);

  await student.getByRole("link", { name: "Book room A103" }).click();
  await expect(student).toHaveURL(/\/bookings/);
  await expect(student.getByLabel("Room", { exact: true })).toHaveValue(seed.rooms.A103);
  await expect(student.getByLabel("Date", { exact: true })).toHaveValue(seed.weeks.next);
  await expect(student.getByLabel("From module")).toHaveValue("0");
});

test("the interface switches to Romanian, including a server refusal", async ({ as, seed }) => {
  const student = await as("student");
  await fillBooking(student, { room: seed.rooms.A101, date: seed.weeks.next, title: "Seara" });
  await student.getByRole("button", { name: "Request to book" }).click();
  await expect(student.getByRole("alert")).toContainText("The room is taken at that time.");

  await student.getByRole("button", { name: "RO", exact: true }).click();

  await expect(student.getByRole("heading", { level: 1 })).toHaveText("Cereri de sală");
  await expect(student.getByRole("alert")).toContainText("Sala este ocupată în acest interval.");
  await expect(student.getByRole("button", { name: "Trimite solicitarea" })).toBeVisible();
});
