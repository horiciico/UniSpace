import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  deferred,
  flush,
  loadI18n,
  loadScript,
  mountPage,
  response,
  stubFetch,
} from "../helpers.js";

const $ = (id) => document.getElementById(id);

const NOTE = {
  id: "a1",
  kind: "note",
  title: "Bring your laptop",
  message: "We will work on queries.",
  subject_name: "Databases",
  groups: ["CS-2A", "CS-2B"],
  event_date: "2026-12-17",
  is_automatic: false,
  author_name: "Ana Ionescu",
  created_at: "2026-12-14T09:00:00+02:00",
  can_delete: true,
};
const MOVED = {
  id: "a2",
  kind: "moved",
  title: "Databases",
  message: "Moved.",
  subject_name: null,
  groups: ["CS-2A"],
  event_date: null,
  is_automatic: true,
  author_name: "Ana Ionescu",
  created_at: "2026-12-15T10:00:00+02:00",
  can_delete: false,
};
const EXAM = {
  ...MOVED,
  id: "a3",
  kind: "exam",
  title: "Exam",
  groups: [],
  author_name: null,
};
const SUBJECTS = {
  linked: true,
  subjects: [
    { name: "Databases", groups: [{ id: "g1", name: "CS-2A" }] },
    { name: "Networks", groups: [] },
  ],
};

// Mounts the real page and loads its scripts as the browser does.
async function setup({
  user = { id: "u1", role: "STUDENT" },
  list = () => response([NOTE, MOVED]),
  extra = {},
  language = "en",
} = {}) {
  mountPage("pages/shared/announcements.html");
  await loadI18n(language);
  window.UniSpaceAuth = { ready: Promise.resolve(user) };
  await loadScript("js/api.js");
  const calls = [];
  const fetch = vi.fn((url, init) => {
    const path = new URL(url, "http://localhost").pathname;
    if (path === "/api/announcements") calls.push([url, init]);
    const routes = { "/api/announcements": () => list(url, init), ...extra };
    const route =
      routes[path] ||
      (path.startsWith("/api/announcements/")
        ? () => response(null, 204)
        : () => response({}, 404));
    return Promise.resolve(route(url, init));
  });
  vi.stubGlobal("fetch", fetch);
  await loadScript("js/pages/announcements.js");
  await flush();
  return { fetch, calls };
}

const cards = () => Array.from(document.querySelectorAll("#ann-list .card"));
const chip = (kind) => document.querySelector(`[data-ann-kind="${kind}"]`);
const sentBodies = (fetch, method) =>
  fetch.mock.calls
    .filter((call) => call[1] && call[1].method === method)
    .map((call) => [call[0], JSON.parse(call[1].body || "null")]);

function fillForm({ title = "T", message = "M", date = "" } = {}) {
  $("ann-title").value = title;
  $("ann-message").value = message;
  $("ann-date").value = date;
}

