import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  deferred,
  flush,
  loadI18n,
  loadScript,
  mountPage,
  response,
  stubFetch,
} from "../helpers.js";

// Cancelling an approved booking (Bookings page) and a professor's exam ("Orarul meu"), each with
// a confirm step (mock DS-unispace-cancel).
const NOW = new Date(2026, 10, 25, 10, 0); // Wednesday 25 Nov 2026

const $ = (id) => document.getElementById(id);
const callsWith = (fetch, method) =>
  fetch.mock.calls.filter((call) => call[1]?.method === method);

beforeEach(() => vi.resetModules());
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

async function base(page) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  mountPage(page);
  await loadI18n("en");
  window.UniSpaceI18n.setLanguage("en");
  window.UniSpaceI18n.apply(document.body);
  window.UniSpaceUI = { toast: vi.fn() };
  await loadScript("js/modules.js");
  await loadScript("js/api.js");
  await loadScript("js/bookings.js");
}

// --- bookings -----------------------------------------------------------------------------------

const booking = (id, status, date, start = "09:40") => ({
  id,
  title: id,
  room_name: "C1",
  faculty_name: null,
  specific_date: date,
  start_time: start,
  end_time: "23:00",
  status,
});
const MINE = [
  booking("future", "approved", "2026-12-14"),
  booking("started", "approved", "2026-11-25", "08:00"),
  booking("past", "approved", "2026-11-01"),
  booking("waiting", "pending", "2026-12-14"),
];

async function bookingsPage(cancel = () => response({ status: "cancelled" })) {
  await base("pages/shared/bookings.html");
  window.UniSpaceAuth = {
    ready: Promise.resolve({ id: "u", role: "STUDENT" }),
  };
  const fetch = stubFetch({
    "/api/faculties": () => response([]),
    "/api/classrooms": () => response([]),
    "/api/academic-periods": () => response([]),
    "/api/bookings/my": () => response(MINE),
    "/api/bookings/future": cancel,
    "/api/bookings/waiting": cancel,
  });
  await loadScript("js/pages/bookings.js");
  await flush();
  await flush();
  return { fetch };
}

const row = (title) =>
  [...document.querySelectorAll("#bk-list > li")].find(
    (li) => li.querySelector("strong").textContent === title,
  );
const button = (title, label) =>
  [...row(title).querySelectorAll("button")].find(
    (b) => b.textContent === label,
  );

describe("bookings page: cancelling an approved booking", () => {
  it("offers it only before the booking starts, and corrects the hint", async () => {
    await bookingsPage();

    expect(button("future", "Cancel")).toBeDefined();
    expect(row("started").querySelector("button")).toBeNull();
    expect(row("past").querySelector("button")).toBeNull();
    expect(document.body.textContent).toContain(
      "You can cancel pending requests and approved bookings that have not started.",
    );
  });

  it("asks first, and keeping it changes nothing", async () => {
    const { fetch } = await bookingsPage();

    button("future", "Cancel").click();

    expect(row("future").querySelector('[role="alert"]').textContent).toBe(
      "Cancel this booking? This cannot be undone.",
    );
    expect(callsWith(fetch, "DELETE")).toHaveLength(0);
    window.UniSpaceI18n.setLanguage("ro");
    await flush();
    await flush();
    await flush();
    expect(row("future").textContent).toContain("Anulezi această rezervare?");

    button("future", "Păstrează").click();

    expect(row("future").querySelector('[role="alert"]')).toBeNull();
    expect(button("future", "Anulează")).toBeDefined();
  });

  it("cancels once confirmed, with both buttons disabled meanwhile", async () => {
    const slow = deferred();
    const { fetch } = await bookingsPage(() => slow.promise);
    button("future", "Cancel").click();

    button("future", "Cancel the booking").click();

    expect(
      [...row("future").querySelectorAll("button")].every((b) => b.disabled),
    ).toBe(true);
    slow.resolve(response({ status: "cancelled" }));
    await flush();
    await flush();
    expect(callsWith(fetch, "DELETE")).toHaveLength(1);
    expect($("bk-mine-status").textContent).toBe("");
    expect(window.UniSpaceUI.toast).toHaveBeenCalledWith(
      "The booking was cancelled.",
    );
    expect(row("future").querySelector('[role="alert"]')).toBeNull();
  });

  it.each([
    [409, "This booking can no longer be cancelled."],
    [500, "Something went wrong"],
  ])("says why when the answer is %i", async (status, words) => {
    await bookingsPage(() => response({ detail: "x" }, status));
    button("future", "Cancel").click();

    button("future", "Cancel the booking").click();
    await flush();
    await flush();

    expect($("bk-mine-status").textContent).toContain(words);
    expect(row("future").querySelector('[role="alert"]')).toBeNull();
  });

  it("still cancels a pending request at once", async () => {
    const { fetch } = await bookingsPage();

    button("waiting", "Cancel").click();
    await flush();

    expect(callsWith(fetch, "DELETE")).toHaveLength(1);
  });
});

// --- exams --------------------------------------------------------------------------------------

