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

const STUDENT = {
  id: "u1",
  name: "Student E2E",
  email: "student@ulbsibiu.ro",
  role: "STUDENT",
  faculty_id: "f1",
  study_formation_id: "g1",
};
const FACULTIES = [
  { id: "f1", name: "Engineering" },
  { id: "f2", name: "Law" },
  { id: "f3", name: "Empty faculty" },
];
const GROUPS = {
  f1: [
    { id: "g1", name: "ISM_31/1" },
    { id: "g2", name: "ISM_31/2" },
  ],
  f2: [{ id: "g3", name: "EFS_AN1" }],
  f3: [],
};

// Mounts the real page and loads its scripts as the browser does.
async function setup({
  user = STUDENT,
  faculties = () => response(FACULTIES),
  groups = (url) =>
    response(
      GROUPS[new URL(url, "http://localhost").searchParams.get("faculty_id")],
    ),
  save = (url, init) => response({ ...STUDENT, ...JSON.parse(init.body) }),
  language = "en",
} = {}) {
  mountPage("pages/student/profile.html");
  await loadI18n(language);
  window.UniSpaceAuth = {
    ready: Promise.resolve(user),
    roleLabel: (role) => window.UniSpaceI18n.t("role." + role),
  };
  await loadScript("js/api.js");
  const assign = vi.fn();
  vi.stubGlobal("location", { ...window.location, replace: assign });
  const fetch = vi.fn((url, init) => {
    const path = new URL(url, "http://localhost").pathname;
    const route =
      {
        "/api/faculties": faculties,
        "/api/groups": groups,
        "/api/me/study-profile": save,
      }[path] || (() => response({}, 404));
    return Promise.resolve(route(url, init));
  });
  vi.stubGlobal("fetch", fetch);
  await loadScript("js/pages/profile.js");
  await flush();
  await flush();
  return { fetch, assign };
}

const choose = (id, value) => {
  $(id).value = value;
  $(id).dispatchEvent(new Event("change"));
};
const submit = () =>
  $("pf-form").dispatchEvent(new Event("submit", { cancelable: true }));
const options = (id) =>
  Array.from($(id).options).map((option) => option.textContent);
const saves = (fetch) =>
  fetch.mock.calls
    .filter(([url]) => url.includes("study-profile"))
    .map(([, init]) => JSON.parse(init.body));