describe("announcements page: the list", () => {
  beforeEach(() => vi.resetModules());

  it("shows each announcement with its kind, text and tags", async () => {
    await setup();

    expect(cards()).toHaveLength(2);
    const first = cards()[0];
    expect(first.querySelector(".pill").textContent).toBe("Note");
    expect(first.querySelector("h2").textContent).toBe("Bring your laptop");
    expect(first.textContent).toContain("Subject: Databases");
    expect(first.textContent).toContain("Groups CS-2A, CS-2B");
    expect(first.textContent).toContain("By Ana Ionescu");
    expect(first.textContent).toContain("Thu, Dec 17");
    expect(first.querySelector("button").textContent).toBe("Delete");
    expect($("ann-empty").hidden).toBe(true);
  });

  it("marks an automatic one and leaves out what it does not have", async () => {
    await setup();

    const second = cards()[1];
    expect(second.querySelector(".pill").textContent).toBe("Moved");
    expect(second.textContent).toContain("automatic");
    expect(second.textContent).toContain("Group CS-2A");
    expect(second.textContent).not.toContain("Subject:");
    expect(second.textContent).not.toContain("By ");
    expect(second.querySelector("button")).toBeNull();
  });

  it("leaves out the group tag of an announcement with no group", async () => {
    await setup({ list: () => response([EXAM]) });

    expect(cards()[0].textContent).not.toContain("Group");
    expect(cards()[0].querySelector(".pill").textContent).toBe("Exam");
  });

  it("asks for everything the page may show, newest first", async () => {
    const { calls } = await setup();

    expect(calls[0][0]).toBe("/api/announcements?limit=200");
  });

  it("filters by kind and back to all", async () => {
    // The server does the filtering now, so the fake list answers for the kind it is asked.
    const list = (url) => {
      const kind = new URL(url, "http://localhost").searchParams.get("kind");
      return response(
        [NOTE, MOVED].filter((item) => !kind || item.kind === kind),
      );
    };
    await setup({ list });

    chip("moved").click();
    await flush();
    expect(cards()).toHaveLength(1);
    expect(chip("moved").getAttribute("aria-pressed")).toBe("true");
    expect(chip("").getAttribute("aria-pressed")).toBe("false");
    chip("cancelled").click();
    await flush();
    expect(cards()).toHaveLength(0);
    expect($("ann-empty").hidden).toBe(false);
    chip("").click();
    await flush();
    expect(cards()).toHaveLength(2);
  });

  it("asks the server for the chosen kind, so older ones are found too", async () => {
    const { calls } = await setup();

    chip("exam").click();
    await flush();
    expect(calls[calls.length - 1][0]).toBe(
      "/api/announcements?limit=200&kind=exam",
    );
    chip("").click();
    await flush();
    expect(calls[calls.length - 1][0]).toBe("/api/announcements?limit=200");
  });

  it("says so when there are none", async () => {
    await setup({ list: () => response([]) });

    expect($("ann-empty").hidden).toBe(false);
    expect($("ann-status").textContent).toBe("");
  });

  it("says so when they cannot be loaded", async () => {
    await setup({ list: () => response({}, 500) });

    expect($("ann-status").textContent).toContain("could not be loaded");
    expect($("ann-status").className).toContain("notice--error");
    expect($("ann-empty").hidden).toBe(true);
  });

  it("is written in Romanian when the language is Romanian", async () => {
    await setup({ language: "ro" });

    expect(cards()[0].querySelector(".pill").textContent).toBe("Notă");
    expect(cards()[0].textContent).toContain("Disciplină: Databases");
    expect(cards()[0].textContent).toContain("Grupele CS-2A, CS-2B");
  });

  it("ignores an answer that arrives after a newer request", async () => {
    mountPage("pages/shared/announcements.html");
    await loadI18n("en");
    window.UniSpaceAuth = {
      ready: Promise.resolve({ id: "p", role: "PROFESSOR" }),
    };
    await loadScript("js/api.js");
    const slow = deferred();
    let call = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        const path = new URL(url, "http://localhost").pathname;
        if (path === "/api/professors/me/subjects")
          return Promise.resolve(response(SUBJECTS));
        call += 1;
        return call === 1 ? slow.promise : Promise.resolve(response([EXAM]));
      }),
    );
    await loadScript("js/pages/announcements.js");
    await flush();
    // A second load, started by posting.
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    document.querySelector("#ann-groups input").checked = true;
    fillForm();
    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();
    slow.resolve(response([NOTE, MOVED]));
    await flush();

    expect(cards()).toHaveLength(1);
  });

  it("ignores a failure that arrives after a newer request", async () => {
    mountPage("pages/shared/announcements.html");
    await loadI18n("en");
    window.UniSpaceAuth = {
      ready: Promise.resolve({ id: "p", role: "PROFESSOR" }),
    };
    await loadScript("js/api.js");
    const slow = deferred();
    let call = 0;
    vi.stubGlobal(
      "fetch",
      vi.fn((url) => {
        const path = new URL(url, "http://localhost").pathname;
        if (path === "/api/professors/me/subjects")
          return Promise.resolve(response(SUBJECTS));
        call += 1;
        return call === 1 ? slow.promise : Promise.resolve(response([EXAM]));
      }),
    );
    await loadScript("js/pages/announcements.js");
    await flush();
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    document.querySelector("#ann-groups input").checked = true;
    fillForm();
    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();
    slow.resolve(response({}, 500));
    await flush();

    expect(cards()).toHaveLength(1);
    expect($("ann-status").textContent).toBe("");
  });

  it("does nothing on a page without its list", async () => {
    mountPage("pages/shared/announcements.html");
    $("ann-list").remove();
    await loadI18n("en");
    window.UniSpaceAuth = { ready: Promise.resolve(null) };
    await loadScript("js/api.js");
    const fetch = stubFetch({});
    await loadScript("js/pages/announcements.js");
    await flush();

    expect(fetch).not.toHaveBeenCalled();
  });
});

