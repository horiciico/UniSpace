/* Choosing a timetable on the page. */
import type { Page } from "@playwright/test";

const LISTS = { "By group": "Group", "By professor": "Professor", "By room": "Room" } as const;
const SOURCES = { "By group": "/api/groups", "By professor": "/api/professors", "By room": "/api/classrooms" } as const;

export async function chooseTimetable(
  page: Page,
  tab: keyof typeof LISTS,
  value: string,
  faculty = "Facultatea A (E2E)",
): Promise<void> {
  await page.getByRole("tab", { name: tab }).click();
  const faculties = page.getByRole("combobox", { name: "Faculty", exact: true });
  // The name can only be matched once its list has arrived.
  const listed = page.waitForResponse((answer) => answer.url().includes(SOURCES[tab]));
  await faculties.selectOption({ label: faculty });
  await (await listed).finished();
  await page.getByRole("combobox", { name: LISTS[tab], exact: true }).fill(value);
}
