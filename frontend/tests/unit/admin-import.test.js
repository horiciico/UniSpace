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

// Admin: the Data import tab (D-032, D-033, C-012).
const URL_IMPORT = "/api/admin/data-import";
const URL_CONFLICTS = `${URL_IMPORT}/conflicts`;
const URL_ACCEPT = `${URL_CONFLICTS}/accept`;
const side = (title, extra = {}) => ({
  kind: "imported",
  title,
  professor: null,
  groups: [],
  faculty: "ing",
  room: "B110",
  start: "08:00",
  end: "09:30",
  ...extra,
});
const conflict = (fingerprint, extra = {}) => ({
  fingerprint,
  types: ["room"],
  date: null,
  weekday: 1,
  start: "08:00",
  end: "09:30",
  parity: "ALL",
  shared: { room: "B110", professor: null, groups: [] },
  faculties: ["ing"],
  first: side("Algebra"),
  second: side("Physics"),
  ...extra,
});
const CONFLICTS = [
  conflict("a", {
    parity: "EVEN",
    first: side("<b>Algebra</b>", {
      professor: "Ana",
      groups: ["221/1", "221/2"],
    }),
  }),
  conflict("b", {
    types: ["professor", "group"],
    weekday: 2,
    parity: "ODD",
    shared: { room: null, professor: "Pop", groups: ["332/1"] },
    faculties: ["dre", "ing"],
    first: side("Civil", { kind: "added", faculty: "dre" }),
    second: side("Exam", { kind: "exam", faculty: null }),
  }),
  conflict("c", {
    date: "2026-12-07",
    faculties: ["fse"],
    first: side("Club", { kind: "booking", faculty: null }),
  }),
];
const IDLE = {
  status: "idle",
  step: null,
  started_at: null,
  finished_at: null,
  result: null,
};
const RUNNING = { ...IDLE, status: "running", step: "schedules" };
const RESULT = {
  schedule: {
    inserted: 2,
    updated: 1,
    unchanged: 5,
    restored: 1,
    cancelled: 3,
    kept_edited: 4,
    unread_entries: 6,
    replaced: 2,
    not_stored: 9,
  },
  professors: { stored: 7, created: 1, updated: 2, unchanged: 4 },
  held: [],
  items: [],
  errors: [],
  review: [],
  missing_groups: [],
  skipped_professors: [],
  failed_professors: [],
  professor_warnings: [],
  email_changes: [],
  missing_professors: [],
  problems: [
    { faculty: "ing", kind: "download" },
    { faculty: null, kind: "professors_save" },
  ],
  conflicts: 3,
};
const DONE = {
  ...IDLE,
  status: "done",
  finished_at: "2026-11-27T10:00:00+00:00",
  source: "panel",
  completed: ["dre", "fse"],
  result: RESULT,
};

const $ = (id) => document.getElementById(id);
const texts = (id) => [...$(id).children].map((node) => node.textContent);

let net; // the fetch stub of the current test
const isPost = () => net.mock.calls.at(-1)[1]?.method === "POST";

async function setup(routes = {}, language = "en") {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  mountPage("pages/admin/index.html");
  await loadI18n(language);
  window.UniSpaceI18n.setLanguage(language);
  window.UniSpaceI18n.apply(document.body);
  await loadScript("js/api.js");
  net = stubFetch({
    "/api/admin/bookings/pending": () => response([]),
    "/api/admin/bookings": () =>
      response({ items: [], total: 0, limit: 15, offset: 0 }),
    [URL_IMPORT]: () => response(IDLE),
    [URL_CONFLICTS]: () => response({ items: CONFLICTS, accepted: 12 }),
    ...routes,
  });
  await loadScript("js/pages/admin-history.js");
  await loadScript("js/pages/admin-import.js");
  return { fetch: net };
}

// A GET route that answers each state in turn and then repeats the last one.
function inTurn(...answers) {
  let index = 0;
  return () => {
    if (isPost()) return response(RUNNING, 202);
    const answer = answers[Math.min(index, answers.length - 1)];
    index += 1;
    return typeof answer === "function" ? answer() : response(answer);
  };
}

