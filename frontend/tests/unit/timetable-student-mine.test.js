import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  deferred,
  flush,
  loadI18n,
  loadScript,
  mountPage,
  queryOf,
  response,
  stubFetch,
} from "../helpers.js";

// "My schedule" for a student: the week of the group saved on their account, with no filters.
// Wednesday 25 November 2026, week of 23 Nov.
const NOW = new Date(2026, 10, 25, 10, 0);

const STUDENT = {
  id: "u2",
  email: "s@ulbsibiu.ro",
  name: "S",
  role: "STUDENT",
  faculty_id: "f1",
  study_formation_id: "g1",
};
const FACULTIES = [{ id: "f1", code: "dre", name: "Facultatea de Drept" }];
const ITEM = {
  id: "i1",
  title: "Algebra",
  activity_type: "COURSE",
  priority: 5,
  day_of_week: 3,
  date: "2026-11-25",
  start_time: "08:00",
  end_time: "09:30",
  parity: "ALL",
  room_id: "r1",
  room_name: "A1",
  professor: "Prof",
  groups: ["EFS_AN1"],
  is_recurring: true,
};
const EXAM = {
  ...ITEM,
  id: "i2",
  title: "Exam Algebra",
  activity_type: "EXAM",
  is_recurring: false,
  date: "2026-11-27",
  day_of_week: 5,
};
const WEEK = {
  week_start: "2026-11-23",
  week_end: "2026-11-29",
  week_number: 9,
  parity: "ODD",
  entity_type: "group",
  entity_label: "EFS_AN1",
  items: [ITEM, EXAM],
};

const $ = (id) => document.getElementById(id);

async function setup({
  search = "",
  user = STUDENT,
  routes = {},
  language = "en",
} = {}) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  window.history.replaceState(
    null,
    "",
    `/timetable${search ? "?" + search : ""}`,
  );
  mountPage("pages/student/timetable.html");
  await loadI18n(language);
  await loadScript("js/modules.js");
  await loadScript("js/api.js");
  await loadScript("js/grid.js");
  await loadScript("js/bookings.js");
  window.UniSpaceAuth = { ready: Promise.resolve(user) };
  const fetch = stubFetch({
    "/api/faculties": () => response(FACULTIES),
    "/api/groups": () => response([]),
    "/api/schedule": () => response(WEEK),
    "/api/announcements": () => response([]),
    ...routes,
  });
  await loadScript("js/pages/timetable.js");
  await flush();
  await flush();
  await flush();
  return fetch;
}

const scheduleCalls = (fetch) =>
  fetch.mock.calls
    .filter(([url]) => url.startsWith("/api/schedule"))
    .map(([url]) => queryOf(url));

const openTab = async () => {
  $("tt-tab-mine").click();
  await flush();
  await flush();
};

