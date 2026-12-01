import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  flush,
  loadI18n,
  loadScript,
  mountPage,
  response,
  stubFetch,
} from "../helpers.js";

// The server's refusals and busy reasons in the selected language, in the Move Activity and
// Schedule Exam dialogs.
const $ = (id) => document.getElementById(id);
const change = (element) =>
  element.dispatchEvent(new Event("change", { bubbles: true }));
const PAST = [{ code: "newDatePast", params: {} }];
const BUSY = [
  {
    code: "professorBusy",
    params: { name: "Retele", start: "08:00", end: "09:30" },
  },
  { code: "groupBusy", params: { group: "332CA", name: "Retele" } },
];

async function base() {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(2026, 10, 20, 10, 0));
  mountPage("pages/student/timetable.html");
  await loadI18n("ro");
  window.UniSpaceI18n.setLanguage("ro");
  window.UniSpaceI18n.apply(document.body);
  window.UniSpaceUI = { toast: vi.fn() };
  await loadScript("js/api.js");
  await loadScript("js/bump-preview.js");
}

beforeEach(() => vi.resetModules());
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("i18n: reasons from the server", () => {
  it("translates every reason, and keeps the server's text when it cannot", async () => {
    await base();
    const i18n = window.UniSpaceI18n;

    expect(i18n.reasons(BUSY, "english")).toBe(
      "Profesorul este ocupat: Retele 08:00-09:30. Grupa 332CA este ocupată: Retele.",
    );
    expect(i18n.reasons(undefined, "english")).toBe("english");
    expect(i18n.reasons([], "english")).toBe("english");
    expect(i18n.reasons([{ code: "unknownCode" }], "english")).toBe("english");
    i18n.setLanguage("en");
    expect(i18n.reasons(PAST, "x")).toBe("The new date is in the past.");
  });
});

const ACTIVITY = {
  id: "a1",
  title: "Algebra",
  activity_type: "COURSE",
  day_of_week: 1,
  start_time: "08:00",
  end_time: "09:30",
  room_name: "A1",
  is_recurring: true,
  specific_date: null,
  group_ids: ["g1"],
  groups: ["332CA"],
};
const ROOM = { id: "r1", name: "A2", capacity: 30, faculty_id: "f" };

async function moveDialog(modules) {
  await base();
  $("mv-dialog").close = vi.fn();
  await loadScript("js/move.js");
  stubFetch({
    "/api/professors/me/movable-activities": () =>
      response({ linked: true, activities: [ACTIVITY] }),
    "/api/professors/me/availability": () => response({ modules }),
    "/api/professors/me/activities/a1/move": () =>
      response({ detail: "The new date is in the past.", reasons: PAST }, 400),
  });
  window.UniSpaceMove.open(vi.fn());
  await flush();
  $("mv-next-1").click();
  $("mv-new").value = "2026-11-24";
  $("mv-next-2").click();
  await flush();
}

const MODULE = {
  start_time: "09:40",
  end_time: "11:10",
  available: true,
  conflict_reason: null,
  conflict_reasons: [],
  free_classrooms: [ROOM],
};

describe("move.js in Romanian", () => {
  it("shows a busy module's reason and a refusal translated", async () => {
    await moveDialog([
      MODULE,
      {
        ...MODULE,
        start_time: "11:20",
        available: false,
        conflict_reason: "Professor busy: Retele 08:00-09:30.",
        conflict_reasons: [BUSY[0]],
      },
    ]);
    expect($("mv-dialog").textContent).toContain(
      "Profesorul este ocupat: Retele 08:00-09:30.",
    );

    document.querySelector(".mv-module").click();
    $("mv-next-3").click();
    $("mv-submit").click();
    await flush();

    expect($("mv-error-text").textContent).toContain(
      "Data nouă este în trecut.",
    );
    expect($("mv-error-text").textContent).not.toContain("past");
  });

  it("says no room can be used when there is none", async () => {
    await moveDialog([{ ...MODULE, free_classrooms: [] }]);
    document.querySelector(".mv-module").click();
    $("mv-next-3").click();

    expect($("mv-noroom").textContent).toBe(
      "Nicio sală nu poate fi folosită în acest interval.",
    );
  });
});

async function examDialog(answer) {
  await base();
  await loadScript("js/exam.js");
  stubFetch({
    "/api/professors/me/subjects": () =>
      response({
        linked: true,
        subjects: [{ name: "Retele", groups: [{ id: "g1", name: "3C" }] }],
      }),
    "/api/professors/me/availability/interval": () => response(answer),
    "/api/professors/me/exams": () =>
      response({ detail: "The exam date is in the past.", reasons: PAST }, 400),
  });
  window.UniSpaceExam.open(vi.fn());
  await flush();
  const group = $("ex-groups").querySelector("input");
  group.checked = true;
  change(group);
  $("ex-date").value = "2026-12-08";
  change($("ex-date"));
  await flush();
}

const CHECK = {
  available: true,
  exam_session: true,
  conflict_reason: null,
  free_classrooms: [ROOM],
};

describe("exam.js in Romanian", () => {
  it("labels the room field without calling every room free", async () => {
    await examDialog(CHECK);

    const label = $("ex-room").closest("label").textContent;
    expect(label).toContain("Sală");
    expect(label).not.toContain("liberă");
  });

  it("shows the busy reasons and a refusal translated", async () => {
    await examDialog({
      ...CHECK,
      available: false,
      conflict_reason: "Professor busy: Retele 08:00-09:30.",
      conflict_reasons: BUSY,
    });
    expect($("ex-dialog").textContent).toContain("Grupa 332CA este ocupată");

    vi.resetModules();
  });

  it("translates a refused save", async () => {
    await examDialog(CHECK);
    $("ex-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();

    expect($("ex-error-text").textContent).toContain(
      "Data nouă este în trecut.",
    );
  });

  it("says no room can be used when there is none", async () => {
    await examDialog({ ...CHECK, free_classrooms: [] });

    expect($("ex-dialog").textContent).toContain(
      "Nicio sală nu poate fi folosită în acest interval.",
    );
  });
});