const EXAM = {
  id: "e1",
  title: "Networks",
  activity_type: "EXAM",
  priority: 4,
  day_of_week: 5,
  date: "2026-11-27",
  start_time: "09:00",
  end_time: "11:00",
  parity: "ALL",
  room_id: "r1",
  room_name: "C1",
  professor: "Prof",
  groups: ["332CA"],
  is_recurring: false,
};

async function timetablePage({
  item = EXAM,
  search = "mode=mine",
  cancel = () => response({ id: "e1", status: "CANCELLED" }),
} = {}) {
  window.history.replaceState(null, "", `/timetable?${search}`);
  await base("pages/student/timetable.html");
  await loadScript("js/grid.js");
  window.UniSpaceAuth = {
    ready: Promise.resolve({ id: "u", role: "PROFESSOR" }),
  };
  const dialog = $("tt-dialog");
  dialog.close = vi.fn(() => dialog.removeAttribute("open"));
  const fetch = stubFetch({
    "/api/faculties": () => response([]),
    "/api/academic-periods": () => response([]),
    "/api/professors/me/timetable": () =>
      response({ linked: true, activities: [item], faculties: [] }),
    "/api/professors/me/exams/e1/cancel": cancel,
  });
  await loadScript("js/pages/timetable.js");
  await flush();
  await flush();
  await flush();
  document.querySelector(".tt-block").click();
  return { fetch };
}

const mineCalls = (fetch) =>
  fetch.mock.calls.filter(([url]) => url.includes("/me/timetable")).length;

describe("timetable page: cancelling an exam", () => {
  it.each([
    ["a class", { ...EXAM, activity_type: "COURSE", is_recurring: true }],
    ["a started exam", { ...EXAM, date: "2026-11-25", start_time: "09:00" }],
  ])("is not offered for %s", async (_, item) => {
    await timetablePage({ item });

    expect($("tt-d-cancel-exam").hidden).toBe(true);
  });

  it("asks first, and keeping it goes back to the details", async () => {
    const { fetch } = await timetablePage();
    expect($("tt-d-cancel-exam").hidden).toBe(false);

    $("tt-d-cancel-exam").click();

    expect($("tt-d-info").hidden).toBe(true);
    expect($("tt-d-ask").textContent).toBe(
      "Cancel this exam? The students of its groups get an email. This cannot be undone.",
    );
    expect(callsWith(fetch, "POST")).toHaveLength(0);

    $("tt-d-keep").click();

    expect($("tt-d-info").hidden).toBe(false);
    expect($("tt-d-cancel").hidden).toBe(true);
  });

  it("cancels, closes, says so and reloads", async () => {
    const slow = deferred();
    const { fetch } = await timetablePage({ cancel: () => slow.promise });
    const before = mineCalls(fetch);
    $("tt-d-cancel-exam").click();

    $("tt-d-confirm").click();

    expect($("tt-d-confirm").disabled && $("tt-d-keep").disabled).toBe(true);
    slow.resolve(response({ id: "e1", status: "CANCELLED" }));
    await flush();
    await flush();
    expect(callsWith(fetch, "POST")).toHaveLength(1);
    expect($("tt-dialog").close).toHaveBeenCalled();
    expect(window.UniSpaceUI.toast).toHaveBeenCalledWith(
      "The exam was cancelled.",
    );
    expect(mineCalls(fetch)).toBe(before + 1);
  });

  it("shows the server's reason, and starts clean the next time", async () => {
    await timetablePage({
      cancel: () =>
        response(
          { detail: "x", reasons: [{ code: "examStarted", params: {} }] },
          409,
        ),
    });
    $("tt-d-cancel-exam").click();

    $("tt-d-confirm").click();
    await flush();

    expect($("tt-d-ask").textContent).toBe(
      "The exam was not cancelled. Only an exam that has not started yet can be cancelled.",
    );
    expect($("tt-d-ask").className).toBe("notice notice--error");
    expect($("tt-d-confirm").hidden).toBe(true);
    expect($("tt-d-keep").textContent).toBe("Close");

    $("tt-d-keep").click();
    expect($("tt-dialog").close).toHaveBeenCalled();
    document.querySelector(".tt-block").click();
    expect($("tt-d-info").hidden).toBe(false);
    expect($("tt-d-cancel").hidden).toBe(true);
  });

  it("says only that it failed when there is no reason, and ignores a late answer", async () => {
    const answers = [response(null, 500)];
    const slow = deferred();
    await timetablePage({ cancel: () => answers.shift() ?? slow.promise });
    $("tt-d-cancel-exam").click();
    $("tt-d-confirm").click();
    await flush();
    expect($("tt-d-ask").textContent).toBe("The exam was not cancelled.");

    document.querySelector(".tt-block").click();
    $("tt-d-cancel-exam").click();
    $("tt-d-confirm").click();
    document.querySelector(".tt-block").click(); // reopened before the answer
    slow.resolve(response({ detail: "late" }, 409));
    await flush();

    expect($("tt-d-info").hidden).toBe(false);
    expect($("tt-d-cancel").hidden).toBe(true);
  });
});
