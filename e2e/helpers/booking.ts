/* The booking form of the Bookings page. */
import type { Page } from "@playwright/test";

export interface Request {
  /** The room's id. */
  room: string;
  date: string;
  title: string;
  /** The first and last module, counted from 0. */
  from?: number;
  to?: number;
}

/** Opens the Bookings page and fills the form for a room of Faculty A. Does not submit. */
export async function fillBooking(page: Page, request: Request): Promise<void> {
  await page.goto("/bookings/");
  await page.getByLabel("Faculty").selectOption({ label: "Facultatea A (E2E)" });
  await page.getByLabel("Room", { exact: true }).selectOption(request.room);
  await page.getByLabel("Date", { exact: true }).fill(request.date);
  await page.getByLabel("From module").selectOption(String(request.from ?? 0));
  await page.getByLabel("To module").selectOption(String(request.to ?? request.from ?? 0));
  await page.getByLabel("Title or reason").fill(request.title);
}
