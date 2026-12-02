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

// The notice above the grid: the announcements dated in the shown week (C-014, D-041).
// Monday 23 November 2026 at 10:00.
const NOW = new Date(2026, 10, 23, 10, 0);

const FACULTIES = [{ id: "f1", code: "dre", name: "Facultatea de Drept" }];
const GROUPS = [{ id: "g1", name: "EFS_AN1", faculty_id: "f1" }];
const CLASSROOMS = [
  {
    id: "r1",
    name: "Sala 107",
    faculty_id: "f1",
    capacity: 30,
    is_bookable: true,
    is_field_verified: true,
  },
];
const SCHEDULE = {
  week_start: "2026-11-23",
  week_end: "2026-11-29",
  week_number: 9,
  parity: "ODD",
  entity_type: "group",
  entity_label: "EFS_AN1",
  items: [],
};
const MINE = {
  linked: true,
  professor_id: "p1",
  week_start: "2026-11-23",
  week_end: "2026-11-29",
  faculties: [],
  activities: [],
};
const NOTICE = {
  id: "a1",
  kind: "cancelled",
  title: "Seminar cancelled",
  message: "x",
  subject_name: "Databases",
  groups: ["EFS_AN1", "EFS_AN2"],
  event_date: "2026-11-26",
  is_automatic: false,
};
const NO_DATE = { ...NOTICE, id: "a2", kind: "moved", title: "Moved" };

const $ = (id) => document.getElementById(id);

async function setup({ url, announcements, language = "en" }) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  window.history.replaceState(null, "", url);
  mountPage("pages/student/timetable.html");
  await loadI18n(language);
  await loadScript("js/modules.js");
  await loadScript("js/api.js");
  await loadScript("js/grid.js");
  window.UniSpaceAuth = {
    ready: Promise.resolve({ id: "u", role: "PROFESSOR" }),
  };
  const fetch = stubFetch({
    "/api/faculties": () => response(FACULTIES),
    "/api/groups": () => response(GROUPS),
    "/api/classrooms": () => response(CLASSROOMS),
    "/api/schedule": () => response(SCHEDULE),
    "/api/professors/me/timetable": () => response(MINE),
    "/api/announcements": announcements,
  });
  await loadScript("js/pages/timetable.js");
  await flush();
  await flush();
  await flush();
  return fetch;
}

const asked = (fetch) =>
  fetch.mock.calls
    .filter(([url]) => url.startsWith("/api/announcements"))
    .map(([url]) => queryOf(url));

const GROUP_URL = "/timetable?mode=group&faculty_id=f1&id=g1&date=2026-11-23";

describe("timetable.js: announcements of the week", () => {
  beforeEach(() => {
    vi.resetModules();
    delete window.UniSpaceMove;
  });

  it("lists the announcements dated in the shown week of a group", async () => {
    const fetch = await setup({
      url: GROUP_URL,
      announcements: () => response([NOTICE]),
    });

    expect(asked(fetch)).toEqual([
      { date_from: "2026-11-23", date_to: "2026-11-29", group_id: "g1" },
    ]);
    expect($("tt-notices").hidden).toBe(false);
    const row = $("tt-notices-list").children[0];
    expect(row.querySelector(".pill").textContent).toBe("Cancelled");
    expect(row.querySelector("strong").textContent).toBe("Seminar cancelled");
    expect(row.querySelector(".muted").textContent).toBe(
      "Thu 26 Nov · EFS_AN1, EFS_AN2",
    );
    expect($("tt-notices").querySelector("a").getAttribute("href")).toBe(
      "/announcements",
    );
  });

  it("shows the kind in Romanian", async () => {
    await setup({
      url: GROUP_URL,
      language: "ro",
      announcements: () => response([NOTICE]),
    });

    expect($("tt-notices-list").querySelector(".pill").textContent).toBe(
      "Anulat",
    );
  });

  it("asks for the professor's own week without a group", async () => {
    const fetch = await setup({
      url: "/timetable?mode=mine&date=2026-11-23",
      announcements: () => response([NOTICE, NO_DATE]),
    });

    expect(asked(fetch)).toEqual([
      { date_from: "2026-11-23", date_to: "2026-11-29" },
    ]);
    expect($("tt-notices-list").children).toHaveLength(2);
  });

  it("asks for nothing in the room view", async () => {
    const fetch = await setup({
      url: "/timetable?mode=room&faculty_id=f1&id=r1&date=2026-11-23",
      announcements: () => response([NOTICE]),
    });

    expect(asked(fetch)).toEqual([]);
    expect($("tt-notices").hidden).toBe(true);
  });

  it("stays hidden when there are none", async () => {
    await setup({ url: GROUP_URL, announcements: () => response([]) });

    expect($("tt-notices").hidden).toBe(true);
  });

  it("stays hidden when they cannot be loaded", async () => {
    await setup({ url: GROUP_URL, announcements: () => response({}, 500) });

    expect($("tt-notices").hidden).toBe(true);
  });

  it("hides the notice while another week loads and ignores a late answer", async () => {
    const slow = deferred();
    let call = 0;
    const fetch = await setup({
      url: GROUP_URL,
      announcements: () => {
        call += 1;
        if (call === 1) return response([NOTICE]);
        if (call === 2) return slow.promise;
        return response([]);
      },
    });
    expect($("tt-notices").hidden).toBe(false);

    $("tt-next").click();
    await flush();
    expect($("tt-notices").hidden).toBe(true);
    $("tt-next").click();
    await flush();
    slow.resolve(response([NOTICE]));
    await flush();

    expect($("tt-notices").hidden).toBe(true);
    expect(asked(fetch)).toHaveLength(3);
  });
});