describe("announcements page: who gets the form", () => {
  beforeEach(() => vi.resetModules());

  it("gives a student the list and no form", async () => {
    await setup();

    expect($("ann-post").hidden).toBe(true);
  });

  it("gives a student organization no form", async () => {
    await setup({ user: { id: "o", role: "STUDENT_ORG" } });

    expect($("ann-post").hidden).toBe(true);
  });

  it("works for a signed-out visitor without a form", async () => {
    await setup({ user: null });

    expect($("ann-post").hidden).toBe(true);
  });
});

describe("announcements page: a professor posts", () => {
  beforeEach(() => vi.resetModules());

  const professor = { id: "p", role: "PROFESSOR" };
  const withSubjects = (data = SUBJECTS, status = 200) => ({
    "/api/professors/me/subjects": () => response(data, status),
  });

  it("offers their subjects and the groups of the chosen one", async () => {
    await setup({ user: professor, extra: withSubjects() });

    expect($("ann-post").hidden).toBe(false);
    expect($("ann-faculty-field").hidden).toBe(true);
    expect(
      Array.from($("ann-subject").options).map((option) => option.value),
    ).toEqual(["", "Databases", "Networks"]);
    expect($("ann-groups-hint").hidden).toBe(false);
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    expect($("ann-groups").textContent).toContain("CS-2A");
    expect($("ann-groups-hint").hidden).toBe(true);
    $("ann-subject").value = "";
    $("ann-subject").dispatchEvent(new Event("change"));
    expect($("ann-groups").children).toHaveLength(0);
    expect($("ann-groups-hint").hidden).toBe(false);
  });

  it("explains an unlinked account and hides the form", async () => {
    await setup({
      user: professor,
      extra: withSubjects({ linked: false, subjects: [] }),
    });

    expect($("ann-unlinked").hidden).toBe(false);
    expect($("ann-form").hidden).toBe(true);
  });

  it("says so when the subjects cannot be loaded", async () => {
    await setup({ user: professor, extra: withSubjects({}, 500) });

    expect($("ann-form-error").textContent).toContain(
      "subjects could not be loaded",
    );
  });

  it("checks the form before sending anything", async () => {
    const { fetch } = await setup({ user: professor, extra: withSubjects() });
    const submit = () => {
      $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
      return $("ann-form-error").textContent;
    };

    expect(submit()).toBe("Choose one of your subjects.");
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    expect(submit()).toBe("Choose at least one group.");
    document.querySelector("#ann-groups input").checked = true;
    fillForm({ title: "  ", message: "M" });
    expect(submit()).toBe("Write a title.");
    fillForm({ title: "T", message: "  " });
    expect(submit()).toBe("Write a message.");
    expect($("ann-form-error").className).toContain("notice--error");
    expect(sentBodies(fetch, "POST")).toEqual([]);
  });

  it("posts, clears the form and shows the new list", async () => {
    let posted = false;
    const { fetch } = await setup({
      user: professor,
      list: () => response(posted ? [NOTE] : []),
      extra: {
        ...withSubjects(),
        "/api/announcements": (url, init) => {
          if (init && init.method === "POST") {
            posted = true;
            return response(NOTE, 201);
          }
          return response(posted ? [NOTE] : []);
        },
      },
    });
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    document.querySelector("#ann-groups input").checked = true;
    $("ann-kind").value = "cancelled";
    fillForm({ title: "Hello", message: "World", date: "2026-12-17" });

    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();

    expect(sentBodies(fetch, "POST")).toEqual([
      [
        "/api/announcements",
        {
          subject_name: "Databases",
          group_ids: ["g1"],
          kind: "cancelled",
          title: "Hello",
          message: "World",
          event_date: "2026-12-17",
        },
      ],
    ]);
    expect($("ann-form-error").textContent).toContain("was posted");
    expect($("ann-form-error").className).not.toContain("notice--error");
    expect($("ann-title").value).toBe("");
    expect($("ann-message").value).toBe("");
    expect(document.querySelector("#ann-groups input").checked).toBe(false);
    expect(cards()).toHaveLength(1);
    expect($("ann-submit").disabled).toBe(false);
  });

  it("sends no date when none is chosen", async () => {
    const { fetch } = await setup({
      user: professor,
      extra: {
        ...withSubjects(),
        "/api/announcements": (url, init) =>
          init && init.method === "POST" ? response(NOTE, 201) : response([]),
      },
    });
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    document.querySelector("#ann-groups input").checked = true;
    fillForm();

    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();

    expect(sentBodies(fetch, "POST")[0][1].event_date).toBeNull();
  });

  it.each([
    [403, "You cannot post that"],
    [400, "You cannot post that"],
    [500, "could not be posted"],
  ])("explains a %i refusal", async (status, text) => {
    await setup({
      user: professor,
      extra: {
        ...withSubjects(),
        "/api/announcements": (url, init) =>
          init && init.method === "POST"
            ? response({ detail: "x" }, status)
            : response([]),
      },
    });
    $("ann-subject").value = "Databases";
    $("ann-subject").dispatchEvent(new Event("change"));
    document.querySelector("#ann-groups input").checked = true;
    fillForm();

    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();

    expect($("ann-form-error").textContent).toContain(text);
    expect($("ann-form-error").className).toContain("notice--error");
    expect($("ann-submit").disabled).toBe(false);
  });
});