describe("profile page: a student", () => {
  beforeEach(() => vi.resetModules());

  it("shows the account and the saved faculty and group", async () => {
    await setup();

    expect($("pf-name").textContent).toBe("Student E2E");
    expect($("pf-email").textContent).toBe("student@ulbsibiu.ro");
    expect($("pf-role").textContent).toBe("Student");
    expect($("pf-faculty").value).toBe("f1");
    expect($("pf-group").value).toBe("g1");
    expect(options("pf-faculty")).toEqual([
      "Choose a faculty",
      "Engineering",
      "Law",
      "Empty faculty",
    ]);
    expect(options("pf-group")).toEqual([
      "Choose your group",
      "ISM_31/1",
      "ISM_31/2",
    ]);
    expect($("pf-save").disabled).toBe(true);
  });

  it("is written in Romanian when the language is Romanian", async () => {
    await setup({ language: "ro" });

    expect($("pf-role").textContent).toBe("Student");
    expect(options("pf-faculty")[0]).toBe("Alege facultatea");
    expect($("pf-save").textContent).toBe("Salvează");
  });

  it("asks for a group again when the faculty changes", async () => {
    await setup();

    choose("pf-faculty", "f2");
    await flush();

    expect($("pf-group").value).toBe("");
    expect(options("pf-group")).toEqual(["Choose your group", "EFS_AN1"]);
    expect($("pf-save").disabled).toBe(true);
    choose("pf-group", "g3");
    expect($("pf-save").disabled).toBe(false);
  });

  it("saves the new faculty and group and says so", async () => {
    const { fetch } = await setup();
    choose("pf-faculty", "f2");
    await flush();
    choose("pf-group", "g3");

    submit();
    await flush();

    expect(saves(fetch)).toEqual([
      { faculty_id: "f2", study_formation_id: "g3" },
    ]);
    expect($("pf-message").textContent).toBe(
      "Saved. Your timetable now follows EFS_AN1.",
    );
    expect($("pf-message").className).not.toContain("notice--error");
    expect($("pf-save").disabled).toBe(true);
    expect($("pf-save").textContent).toBe("Save");
  });

  it("changes only the group inside the same faculty", async () => {
    const { fetch } = await setup();
    choose("pf-group", "g2");
    expect($("pf-save").disabled).toBe(false);

    submit();
    await flush();

    expect(saves(fetch)).toEqual([
      { faculty_id: "f1", study_formation_id: "g2" },
    ]);
  });

  it("does not send an unchanged choice, or a choice with no group", async () => {
    const { fetch } = await setup();

    submit();
    choose("pf-faculty", "f2");
    await flush();
    submit();

    expect(saves(fetch)).toEqual([]);
  });

  it("says so when the choice cannot be saved, and lets the student try again", async () => {
    let fail = true;
    const { fetch } = await setup({
      save: (url, init) =>
        fail ? response({}, 500) : response(JSON.parse(init.body)),
    });
    choose("pf-group", "g2");

    submit();
    await flush();

    expect($("pf-message").textContent).toContain("could not be saved");
    expect($("pf-message").className).toContain("notice--error");
    expect($("pf-save").disabled).toBe(false);
    fail = false;
    submit();
    await flush();
    expect(saves(fetch)).toHaveLength(2);
    expect($("pf-message").textContent).toContain("Saved");
  });

  it("clears an old message when a new choice is made", async () => {
    await setup({ save: () => response({}, 500) });
    choose("pf-group", "g2");
    submit();
    await flush();

    choose("pf-group", "g1");

    expect($("pf-message").hidden).toBe(true);
  });

  it("does not send twice while a save is running", async () => {
    const slow = deferred();
    const { fetch } = await setup({ save: () => slow.promise });
    choose("pf-group", "g2");

    submit();
    submit();
    await flush();
    expect($("pf-save").textContent).toBe("Saving…");
    expect($("pf-faculty").disabled).toBe(true);
    slow.resolve(response({}));
    await flush();

    expect(saves(fetch)).toHaveLength(1);
    expect($("pf-faculty").disabled).toBe(false);
  });

  it("starts empty for a student who has not chosen yet", async () => {
    await setup({
      user: { ...STUDENT, faculty_id: null, study_formation_id: null },
    });

    expect($("pf-faculty").value).toBe("");
    expect($("pf-group").disabled).toBe(true);
    expect(options("pf-group")).toEqual(["Choose a faculty first."]);
  });

  it("says so when a faculty has no groups", async () => {
    await setup();

    choose("pf-faculty", "f3");
    await flush();

    expect($("pf-hint").hidden).toBe(false);
    expect($("pf-hint").textContent).toBe("This faculty has no groups yet.");
    expect($("pf-group").disabled).toBe(true);
  });

  it("clears the group and the hint when no faculty is chosen", async () => {
    await setup();
    choose("pf-faculty", "f3");
    await flush();

    choose("pf-faculty", "");

    expect($("pf-hint").hidden).toBe(true);
    expect(options("pf-group")).toEqual(["Choose a faculty first."]);
  });

  it("says so when the faculties cannot be loaded, and tries again", async () => {
    let fail = true;
    await setup({
      faculties: () => (fail ? response({}, 500) : response(FACULTIES)),
    });

    expect($("pf-error").hidden).toBe(false);
    expect($("pf-error-text").textContent).toBe(
      "The list could not be loaded.",
    );
    expect($("pf-faculty").disabled).toBe(true);
    fail = false;
    $("pf-retry").click();
    await flush();

    expect($("pf-error").hidden).toBe(true);
    expect($("pf-faculty").disabled).toBe(false);
    expect($("pf-faculty").value).toBe("f1");
  });

  it("says so when the groups cannot be loaded, and tries again", async () => {
    let fail = true;
    await setup({
      groups: (url) =>
        fail
          ? response({}, 500)
          : response(
              GROUPS[
                new URL(url, "http://localhost").searchParams.get("faculty_id")
              ],
            ),
    });

    expect($("pf-error").hidden).toBe(false);
    expect($("pf-group").disabled).toBe(true);
    fail = false;
    $("pf-retry").click();
    await flush();

    expect($("pf-error").hidden).toBe(true);
    expect($("pf-group").value).toBe("g1");
  });

  it("tries again for a newly chosen faculty without a saved group", async () => {
    let fail = true;
    await setup({
      groups: (url) => {
        const id = new URL(url, "http://localhost").searchParams.get(
          "faculty_id",
        );
        return id === "f2" && fail ? response({}, 500) : response(GROUPS[id]);
      },
    });
    choose("pf-faculty", "f2");
    await flush();
    expect($("pf-error").hidden).toBe(false);
    fail = false;
    $("pf-retry").click();
    await flush();

    expect($("pf-error").hidden).toBe(true);
    expect(options("pf-group")).toEqual(["Choose your group", "EFS_AN1"]);
    expect($("pf-group").value).toBe("");
  });

  it("ignores the groups of a faculty that is no longer chosen", async () => {
    const slow = deferred();
    await setup({
      groups: (url) => {
        const id = new URL(url, "http://localhost").searchParams.get(
          "faculty_id",
        );
        return id === "f1"
          ? response(GROUPS.f1)
          : id === "f2"
            ? slow.promise
            : response([]);
      },
    });
    choose("pf-faculty", "f2");
    choose("pf-faculty", "f1");
    await flush();
    slow.resolve(response(GROUPS.f2));
    await flush();

    expect(options("pf-group")).toContain("ISM_31/1");
    expect(options("pf-group")).not.toContain("EFS_AN1");
  });

  it("ignores a failure for a faculty that is no longer chosen", async () => {
    const slow = deferred();
    await setup({
      groups: (url) => {
        const id = new URL(url, "http://localhost").searchParams.get(
          "faculty_id",
        );
        return id === "f2" ? slow.promise : response(GROUPS.f1);
      },
    });
    choose("pf-faculty", "f2");
    choose("pf-faculty", "f1");
    await flush();
    slow.resolve(response({}, 500));
    await flush();

    expect($("pf-error").hidden).toBe(true);
  });

  it("follows a change of language", async () => {
    await setup();

    window.UniSpaceI18n.setLanguage("ro");

    expect(options("pf-faculty")[0]).toBe("Alege facultatea");
  });
});

describe("profile page: everyone else", () => {
  beforeEach(() => vi.resetModules());

  it.each([
    ["a professor", { ...STUDENT, role: "PROFESSOR" }],
    ["an admin", { ...STUDENT, role: "ADMIN" }],
    ["a student organization", { ...STUDENT, role: "STUDENT_ORG" }],
    ["a signed-out visitor", null],
  ])(
    "sends %s to the home page without asking for anything",
    async (_, user) => {
      const { fetch, assign } = await setup({ user });

      expect(assign).toHaveBeenCalledWith("/");
      expect(fetch).not.toHaveBeenCalled();
    },
  );

  it("does nothing on a page without its form", async () => {
    mountPage("pages/student/profile.html");
    $("pf-form").remove();
    await loadI18n("en");
    window.UniSpaceAuth = { ready: Promise.resolve(STUDENT) };
    await loadScript("js/api.js");
    const fetch = stubFetch({});
    await loadScript("js/pages/profile.js");
    await flush();

    expect(fetch).not.toHaveBeenCalled();
  });
});
