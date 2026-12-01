import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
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

// The bump preview (js/bump-preview.js, mock DS-unispace-bump-preview): the shared panel, and its
// use in the Move Activity and Schedule Exam dialogs, the booking form and the admin approval.
const NOW = new Date(2026, 10, 20, 10, 0);

const slot = (room, start = "09:40", end = "11:10") => ({
  room_id: room,
  room_name: room,
  date: "2026-11-23",
  start_time: start,
  end_time: end,
});
const MOVE = {
  kind: "activity",
  id: "m1",
  title: "Colocviu",
  level: 4,
  from: slot("C1"),
  to: slot("C4", "13:00", "14:30"),
};
const CANCEL = {
  kind: "booking",
  id: "c1",
  title: "Repetitie cor",
  level: 1,
  from: slot("C1"),
};
const PLAN = {
  resolvable: true,
  blocking_reason: null,
  moves: [MOVE],
  cancellations: [CANCEL],
  plan_token: "t1",
};
const NEW_PLAN = { ...PLAN, moves: [], plan_token: "t2" };
const EMPTY = { ...PLAN, moves: [], cancellations: [] };
const blocked = (reason) => ({
  resolvable: false,
  blocking_reason: reason,
  moves: [],
  cancellations: [],
  plan_token: "t0",
});

const $ = (id) => document.getElementById(id);
const change = (element) =>
  element.dispatchEvent(new Event("change", { bubbles: true }));
const panel = (id) => $(id).querySelector(".bump-preview");
const action = (id, name) => $(id).querySelector(`[data-action="${name}"]`);
const bodyOf = (call) => JSON.parse(call[1].body);
const posts = (fetch, path) =>
  fetch.mock.calls.filter(
    (c) => c[1]?.method === "POST" && c[0].split("?")[0] === path,
  );

async function base(page) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  mountPage(page);
  await loadI18n("en");
  window.UniSpaceI18n.setLanguage("en");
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

describe("bump-preview.js: the panel", () => {
  async function box() {
    await base("pages/shared/bookings.html");
    const container = document.createElement("div");
    container.id = "box";
    document.body.appendChild(container);
    return window.UniSpaceBumpPreview.create(container);
  }
  const options = (extra) => ({
    mode: "move",
    onConfirm: vi.fn(),
    onBack: vi.fn(),
    ...extra,
  });

  it("lists every move with its new slot and every cancellation, and confirms with the token", async () => {
    const view = await box();
    const onConfirm = vi.fn();

    view.show(PLAN, options({ onConfirm }));

    expect(panel("box").querySelector("h3").textContent).toBe(
      "What changes if you confirm",
    );
    for (const part of [
      "Moving (1)",
      "Colocviu",
      "Exam",
      "Now: C1 · Mon 23 Nov · 09:40–11:10",
      "Moves to: C4 · Mon 23 Nov · 13:00–14:30",
      "Cancelled (1)",
      "Repetitie cor",
      "Will be cancelled",
      "No other suitable room or time is available.",
    ]) {
      expect(panel("box").textContent).toContain(part);
    }
    expect(view.isOpen()).toBe(true);

    action("box", "confirm").click();
    action("box", "confirm").click();

    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(onConfirm).toHaveBeenCalledWith("t1");
  });

  it.each([
    ["move", "Confirm and move"],
    ["exam", "Confirm and schedule"],
    ["book", "Confirm and book"],
    ["approve", "Approve and move"],
    ["request", "Send request"],
  ])("names the confirm button for %s", async (mode, label) => {
    const view = await box();

    view.show(PLAN, options({ mode }));

    expect(action("box", "confirm").textContent).toBe(label);
  });

  it("tells an organization that nothing moves until an admin approves", async () => {
    const view = await box();

    view.show(PLAN, options({ mode: "request" }));

    expect(panel("box").textContent).toContain(
      "What would change if the request is approved",
    );
    expect(panel("box").textContent).toContain("The request stays pending.");
  });

  it.each([
    ["2h cutoff", "starts in less than 2 hours"],
    ["occupied by equal or higher priority", "equal or higher priority"],
    ["professor or group busy", "already has another activity"],
    [
      "unresolvable EXAM/FACULTY_EVENT/STUDENT_ORG",
      "has no other room or time",
    ],
  ])("explains %s and cannot be confirmed", async (reason, words) => {
    const view = await box();
    const onBack = vi.fn();

    view.show(blocked(reason), options({ onBack }));

    expect(panel("box").textContent).toContain("This slot cannot be used");
    expect(panel("box").textContent).toContain(words);
    expect(panel("box").textContent).not.toContain(reason);
    expect(action("box", "confirm").disabled).toBe(true);
    expect(action("box", "back").textContent).toBe("Choose something else");

    action("box", "back").click();

    expect(onBack).toHaveBeenCalled();
    expect(view.isOpen()).toBe(false);
    expect($("box").textContent).toBe("");
  });

  it("shows no reason line for one it does not know", async () => {
    const view = await box();

    view.show(blocked(null), options());

    expect($("box").querySelector(".notice--error")).toBeNull();
    expect(action("box", "confirm").disabled).toBe(true);
  });

  it("says when the plan changed, and redraws in the other language", async () => {
    const view = await box();
    view.redraw(); // nothing open: nothing drawn
    expect($("box").textContent).toBe("");

    view.show(PLAN, options({ changed: true }));
    expect($("box").querySelector('[role="alert"]').textContent).toContain(
      "The plan changed in the meantime.",
    );

    window.UniSpaceI18n.setLanguage("ro");
    view.redraw();

    expect($("box").textContent).toContain("Ce se schimbă dacă confirmi");
    expect($("box").textContent).toContain("Se mută (1)");
    expect($("box").textContent).toContain("Planul s-a schimbat între timp.");
  });

  it("shows a loading and a failed state", async () => {
    const view = await box();

    view.loading();
    expect($("box").textContent).toBe("Checking what has to move…");
    view.failed();
    expect($("box").textContent).toBe(
      "Could not work out what has to move. Try again.",
    );
    window.UniSpaceI18n.setLanguage("ro");
    view.redraw();
    expect($("box").textContent).toBe(
      "Nu am putut calcula ce trebuie mutat. Încearcă din nou.",
    );
    view.clear();
    expect($("box").textContent).toBe("");
  });
});