async function open() {
  $("tab-import").click();
  await flush();
}

const posts = (fetch) =>
  fetch.mock.calls.filter((call) => call[1] && call[1].method === "POST");

async function tick() {
  await vi.advanceTimersByTimeAsync(3000);
  await flush();
}

describe("admin data import", () => {
  beforeEach(() => vi.resetModules());
  afterEach(() => vi.useRealTimers());

  it("asks nothing until the tab is opened, then shows the idle panel", async () => {
    const { fetch } = await setup();
    const asked = () =>
      fetch.mock.calls.filter((call) => call[0] === URL_IMPORT).length;
    expect(asked()).toBe(0);

    await open();

    expect(asked()).toBe(1);
    expect($("panel-import").hidden).toBe(false);
    expect($("panel-pending").hidden).toBe(true);
    expect($("imp-start").disabled).toBe(false);
    expect($("imp-status").hidden).toBe(true);
    expect($("imp-result").hidden).toBe(true);
  });

  it("starts a run, follows its steps and shows the result", async () => {
    const { fetch } = await setup({
      [URL_IMPORT]: inTurn(
        IDLE,
        RUNNING,
        { ...RUNNING, step: "professors" },
        DONE,
      ),
    });
    await open();

    $("imp-start").click();
    await flush();

    expect(posts(fetch)).toHaveLength(1);
    expect($("imp-start").disabled).toBe(true);
    expect($("imp-status").textContent).toBe(
      "Import running: downloading the schedules.",
    );
    await tick();
    expect($("imp-status").textContent).toBe(
      "Import running: importing the professors.",
    );
    await tick();
    expect($("imp-status").textContent).toContain("Import finished");
    expect($("imp-start").disabled).toBe(false);
    expect($("imp-result").hidden).toBe(false);
  });

  it("lists the counts and the problems as text", async () => {
    await setup({ [URL_IMPORT]: () => response(DONE) });

    await open();

    expect(texts("imp-counts")).toEqual([
      "Classes added: 2 · updated: 1 · unchanged: 5",
      "Classes cancelled: 3 · replaced by another class: 2 · returned: 1",
      "Classes kept as edited here: 4",
      "Professors added: 1 · updated: 2 · unchanged: 4",
    ]);
    expect(texts("imp-problems")).toEqual([
      "ing: the schedule was not downloaded; its classes were left as they were.",
      "Some professors could not be saved.",
    ]);
  });

  it("lists the conflicts as text, with when, what and both sides", async () => {
    await setup({ [URL_IMPORT]: () => response(DONE) });

    await open();

    expect($("imp-conflicts-count").textContent).toBe(
      "To resolve: 3 · accepted: 12",
    );
    const rows = [...$("imp-conflicts").querySelectorAll("tr")].map((row) =>
      [...row.children].slice(1, 5).map((cell) => cell.textContent),
    );
    expect(rows).toEqual([
      [
        "Mon 08:00–09:30, even weeks",
        "room B110",
        "<b>Algebra</b> · Ana · 221/1, 221/2 · B110, 08:00–09:30 (ing, imported)",
        "Physics · B110, 08:00–09:30 (ing, imported)",
      ],
      [
        "Tue 08:00–09:30, odd weeks",
        "professor Pop; group 332/1",
        "Civil · B110, 08:00–09:30 (dre, added here)",
        "Exam · B110, 08:00–09:30 (exam)",
      ],
      [
        "2026-12-07 08:00–09:30",
        "room B110",
        "Approved booking: Club · B110, 08:00–09:30",
        "Physics · B110, 08:00–09:30 (ing, imported)",
      ],
    ]);
    expect($("imp-conflicts").querySelector("b")).toBeNull();
    expect($("imp-no-conflicts").hidden).toBe(true);
  });

  it.each([
    ["a failed run", { ...IDLE, status: "failed", step: "timetable" }],
    ["a run that is going", RUNNING],
  ])("keeps the waiting conflicts in view during %s", async (_, state) => {
    await setup({ [URL_IMPORT]: () => response(state) });

    await open();

    expect($("imp-result").hidden).toBe(true);
    expect($("imp-conflicts-block").hidden).toBe(false);
    expect($("imp-conflicts").querySelectorAll("tr")).toHaveLength(3);
  });

  it("keeps the list when a new run starts and fails", async () => {
    await setup({
      [URL_IMPORT]: inTurn(DONE, RUNNING, {
        ...IDLE,
        status: "failed",
        step: "professors",
      }),
    });
    await open();

    $("imp-start").click();
    await flush();
    expect($("imp-conflicts-block").hidden).toBe(false);
    await tick();

    expect($("imp-status").className).toContain("notice--error");
    expect($("imp-conflicts-block").hidden).toBe(false);
    expect($("imp-conflicts").querySelectorAll("tr")).toHaveLength(3);
  });

  it("still says what was accepted when nothing waits after a failed run", async () => {
    await setup({
      [URL_IMPORT]: () => response({ ...IDLE, status: "failed" }),
      [URL_CONFLICTS]: () => response({ items: [], accepted: 2 }),
    });

    await open();

    expect($("imp-conflicts-block").hidden).toBe(false);
    expect($("imp-no-conflicts").hidden).toBe(false);
  });

  it("shows no conflict section before any run", async () => {
    await setup();

    await open();

    expect($("imp-conflicts-block").hidden).toBe(true);
  });

  it("says when there is no problem and no conflict", async () => {
    await setup({
      [URL_IMPORT]: () =>
        response({ ...DONE, result: { ...RESULT, problems: [] } }),
      [URL_CONFLICTS]: () => response({ items: [], accepted: 0 }),
    });

    await open();

    expect($("imp-problems-block").hidden).toBe(true);
    expect($("imp-conflicts-body").hidden).toBe(true);
    expect($("imp-no-conflicts").hidden).toBe(false);
  });

  const shown = () =>
    [...$("imp-conflicts").querySelectorAll("tr")].map(
      (row) => row.children[3].textContent,
    ).length;
  const choose = (id, value) => {
    $(id).value = value;
    $(id).dispatchEvent(new Event("change"));
  };
  const accepted = (fetch) => JSON.parse(posts(fetch)[0][1].body).fingerprints;
  const done = (routes = {}) => ({
    [URL_IMPORT]: () => response(DONE),
    [URL_ACCEPT]: () => response({ items: [CONFLICTS[2]], accepted: 14 }),
    ...routes,
  });

  it("filters by type and by faculty and keeps both when the language changes", async () => {
    await setup(done());
    await open();

    expect(
      [...$("imp-conflict-faculty").options].map((option) => option.value),
    ).toEqual(["", "dre", "fse", "ing"]);
    choose("imp-conflict-type", "group");
    expect(shown()).toBe(1);
    choose("imp-conflict-faculty", "fse");
    expect(shown()).toBe(0);
    choose("imp-conflict-type", "");
    expect(shown()).toBe(1);

    window.UniSpaceI18n.setLanguage("ro");
    await flush();

    expect($("imp-conflict-faculty").value).toBe("fse");
    expect(shown()).toBe(1);
    expect($("imp-select-all-label").textContent).toBe(
      "Selectează toate cele afișate (1)",
    );
  });

  it("accepts one conflict", async () => {
    const { fetch } = await setup(done());
    await open();

    $("imp-conflicts").querySelector("button").click();
    await flush();

    expect(posts(fetch)[0][0]).toBe(URL_ACCEPT);
    expect(accepted(fetch)).toEqual(["a"]);
    expect(shown()).toBe(1);
    expect($("imp-conflicts-count").textContent).toBe(
      "To resolve: 1 · accepted: 14",
    );
  });

  it("accepts the selected ones that are shown", async () => {
    const { fetch } = await setup(done());
    await open();
    expect($("imp-accept-selected").disabled).toBe(true);
    const boxes = () => [...$("imp-conflicts").querySelectorAll("input")];

    boxes()[2].click(); // fse: hidden by the filter below, so not accepted
    choose("imp-conflict-faculty", "ing");
    expect($("imp-accept-selected").disabled).toBe(true);
    $("imp-select-all").click();
    expect(boxes().every((box) => box.checked)).toBe(true);
    boxes()[1].click();
    expect($("imp-select-all").checked).toBe(false);
    boxes()[1].click();
    expect($("imp-select-all").checked).toBe(true);
    $("imp-select-all").click();
    expect($("imp-accept-selected").disabled).toBe(true);
    $("imp-select-all").click();
    $("imp-accept-selected").click();
    await flush();

    expect(accepted(fetch)).toEqual(["a", "b"]);
  });

  describe("the conflicts pager", () => {
    // n conflicts f1..fn; the faculty alternates so a filter keeps half of them.
    const many = (n) =>
      Array.from({ length: n }, (_, index) =>
        conflict(`f${index + 1}`, { faculties: [index % 2 ? "dre" : "ing"] }),
      );
    const withConflicts = (n, routes = {}) =>
      done({
        [URL_CONFLICTS]: () => response({ items: many(n), accepted: 0 }),
        ...routes,
      });
    const rows = () => $("imp-conflicts").children.length;
    const range = () => $("imp-range").textContent;
    const firstBox = () =>
      $("imp-conflicts").querySelector("input").getAttribute("aria-label");
    const go = async (id) => {
      $(id).click();
      await flush();
    };

    it("shows 15 at a time and moves with Next and Previous", async () => {
      await setup(withConflicts(40));
      await open();

      expect(rows()).toBe(15);
      expect(range()).toBe("1–15 of 40");
      expect($("imp-pager").hidden).toBe(false);
      expect($("imp-prev").disabled).toBe(true);
      expect($("imp-next").disabled).toBe(false);

      await go("imp-next");
      expect(rows()).toBe(15);
      expect(range()).toBe("16–30 of 40");
      expect(firstBox()).toBe("Select conflict 16");
      expect($("imp-prev").disabled).toBe(false);

      await go("imp-next");
      expect(rows()).toBe(10);
      expect(range()).toBe("31–40 of 40");
      expect($("imp-next").disabled).toBe(true);

      await go("imp-prev");
      expect(range()).toBe("16–30 of 40");
    });

    it("names the range in the language of the page", async () => {
      await setup(withConflicts(40));
      await open();

      window.UniSpaceI18n.setLanguage("ro");
      await flush();

      expect(range()).toBe("1–15 din 40");
      expect($("imp-next").textContent).toBe("Următor");
    });

    it("goes back to the first page when a filter changes", async () => {
      await setup(withConflicts(40));
      await open();
      await go("imp-next");

      choose("imp-conflict-faculty", "dre");

      expect(range()).toBe("1–15 of 20");
      expect(rows()).toBe(15);
    });

    it("hides the pager when nothing is left to resolve", async () => {
      await setup(
        withConflicts(1, {
          [URL_ACCEPT]: () => response({ items: [], accepted: 1 }),
        }),
      );
      await open();
      expect(range()).toBe("1–1 of 1");
      expect($("imp-next").disabled).toBe(true);

      $("imp-conflicts").querySelector("button").click();
      await flush();

      expect($("imp-pager").hidden).toBe(true);
    });

    it("steps back a page when the last page empties", async () => {
      await setup(
        withConflicts(16, {
          [URL_ACCEPT]: () => response({ items: many(15), accepted: 1 }),
        }),
      );
      await open();
      await go("imp-next");
      expect(range()).toBe("16–16 of 16");

      $("imp-conflicts").querySelector("button").click();
      await flush();

      expect(range()).toBe("1–15 of 15");
      expect(rows()).toBe(15);
    });

    it("ticks only the page it shows, and keeps ticks when the page changes", async () => {
      const { fetch } = await setup(withConflicts(40));
      await open();
      const boxes = () => [...$("imp-conflicts").querySelectorAll("input")];
      const ticked = () => boxes().filter((box) => box.checked).length;

      $("imp-select-all").click();
      expect(ticked()).toBe(15);
      expect($("imp-select-all-label").textContent).toBe(
        "Select all shown (15)",
      );

      await go("imp-next");
      expect(ticked()).toBe(0);
      expect($("imp-select-all").checked).toBe(false);
      boxes()[0].click();
      expect(ticked()).toBe(1);

      await go("imp-prev");
      expect(ticked()).toBe(15);
      expect($("imp-select-all").checked).toBe(true);

      $("imp-accept-selected").click();
      await flush();
      expect(accepted(fetch)).toHaveLength(16);
    });
  });

  it("says when accepting or reading the conflicts fails", async () => {
    await setup(done({ [URL_ACCEPT]: () => response({}, 500) }));
    await open();

    $("imp-conflicts").querySelector("button").click();
    await flush();

    expect($("imp-conflicts-error").textContent).toBe(
      "The acceptance could not be saved. Try again.",
    );
    expect(shown()).toBe(3);
    expect($("imp-conflicts").querySelector("button").disabled).toBe(false);
  });

  it("says when the conflicts cannot be read", async () => {
    await setup(done({ [URL_CONFLICTS]: () => response({}, 500) }));

    await open();

    expect($("imp-conflicts-error").textContent).toBe(
      "Could not read the conflicts.",
    );
    expect($("imp-conflicts-body").hidden).toBe(true);
    expect($("imp-no-conflicts").hidden).toBe(true);
  });

  it.each([
    ["answer", () => response({ items: [], accepted: 0 })],
    ["failure", () => response({}, 500)],
  ])(
    "ignores a late %s from an older read of the conflicts",
    async (_, late) => {
      const slow = deferred();
      let reads = 0;
      await setup(
        done({
          [URL_CONFLICTS]: () => {
            reads += 1;
            return reads === 1
              ? slow.promise
              : response({ items: CONFLICTS, accepted: 12 });
          },
        }),
      );
      await open();
      await open();

      slow.resolve(late());
      await flush();

      expect(shown()).toBe(3);
      expect($("imp-conflicts-error").hidden).toBe(true);
    },
  );

  it("shows a run that has not reached its first step", async () => {
    await setup({
      [URL_IMPORT]: () => response({ ...RUNNING, step: null }),
    });

    await open();

    expect($("imp-status").textContent).toBe(
      "Import running: connecting to the source.",
    );
  });

  it("says where a run failed", async () => {
    await setup({
      [URL_IMPORT]: () =>
        response({ ...IDLE, status: "failed", step: "timetable" }),
    });

    await open();

    expect($("imp-status").textContent).toBe(
      "The import failed while saving the timetable. Nothing was deleted. Try again.",
    );
    expect($("imp-status").className).toContain("notice--error");
    expect($("imp-start").disabled).toBe(false);
  });

  it("says when a run failed before its first step", async () => {
    await setup({
      [URL_IMPORT]: () => response({ ...IDLE, status: "failed" }),
    });

    await open();

    expect($("imp-status").textContent).toContain("connecting to the source");
  });

  it("follows a run that is already going when the start is refused", async () => {
    let started = false;
    await setup({
      [URL_IMPORT]: () => {
        if (isPost()) {
          started = true;
          return response({ detail: "An import is already running." }, 409);
        }
        return response(started ? RUNNING : IDLE);
      },
    });
    await open();

    $("imp-start").click();
    await flush();

    expect($("imp-status").textContent).toContain("Import running");
    expect($("imp-start").disabled).toBe(true);
  });

  it("says when the run could not be started", async () => {
    await setup({
      [URL_IMPORT]: () =>
        isPost() ? response({ detail: "x" }, 500) : response(IDLE),
    });
    await open();

    $("imp-start").click();
    await flush();

    expect($("imp-status").textContent).toBe(
      "The import could not be started. Try again.",
    );
    expect($("imp-start").disabled).toBe(false);
  });

  it("keeps asking after a failed check of a running import", async () => {
    await setup({
      [URL_IMPORT]: inTurn(RUNNING, () => response({ detail: "x" }, 500), DONE),
    });
    await open();

    await tick();
    expect($("imp-status").textContent).toBe(
      "Could not read the import's state. Trying again.",
    );
    await tick();

    expect($("imp-result").hidden).toBe(false);
  });

  it("says when the state cannot be read at all", async () => {
    await setup({ [URL_IMPORT]: () => response({ detail: "x" }, 500) });

    await open();

    expect($("imp-status").textContent).toBe(
      "Could not read the import's state. Trying again.",
    );
  });

  it("ignores the answers of an older check", async () => {
    const first = deferred();
    const second = deferred();
    let asked = 0;
    await setup({
      [URL_IMPORT]: () => {
        asked += 1;
        if (asked === 1) return first.promise;
        if (asked === 2) return second.promise;
        return response(DONE);
      },
    });
    await open();
    await open();
    await open();

    first.resolve(response(RUNNING));
    second.resolve(response({ detail: "x" }, 500));
    await flush();

    expect($("imp-status").textContent).toContain("Import finished");
  });

  it("writes the result again in the other language", async () => {
    await setup({ [URL_IMPORT]: () => response(DONE) });
    window.UniSpaceI18n.setLanguage("ro");
    await flush();
    expect($("imp-status").hidden).toBe(true); // nothing loaded yet

    await open();

    expect(texts("imp-counts")[0]).toBe(
      "Ore adăugate: 2 · actualizate: 1 · neschimbate: 5",
    );
    window.UniSpaceI18n.setLanguage("en");
    await flush();
    expect(texts("imp-counts")[0]).toBe(
      "Classes added: 2 · updated: 1 · unchanged: 5",
    );
  });

  const withResult = (extra, state = {}) => ({
    [URL_IMPORT]: () =>
      response({ ...DONE, ...state, result: { ...RESULT, ...extra } }),
  });
  const cells = (id) =>
    [...$(id).querySelectorAll("tr")].map((row) =>
      [...row.children].map((cell) => cell.textContent),
    );
  const HELD = [
    { faculty: "med", lost: 214, total: 1050 },
    { faculty: "ssu", lost: 130, total: 982 },
  ];

  it("hides the sections that have nothing to show", async () => {
    await setup(withResult({ problems: [] }));

    await open();

    for (const id of [
      "imp-held-block",
      "imp-review-block",
      "imp-people-block",
      "imp-skipped-block",
    ])
      expect($(id).hidden).toBe(true);
  });

  it("says when and from where the run was started", async () => {
    await setup(withResult({}, { source: "cli" }));

    await open();

    expect($("imp-meta").textContent).toContain(
      "started from the command line",
    );
    expect($("imp-conflicts").querySelectorAll("tr")).toHaveLength(3);
  });

  it("lists the held faculties and applies only the ticked ones", async () => {
    const { fetch } = await setup(
      withResult({ held: HELD, problems: [{ faculty: "med", kind: "held" }] }),
    );
    await open();

    expect(cells("imp-held").map((row) => row.slice(1))).toEqual([
      ["med", "214 of 1050 (20%)"],
      ["ssu", "130 of 982 (13%)"],
    ]);
    expect($("imp-problems-block").hidden).toBe(true); // held has its own section
    expect($("imp-confirm").disabled).toBe(true);

    const box = $("imp-held").querySelector("input");
    expect(box.getAttribute("aria-label")).toBe("Confirm med");
    box.click();
    expect($("imp-confirm").disabled).toBe(false);
    window.UniSpaceI18n.setLanguage("ro");
    await flush();
    expect($("imp-held").querySelector("input").checked).toBe(true);

    $("imp-confirm").click();
    await flush();

    expect(JSON.parse(posts(fetch)[0][1].body)).toEqual({ confirm: ["med"] });
    // The ticks are cleared by the new run; ticking and unticking still switch the button.
    expect($("imp-confirm").disabled).toBe(true);
    const again = $("imp-held").querySelector("input");
    expect(again.checked).toBe(false);
    again.click();
    expect($("imp-confirm").disabled).toBe(false);
    again.click();
    expect($("imp-confirm").disabled).toBe(true);
  });

  it("lists the moves to check, the people and the groups", async () => {
    await setup(
      withResult({
        review: [
          {
            faculty: "ing",
            room: "B110",
            day: 1,
            start: "08:00",
            professor: null,
            moves: ["2026-12-07", "2026-12-14"],
          },
        ],
        email_changes: [{ id: "a", name: "Ionescu" }],
        missing_professors: [{ id: "b", name: "Pop" }],
        missing_groups: ["332/1"],
      }),
    );

    await open();

    expect(cells("imp-review")).toEqual([
      ["ing", "B110, Mon 08:00", "", "2026-12-07, 2026-12-14"],
    ]);
    expect(texts("imp-people")).toEqual([
      "Different email at the source, old one kept: Ionescu",
      "Professor no longer listed: Pop",
      "Group with no class left: 332/1",
    ]);
  });

  it("lists every skipped or failed item", async () => {
    await setup(
      withResult({
        items: [
          { source: "f.json", id: 5, subject: "<b>A</b>", reason: "no room" },
        ],
        skipped_professors: [{ faculty: "ing", id: null, reason: "no email" }],
        failed_professors: [{ id: "abc", reason: "DataError" }],
        professor_warnings: ["duplicate email: id x left out"],
        errors: ["z.json: cannot read"],
      }),
    );

    await open();

    expect($("imp-skipped-title").textContent).toBe(
      "Skipped or failed entries (5)",
    );
    expect(cells("imp-skipped")).toEqual([
      ["f.json", "5", "<b>A</b>", "no room"],
      ["ing", "", "", "no email"],
      ["Professors", "abc", "", "DataError"],
      ["Professors", "", "", "duplicate email: id x left out"],
      ["", "", "", "z.json: cannot read"],
    ]);
    expect($("imp-skipped").querySelector("b")).toBeNull();
  });

  it("names a faculty with no current period", async () => {
    await setup(
      withResult({ problems: [{ faculty: "teo", kind: "no_unit" }] }),
    );

    await open();

    expect(texts("imp-problems")).toEqual([
      "teo: the university has no current semester or module.",
    ]);
  });

  it.each([
    ["schedule", "Professors added: 1 · updated: 2 · unchanged: 4", 1],
    ["professors", "Classes added: 2 · updated: 1 · unchanged: 5", 3],
  ])("shows a run without its %s part", async (part, first, lines) => {
    await setup(withResult({ [part]: null }));

    await open();

    expect(texts("imp-counts")).toHaveLength(lines);
    expect(texts("imp-counts")[0]).toBe(first);
  });

  it("leaves out the edited line when no class was kept as edited", async () => {
    await setup(
      withResult({ schedule: { ...RESULT.schedule, kept_edited: 0 } }),
    );

    await open();

    expect(texts("imp-counts")).toHaveLength(3);
  });

  it("shows the faculties saved while running and after a failure", async () => {
    await setup({
      [URL_IMPORT]: inTurn(
        { ...RUNNING, completed: ["dre", "fse"] },
        { ...IDLE, status: "failed", step: "professors", completed: ["dre"] },
      ),
    });
    await open();

    expect($("imp-status").textContent).toBe(
      "Import running: downloading the schedules. Faculties done: dre, fse.",
    );
    await tick();
    expect($("imp-status").textContent).toContain(
      "Faculties already saved stay saved: dre.",
    );
  });

  it("says another import is running when the refusal shows no run to follow", async () => {
    await setup({
      [URL_IMPORT]: () =>
        isPost() ? response({ detail: "x" }, 409) : response(IDLE),
    });
    await open();

    $("imp-start").click();
    await flush();

    expect($("imp-status").textContent).toContain(
      "Another import is already running",
    );
  });
});