describe("announcements page: an admin posts", () => {
  beforeEach(() => vi.resetModules());

  const admin = { id: "a", role: "ADMIN" };
  const lookups = (groups = () => response([{ id: "g9", name: "IS-1A" }])) => ({
    "/api/faculties": () => response([{ id: "f1", name: "Engineering" }]),
    "/api/groups": groups,
  });

  it("offers a faculty, its groups and a free subject", async () => {
    await setup({ user: admin, extra: lookups() });

    expect($("ann-post").hidden).toBe(false);
    expect($("ann-faculty-field").hidden).toBe(false);
    expect($("ann-subject-select-field").hidden).toBe(true);
    expect($("ann-subject-text-field").hidden).toBe(false);
    expect($("ann-faculty").value).toBe("f1");
    expect($("ann-groups").textContent).toContain("IS-1A");
  });

  it("posts to any group with the subject as typed", async () => {
    const { fetch } = await setup({
      user: admin,
      extra: {
        ...lookups(),
        "/api/announcements": (url, init) =>
          init && init.method === "POST" ? response(NOTE, 201) : response([]),
      },
    });
    document.querySelector("#ann-groups input").checked = true;
    $("ann-subject-text").value = "Databases";
    fillForm();

    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));
    await flush();

    expect(sentBodies(fetch, "POST")[0][1]).toMatchObject({
      subject_name: "Databases",
      group_ids: ["g9"],
    });
  });

  it("needs no subject", async () => {
    await setup({ user: admin, extra: lookups() });
    document.querySelector("#ann-groups input").checked = true;
    fillForm();

    $("ann-form").dispatchEvent(new Event("submit", { cancelable: true }));

    expect($("ann-form-error").hidden).toBe(true);
  });

  it("shows no groups when there is no faculty", async () => {
    await setup({
      user: admin,
      extra: { ...lookups(), "/api/faculties": () => response([]) },
    });

    expect($("ann-groups").children).toHaveLength(0);
  });

  it("says so when the faculties cannot be loaded", async () => {
    await setup({
      user: admin,
      extra: { "/api/faculties": () => response({}, 500) },
    });

    expect($("ann-form-error").textContent).toContain(
      "groups could not be loaded",
    );
  });

  it("says so when the groups cannot be loaded", async () => {
    await setup({ user: admin, extra: lookups(() => response({}, 500)) });

    expect($("ann-form-error").textContent).toContain(
      "groups could not be loaded",
    );
  });

  it("ignores the groups of a faculty that is no longer chosen", async () => {
    const slow = deferred();
    await setup({
      user: admin,
      extra: {
        "/api/faculties": () =>
          response([
            { id: "f1", name: "One" },
            { id: "f2", name: "Two" },
          ]),
        "/api/groups": (url) =>
          url.includes("f1")
            ? slow.promise
            : response([{ id: "g2", name: "Two-A" }]),
      },
    });
    $("ann-faculty").value = "f2";
    $("ann-faculty").dispatchEvent(new Event("change"));
    await flush();
    slow.resolve(response([{ id: "g1", name: "One-A" }]));
    await flush();

    expect($("ann-groups").textContent).toContain("Two-A");
    expect($("ann-groups").textContent).not.toContain("One-A");
  });
});