// --- Move Activity ------------------------------------------------------------------------------

const room = (id, faculty = "f1") => ({
  id,
  name: id,
  capacity: 30,
  faculty_id: faculty,
  faculty_name: faculty,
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
const MOVE_PATH = "/api/professors/me/activities/a1/move";

// A route whose preview and commit answer differently.
const trigger = (preview, commit) => (url) =>
  queryOf(url).dry_run ? preview() : commit();

async function moveSetup({
  free = [],
  taken = [room("T1", "f2")],
  route,
} = {}) {
  await base("pages/student/timetable.html");
  const dialog = $("mv-dialog");
  dialog.close = vi.fn(() => dialog.removeAttribute("open"));
  await loadScript("js/move.js");
  const fetch = stubFetch({
    "/api/professors/me/movable-activities": () =>
      response({ linked: true, activities: [ACTIVITY] }),
    "/api/professors/me/availability": () =>
      response({
        modules: [
          {
            start_time: "09:40",
            end_time: "11:10",
            available: true,
            conflict_reason: null,
            free_classrooms: free,
            bumpable_classrooms: taken,
          },
        ],
      }),
    [MOVE_PATH]:
      route ??
      trigger(
        () => response(PLAN),
        () => response({ id: "n1" }),
      ),
  });
  const moved = vi.fn();
  window.UniSpaceMove.open(moved);
  await flush();
  $("mv-next-1").click();
  $("mv-new").value = "2026-11-24";
  $("mv-next-2").click();
  await flush();
  document.querySelector(".mv-module").click();
  $("mv-next-3").click();
  await flush();
  return { fetch, moved };
}

const pickRoom = async (id) => {
  $("mv-room").value = id;
  change($("mv-room"));
  await flush();
};
const groupsOf = (id) =>
  [...$(id).querySelectorAll("optgroup")].map((g) => [
    g.label,
    [...g.children].map((o) => o.value),
  ]);

describe("move.js: bumping a lower priority", () => {
  it("lists free rooms first and the taken ones apart, and previews only a taken one", async () => {
    const { fetch } = await moveSetup({ free: [room("F1")] });

    expect(groupsOf("mv-room")).toEqual([
      ["Free rooms", ["F1"]],
      ["Taken by a lower priority", ["T1"]],
    ]);
    expect(posts(fetch, MOVE_PATH)).toHaveLength(0);
    expect($("mv-taken-note").hidden).toBe(true);
    expect($("mv-submit").hidden).toBe(false);

    await pickRoom("T1");

    const [call] = posts(fetch, MOVE_PATH);
    expect(queryOf(call[0])).toEqual({ dry_run: "true" });
    expect(bodyOf(call).new_classroom_id).toBe("T1");
    expect($("mv-taken-note").hidden).toBe(false);
    expect($("mv-submit").hidden).toBe(true);
    expect(panel("mv-bump").textContent).toContain("Moves to: C4");

    await pickRoom("F1");

    expect($("mv-bump").textContent).toBe("");
    expect($("mv-submit").hidden).toBe(false);
  });

  it("offers a faculty that only has a taken room, and filters by it", async () => {
    await moveSetup({ free: [room("F1")] });

    expect([...$("mv-faculty").options].map((o) => o.value)).toEqual([
      "",
      "f1",
      "f2",
    ]);
    $("mv-faculty").value = "f2";
    change($("mv-faculty"));
    await flush();

    expect(groupsOf("mv-room")).toEqual([
      ["Taken by a lower priority", ["T1"]],
    ]);
    expect(panel("mv-bump")).not.toBeNull();
  });

  it("confirms with the preview's token, then closes and reloads", async () => {
    const { fetch, moved } = await moveSetup();

    action("mv-bump", "confirm").click();
    await flush();

    const [, commit] = posts(fetch, MOVE_PATH);
    expect(commit[0]).toBe(MOVE_PATH);
    expect(bodyOf(commit)).toMatchObject({
      allow_bump: true,
      plan_token: "t1",
    });
    expect(moved).toHaveBeenCalled();
    expect($("mv-dialog").close).toHaveBeenCalled();
  });

  it("shows the new plan when it changed, and a failure that has no plan", async () => {
    const answers = [
      response({ detail: "changed", plan: NEW_PLAN }, 409),
      response({ detail: "Room busy." }, 400),
    ];
    await moveSetup({
      route: trigger(
        () => response(PLAN),
        () => answers.shift(),
      ),
    });

    action("mv-bump", "confirm").click();
    await flush();

    expect(panel("mv-bump").textContent).toContain("The plan changed");
    expect(panel("mv-bump").textContent).not.toContain("Moving");

    action("mv-bump", "confirm").click();
    await flush();

    expect($("mv-error-text").textContent).toContain("Room busy.");
    expect($("mv-bump").textContent).toBe("");
    expect($("mv-submit").hidden).toBe(false);
  });

  it("can be left and asked again", async () => {
    const { fetch } = await moveSetup();

    action("mv-bump", "back").click();
    expect($("mv-submit").hidden).toBe(false);
    expect(posts(fetch, MOVE_PATH)).toHaveLength(1);

    $("mv-submit").click();
    await flush();

    expect(posts(fetch, MOVE_PATH)).toHaveLength(2);
    expect(panel("mv-bump")).not.toBeNull();
    $("mv-back-4").click();
    expect($("mv-bump").textContent).toBe("");
  });

  it("moves without the flag when nothing has to move any more", async () => {
    const { fetch } = await moveSetup({
      route: trigger(
        () => response(EMPTY),
        () => response({ id: "n1" }),
      ),
    });

    expect($("mv-bump").textContent).toBe("");
    expect($("mv-submit").hidden).toBe(false);

    $("mv-submit").click();
    await flush();
    await flush();

    const last = posts(fetch, MOVE_PATH).at(-1);
    expect(last[0]).toBe(MOVE_PATH);
    expect(bodyOf(last).allow_bump).toBeUndefined();
  });

  it("says when the preview fails", async () => {
    await moveSetup({ route: () => response({ detail: "boom" }, 500) });

    expect($("mv-bump").textContent).toBe(
      "Could not work out what has to move. Try again.",
    );
    expect($("mv-submit").hidden).toBe(false);
  });

  it("ignores a preview that arrives after another room was chosen", async () => {
    const slow = deferred();
    const failing = deferred();
    const answers = [slow.promise, failing.promise];
    await moveSetup({ free: [room("F1")], route: () => answers.shift() });

    await pickRoom("T1");
    await pickRoom("F1");
    slow.resolve(response(PLAN));
    await flush();
    expect($("mv-bump").textContent).toBe("");

    await pickRoom("T1");
    await pickRoom("F1");
    failing.resolve(response({}, 500));
    await flush();
    expect($("mv-bump").textContent).toBe("");
  });

  it("shows the plan when a free room turned out to be taken", async () => {
    await moveSetup({
      free: [room("F1")],
      taken: [],
      route: () => response({ detail: "x", plan: blocked("2h cutoff") }, 409),
    });

    $("mv-submit").click();
    await flush();

    expect(panel("mv-bump").textContent).toContain("less than 2 hours");
    expect(action("mv-bump", "confirm").disabled).toBe(true);
    expect($("mv-error").hidden).toBe(true);
  });
});

// --- Schedule Exam ------------------------------------------------------------------------------

const CHECK = "/api/professors/me/availability/interval";
const EXAMS = "/api/professors/me/exams";

async function examSetup({ free = [], taken = [room("T1")], route } = {}) {
  await base("pages/student/timetable.html");
  await loadScript("js/exam.js");
  const fetch = stubFetch({
    "/api/professors/me/subjects": () =>
      response({
        linked: true,
        subjects: [{ name: "Retele", groups: [{ id: "g1", name: "3C" }] }],
      }),
    [CHECK]: () =>
      response({
        available: true,
        exam_session: true,
        conflict_reason: null,
        free_classrooms: free,
        bumpable_classrooms: taken,
      }),
    [EXAMS]:
      route ??
      trigger(
        () => response(PLAN),
        () => response({ id: "e1" }, 201),
      ),
  });
  const done = vi.fn();
  window.UniSpaceExam.open(done);
  await flush();
  const group = $("ex-groups").querySelector("input");
  group.checked = true;
  change(group);
  $("ex-date").value = "2026-12-08";
  change($("ex-date"));
  await flush();
  return { fetch, done };
}

const submitExam = async () => {
  $("ex-form").dispatchEvent(new Event("submit", { cancelable: true }));
  await flush();
};
const pickExamRoom = async (id) => {
  $("ex-room").value = id;
  change($("ex-room"));
  await flush();
};

describe("exam.js: bumping a lower priority", () => {
  it("previews a taken room, and confirms with the token", async () => {
    const { fetch, done } = await examSetup();

    expect(groupsOf("ex-room")).toEqual([
      ["Taken by a lower priority", ["T1"]],
    ]);
    expect($("ex-taken-note").hidden).toBe(false);
    expect($("ex-submit").hidden).toBe(true);
    expect(action("ex-bump", "confirm").textContent).toBe(
      "Confirm and schedule",
    );
    await submitExam(); // the form does nothing more while the preview is open
    expect(posts(fetch, EXAMS)).toHaveLength(1);

    action("ex-bump", "confirm").click();
    await flush();

    expect(bodyOf(posts(fetch, EXAMS)[1])).toMatchObject({
      classroom_id: "T1",
      allow_bump: true,
      plan_token: "t1",
    });
    expect(done).toHaveBeenCalled();
  });

  it("drops the preview when a free room is chosen or a field changes", async () => {
    await examSetup({ free: [room("F1")] });
    expect(groupsOf("ex-room")[0]).toEqual(["Free rooms", ["F1"]]);
    expect($("ex-bump").textContent).toBe("");

    await pickExamRoom("T1");
    expect(panel("ex-bump")).not.toBeNull();

    await pickExamRoom("F1");
    expect($("ex-bump").textContent).toBe("");
    expect($("ex-submit").hidden).toBe(false);

    await pickExamRoom("T1");
    $("ex-groups").querySelector("input").click();
    await flush();
    expect($("ex-bump").textContent).toBe("");
    expect($("ex-taken-note").hidden).toBe(true);
  });

  it("shows the new plan when it changed, and a failure that has no plan", async () => {
    const answers = [
      response({ detail: "changed", plan: NEW_PLAN }, 409),
      response(null, 500),
    ];
    await examSetup({
      route: trigger(
        () => response(PLAN),
        () => answers.shift(),
      ),
    });

    action("ex-bump", "confirm").click();
    await flush();
    expect(panel("ex-bump").textContent).toContain("The plan changed");

    action("ex-bump", "confirm").click();
    await flush();
    expect($("ex-error-text").textContent).toBe("The exam was not scheduled.");
    expect($("ex-bump").textContent).toBe("");
    expect($("ex-submit").hidden).toBe(false);
  });

  it("asks again after going back, and handles an empty or failed preview", async () => {
    const answers = [response(PLAN), response(EMPTY), response({}, 500)];
    await examSetup({ route: () => answers.shift() });

    action("ex-bump", "back").click();
    await submitExam();
    expect($("ex-bump").textContent).toBe("");

    await submitExam();
    expect($("ex-bump").textContent).toContain("Could not work out");
  });

  it("ignores a preview that arrives after another room was chosen", async () => {
    const slow = deferred();
    const failing = deferred();
    const answers = [slow.promise, failing.promise];
    await examSetup({ free: [room("F1")], route: () => answers.shift() });

    for (const [pending, status] of [
      [slow, 200],
      [failing, 500],
    ]) {
      await pickExamRoom("T1");
      await pickExamRoom("F1");
      pending.resolve(response(PLAN, status));
      await flush();
      expect($("ex-bump").textContent).toBe("");
    }
  });

  it("shows the plan when a free room turned out to be taken", async () => {
    await examSetup({
      free: [room("F1")],
      taken: [],
      route: () => response({ detail: "x", plan: PLAN }, 409),
    });

    await submitExam();

    expect(panel("ex-bump").textContent).toContain("Moving (1)");
    expect($("ex-error").hidden).toBe(true);
  });
});

// --- the booking form ---------------------------------------------------------------------------

const ADMIN = { id: "u", email: "a@x", name: "A", role: "ADMIN" };
const ORG = { ...ADMIN, role: "STUDENT_ORG" };

async function bookingSetup(user, route) {
  await base("pages/shared/bookings.html");
  window.UniSpaceAuth = { ready: Promise.resolve(user) };
  await loadScript("js/modules.js");
  await loadScript("js/bookings.js");
  const fetch = stubFetch({
    "/api/faculties": () => response([]),
    "/api/classrooms": () =>
      response([{ id: "r1", name: "Sala 1", is_bookable: true }]),
    "/api/academic-periods": () => response([]),
    "/api/bookings/my": () => response([]),
    "/api/bookings": route,
  });
  await loadScript("js/pages/bookings.js");
  await flush();
  await flush();
  $("bk-faculty").value = "campus";
  change($("bk-faculty"));
  await flush();
  $("bk-room").value = "r1";
  $("bk-title").value = "Open day";
  return { fetch };
}

const sendBooking = async () => {
  $("bk-form").dispatchEvent(new Event("submit", { cancelable: true }));
  await flush();
  await flush();
};
const needsConfirm = () => response({ detail: "x", plan: PLAN }, 409);

describe("pages/bookings.js: bumping", () => {
  it.each([
    [ADMIN, "Confirm and book", "bookings.sentApproved"],
    [ORG, "Send request", "bookings.sentPending"],
  ])("previews for %o and sends the token", async (user, label, doneKey) => {
    const answers = [needsConfirm(), response({ id: "b1" }, 201)];
    const { fetch } = await bookingSetup(user, () => answers.shift());

    await sendBooking();

    expect(action("bk-bump", "confirm").textContent).toBe(label);
    expect($("bk-send").hidden).toBe(true);
    expect($("bk-form-status").hidden).toBe(true);
    await sendBooking(); // the form does nothing more while the preview is open
    expect(posts(fetch, "/api/bookings")).toHaveLength(1);
    window.UniSpaceI18n.setLanguage("ro");
    await flush();
    expect(panel("bk-bump").textContent).toContain("Se mută (1)");
    window.UniSpaceI18n.setLanguage("en");
    await flush();

    action("bk-bump", "confirm").click();
    await flush();
    await flush();

    expect(bodyOf(posts(fetch, "/api/bookings")[1])).toMatchObject({
      title: "Open day",
      allow_bump: true,
      plan_token: "t1",
    });
    expect($("bk-bump").textContent).toBe("");
    expect($("bk-send").hidden).toBe(false);
    expect($("bk-form-status").textContent).toBe(
      window.UniSpaceI18n.t(doneKey),
    );
  });

  it("drops the preview on Back, on a change of the form, and on a failure", async () => {
    const answers = [
      needsConfirm(),
      needsConfirm(),
      needsConfirm(),
      response({ detail: "changed", plan: NEW_PLAN }, 409),
      response(null, 500),
    ];
    await bookingSetup(ADMIN, () => answers.shift());

    await sendBooking();
    action("bk-bump", "back").click();
    expect($("bk-send").hidden).toBe(false);

    await sendBooking();
    $("bk-title").dispatchEvent(new Event("input", { bubbles: true }));
    expect($("bk-bump").textContent).toBe("");
    expect($("bk-send").hidden).toBe(false);

    await sendBooking();
    action("bk-bump", "confirm").click();
    await flush();
    expect(panel("bk-bump").textContent).toContain("The plan changed");

    action("bk-bump", "confirm").click();
    await flush();
    await flush();
    expect($("bk-bump").textContent).toBe("");
    expect($("bk-form-status").hidden).toBe(false);
  });
});

// --- the admin's approval -----------------------------------------------------------------------

const REQUEST = {
  id: "b1",
  title: "Fair",
  room_name: "C1",
  faculty_name: null,
  specific_date: "2026-12-14",
  start_time: "13:00",
  end_time: "14:30",
  created_at: "2026-11-19T10:00:00",
  requester: { name: "Club", email: "c@x", role: "STUDENT_ORG" },
};
const DECIDE = "/api/admin/bookings/b1/decision";

async function adminSetup(route) {
  await base("pages/admin/index.html");
  const fetch = stubFetch({
    "/api/admin/bookings/pending": () => response([REQUEST]),
    [DECIDE]: route,
  });
  await loadScript("js/pages/admin-bookings.js");
  await flush();
  await flush();
  return { fetch };
}

const accept = async () => {
  document.querySelector("#bk-admin-queue .btn-primary").click();
  await flush();
};
const previewRows = () => document.querySelectorAll("tr.bump-row");
const inPreview = (name) =>
  document.querySelector(`tr.bump-row [data-action="${name}"]`);

describe("pages/admin-bookings.js: approving with a bump", () => {
  it("opens the preview under the request and approves with the token", async () => {
    const answers = [needsConfirm(), response({ id: "b1" })];
    const { fetch } = await adminSetup(() => answers.shift());

    await accept();

    expect(previewRows()).toHaveLength(1);
    expect(previewRows()[0].textContent).toContain("Approve and move");
    window.UniSpaceI18n.setLanguage("ro");
    await flush();
    expect(previewRows()).toHaveLength(1);
    expect(previewRows()[0].textContent).toContain("Aprobă și mută");

    inPreview("confirm").click();
    await flush();

    expect(bodyOf(posts(fetch, DECIDE)[1])).toEqual({
      decision: "approve",
      allow_bump: true,
      plan_token: "t1",
    });
    expect(previewRows()).toHaveLength(0);
    expect(document.querySelector("tr.request")).toBeNull();
  });

  it("closes on Back, shows a changed plan, and reports another failure", async () => {
    const answers = [
      needsConfirm(),
      needsConfirm(),
      response({ detail: "changed", plan: NEW_PLAN }, 409),
      response(null, 500),
    ];
    await adminSetup(() => answers.shift());

    await accept();
    inPreview("back").click();
    expect(previewRows()).toHaveLength(0);

    await accept();
    inPreview("confirm").click();
    await flush();
    expect(previewRows()).toHaveLength(1);
    expect(previewRows()[0].textContent).toContain("The plan changed");

    inPreview("confirm").click();
    await flush();
    expect(previewRows()).toHaveLength(0);
    expect($("bk-admin-status").hidden).toBe(false);
  });

  it("closes the preview when the request is being rejected instead", async () => {
    await adminSetup(needsConfirm);

    await accept();
    [...document.querySelectorAll("tr.request button")][1].click();

    expect(previewRows()).toHaveLength(0);
    expect(document.querySelector("tr.decide")).not.toBeNull();
  });
});