describe("timetable.js: My schedule for a student", () => {
  beforeEach(() => {
    vi.resetModules();
    delete window.UniSpaceMove;
  });

  it("shows the tab to a student", async () => {
    await setup();

    expect($("tt-tab-mine").hidden).toBe(false);
  });

  it("shows the week of the saved group, with no filters and no move buttons", async () => {
    const fetch = await setup();

    await openTab();

    expect(scheduleCalls(fetch)).toEqual([
      { date: "2026-11-23", faculty_id: "f1", group_id: "g1" },
    ]);
    expect($("tt-tab-mine").getAttribute("aria-selected")).toBe("true");
    expect($("tt-filter-faculty").hidden).toBe(true);
    expect($("tt-filter-entity").hidden).toBe(true);
    expect($("tt-move-bar").hidden).toBe(true);
    expect($("tt-body").hidden).toBe(false);
    expect($("tt-grid").textContent).toContain("Algebra");
    expect($("tt-no-group").hidden).toBe(true);
    expect($("tt-unlinked").hidden).toBe(true);
    expect(new URLSearchParams(window.location.search).get("mode")).toBe(
      "mine",
    );
  });

  it("says whose timetable it is", async () => {
    await setup();

    await openTab();

    expect($("tt-mine-line").hidden).toBe(false);
    expect($("tt-mine-line").textContent).toBe(
      "Showing group EFS_AN1 · Facultatea de Drept",
    );
  });

  it("leaves out the faculty when its name is not known", async () => {
    await setup({ routes: { "/api/faculties": () => response([]) } });

    await openTab();

    expect($("tt-mine-line").textContent).toBe("Showing group EFS_AN1");
  });

  it("is written in Romanian when the language is Romanian", async () => {
    await setup({ language: "ro" });

    await openTab();

    expect($("tt-mine-line").textContent).toBe(
      "Se afișează grupa EFS_AN1 · Facultatea de Drept",
    );
  });

  it("opens straight away when the link asks for it", async () => {
    const fetch = await setup({ search: "mode=mine" });

    expect(scheduleCalls(fetch)).toHaveLength(1);
    expect($("tt-tab-mine").getAttribute("aria-selected")).toBe("true");
    expect($("tt-body").hidden).toBe(false);
  });

  it("follows the week arrows and asks for the new week", async () => {
    const fetch = await setup();
    await openTab();

    $("tt-next").click();
    await flush();
    await flush();

    expect(scheduleCalls(fetch).at(-1)).toEqual({
      date: "2026-11-30",
      faculty_id: "f1",
      group_id: "g1",
    });
  });

  it("asks for the announcements of the group", async () => {
    const fetch = await setup();

    await openTab();

    const asked = fetch.mock.calls
      .filter(([url]) => url.startsWith("/api/announcements"))
      .map(([url]) => queryOf(url));
    expect(asked.at(-1)).toEqual({
      date_from: "2026-11-23",
      date_to: "2026-11-29",
      group_id: "g1",
    });
  });

  it("does not offer to cancel an exam, which only the professor can do", async () => {
    await setup();
    await openTab();

    const block = Array.from(
      $("tt-grid").querySelectorAll("[data-item-id], .tt-block"),
    ).find((element) => element.textContent.includes("Exam Algebra"));
    block.click();

    expect($("tt-dialog").querySelector("#tt-d-cancel-exam").hidden).toBe(true);
  });

  it("tells a student with no saved group to choose one in Profile, and asks for nothing", async () => {
    const fetch = await setup({
      user: { ...STUDENT, faculty_id: null, study_formation_id: null },
    });

    await openTab();

    expect($("tt-no-group").hidden).toBe(false);
    expect($("tt-no-group").querySelector("a").getAttribute("href")).toBe(
      "/profile",
    );
    expect($("tt-body").hidden).toBe(true);
    expect($("tt-mine-line").hidden).toBe(true);
    expect(scheduleCalls(fetch)).toEqual([]);
  });

  it("asks for the group without a faculty when only the group is saved", async () => {
    const fetch = await setup({ user: { ...STUDENT, faculty_id: null } });

    await openTab();

    expect(scheduleCalls(fetch)).toEqual([
      { date: "2026-11-23", group_id: "g1" },
    ]);
  });

  it("says there are no classes for a week with none", async () => {
    await setup({
      routes: { "/api/schedule": () => response({ ...WEEK, items: [] }) },
    });

    await openTab();

    expect($("tt-status").textContent).not.toBe("");
    expect($("tt-body").hidden).toBe(false);
    expect($("tt-mine-line").hidden).toBe(false);
  });

  it("says so when the timetable cannot be loaded", async () => {
    await setup({ routes: { "/api/schedule": () => response({}, 500) } });

    await openTab();

    expect($("tt-status").textContent).toContain(
      "Could not load the timetable",
    );
    expect($("tt-body").hidden).toBe(true);
    expect($("tt-mine-line").hidden).toBe(true);
  });

  it("ignores an answer that arrives after another tab was chosen", async () => {
    const slow = deferred();
    await setup({ routes: { "/api/schedule": () => slow.promise } });
    $("tt-tab-mine").click();
    await flush();
    document.querySelector('[data-mode="room"]').click();
    await flush();
    slow.resolve(response(WEEK));
    await flush();

    expect($("tt-body").hidden).toBe(true);
    expect($("tt-mine-line").hidden).toBe(true);
  });

  it("ignores a failure that arrives after another tab was chosen", async () => {
    const slow = deferred();
    await setup({ routes: { "/api/schedule": () => slow.promise } });
    $("tt-tab-mine").click();
    await flush();
    document.querySelector('[data-mode="room"]').click();
    await flush();
    slow.resolve(response({}, 500));
    await flush();

    expect($("tt-status").className).not.toContain("notice--error");
  });

  it("hides what belongs to the tab when another tab is chosen", async () => {
    await setup({
      user: { ...STUDENT, faculty_id: null, study_formation_id: null },
    });
    await openTab();

    document.querySelector('[data-mode="group"]').click();
    await flush();

    expect($("tt-no-group").hidden).toBe(true);
    expect($("tt-mine-line").hidden).toBe(true);
    expect($("tt-filter-faculty").hidden).toBe(false);
  });
});

describe("timetable.js: who has the My schedule tab", () => {
  beforeEach(() => {
    vi.resetModules();
    delete window.UniSpaceMove;
  });

  it.each([
    ["an admin", { ...STUDENT, role: "ADMIN" }],
    ["a student organization", { ...STUDENT, role: "STUDENT_ORG" }],
  ])("keeps the tab hidden from %s", async (_, user) => {
    const fetch = await setup({ user, search: "mode=mine" });

    expect($("tt-tab-mine").hidden).toBe(true);
    expect(scheduleCalls(fetch)).toEqual([]);
    expect(new URLSearchParams(window.location.search).get("mode")).toBe(
      "group",
    );
  });
});