describe("announcements page: deleting", () => {
  beforeEach(() => vi.resetModules());

  const deleteButton = () => cards()[0].querySelector("button");

  it("asks first, and keeps it when the answer is no", async () => {
    await setup({ user: { id: "p", role: "ADMIN" }, extra: {} });
    deleteButton().click();

    expect(cards()[0].textContent).toContain("Are you sure");
    const buttons = cards()[0].querySelectorAll("button");
    expect(buttons[0].textContent).toBe("Yes, delete it");
    expect(buttons[1].textContent).toBe("Keep it");
    buttons[1].click();

    expect(cards()[0].textContent).toContain("We will work on queries.");
    expect(cards()[0].querySelector("button").textContent).toBe("Delete");
  });

  it("deletes it and shows the list again", async () => {
    let gone = false;
    const { fetch } = await setup({
      user: { id: "p", role: "ADMIN" },
      list: () => response(gone ? [MOVED] : [NOTE, MOVED]),
      extra: {},
    });
    fetch.mockImplementation((url, init) => {
      if (init && init.method === "DELETE") {
        gone = true;
        return Promise.resolve(response(null, 204));
      }
      return Promise.resolve(response(gone ? [MOVED] : [NOTE, MOVED]));
    });
    deleteButton().click();
    cards()[0].querySelectorAll("button")[0].click();
    await flush();

    expect(sentBodies(fetch, "DELETE")[0][0]).toBe("/api/announcements/a1");
    expect(cards()).toHaveLength(1);
  });

  it("says so when it cannot be deleted", async () => {
    const { fetch } = await setup({
      user: { id: "p", role: "ADMIN" },
      extra: {},
    });
    fetch.mockImplementation((url, init) =>
      Promise.resolve(
        init && init.method === "DELETE"
          ? response({}, 500)
          : response([NOTE, MOVED]),
      ),
    );
    deleteButton().click();
    cards()[0].querySelectorAll("button")[0].click();
    await flush();

    expect($("ann-status").textContent).toContain("could not be deleted");
    expect(cards()).toHaveLength(2);
    expect(cards()[0].textContent).not.toContain("Are you sure");
  });
});
