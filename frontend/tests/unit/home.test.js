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

// The home page: what each role sees at first glance. Wednesday 25 November 2026, 10:00.
const NOW = new Date(2026, 10, 25, 10, 0);

const USERS = {
  student: {
    id: "u1",
    name: "Ana",
    email: "a@ulbsibiu.ro",
    role: "STUDENT",
    faculty_id: "f1",
    study_formation_id: "g1",
  },
  professor: {
    id: "u2",
    name: "Dr Ionescu",
    email: "p@ulbsibiu.ro",
    role: "PROFESSOR",
  },
  org: {
    id: "u3",
    name: "ASIS",
    email: "o@ulbsibiu.ro",
    role: "STUDENT_ORG",
  },
  admin: { id: "u4", name: "Admin", email: "x@ulbsibiu.ro", role: "ADMIN" },
};

const item = (id, title, start, end, room, date = "2026-11-25") => ({
  id,
  title,
  activity_type: "COURSE",
  date,
  start_time: start,
  end_time: end,
  room_name: room,
  groups: ["ISM_31/1"],
  professor: "Prof",
});
const WEEK = {
  entity_label: "ISM_31/1",
  week_number: 9,
  parity: "ODD",
  items: [
    item("c", "Web programming", "16:00", "17:30", "L2"),
    item("a", "Analysis I", "08:00", "09:30", "A101"),
    item("b", "Databases", "12:00", "13:30", "B204"),
    item("x", "Tomorrow only", "08:00", "09:30", "A1", "2026-11-26"),
  ],
};
const booking = (n, status, created) => ({
  id: "b" + n,
  room_name: "A" + n,
  specific_date: "2026-12-1" + n,
  start_time: "18:00",
  end_time: "20:00",
  title: "Event " + n,
  status,
  created_at: created,
});
const BOOKINGS = [
  booking(1, "approved", "2026-11-01T10:00:00"),
  booking(2, "pending", "2026-11-20T10:00:00"),
  booking(3, "rejected", "2026-11-10T10:00:00"),
  booking(4, "cancelled", "2026-11-15T10:00:00"),
  booking(5, "approved", "2026-11-05T10:00:00"),
  booking(6, "approved", "2026-11-03T10:00:00"),
];
const PENDING = [1, 2, 3, 4, 5, 6, 7].map((n) => ({
  ...booking(n, "pending", "2026-11-2" + (n % 5) + "T09:00:00"),
  requester: {
    name: "Person " + n,
    email: "p" + n + "@x.ro",
    role: n === 1 ? "STUDENT_ORG" : "STUDENT",
  },
}));
const FREE = [1, 2, 3, 4].map((n) => ({
  id: "r" + n,
  name: "Room " + n,
  faculty_id: n === 4 ? null : "f1",
  faculty_name: n === 4 ? null : "Drept",
  capacity: n === 3 ? null : 40 * n,
  free_until: "1" + n + ":00",
}));
const ANNOUNCEMENTS = [1, 2, 3, 4].map((n) => ({
  id: "n" + n,
  kind: n === 2 ? "cancelled" : "note",
  title: "News " + n,
  message: "m",
}));
const ROOMS = [
  { id: "r1", is_bookable: true },
  { id: "r2", is_bookable: false },
  { id: "r3", is_bookable: true },
];

const $ = (id) => document.getElementById(id);
const text = (id) => $(id).textContent;

async function setup({
  role = "student",
  user = USERS[role],
  routes = {},
  language = "en",
  now = NOW,
} = {}) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(now);
  window.history.replaceState(null, "", "/");
  mountPage("pages/shared/index.html");
  await loadI18n(language);
  await loadScript("js/api.js");
  await loadScript("js/modules.js");
  await loadScript("js/bookings.js");
  window.UniSpaceAuth = {
    ready: Promise.resolve(user),
    roleLabel: (value) => window.UniSpaceI18n.t("role." + value),
  };
  const fetch = stubFetch({
    "/api/schedule": () => response(WEEK),
    "/api/professors/me/timetable": () =>
      response({
        linked: true,
        activities: [
          item("p1", "Analysis I", "10:00", "11:30", "A101"),
          item("p2", "Analysis I", "14:00", "15:30", "B204"),
        ],
      }),
    "/api/bookings/my": () => response(BOOKINGS),
    "/api/admin/bookings/pending": () => response(PENDING),
    "/api/classrooms/free": () => response(FREE),
    "/api/classrooms": () => response(ROOMS),
    "/api/announcements": (url) =>
      response(ANNOUNCEMENTS.slice(0, Number(queryOf(url).limit))),
    ...routes,
  });
  await loadScript("js/pages/home.js");
  await flush();
  await flush();
  await flush();
  return fetch;
}

const paths = (fetch) =>
  fetch.mock.calls.map(([url]) => new URL(url, "http://x").pathname);
const lines = (id) => [...$(id).querySelectorAll("li")];

describe("home.js: a student", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("is greeted with the timetable and the free rooms to open", async () => {
    await setup();

    expect(text("hero-title")).toBe("Know where your lecture is.");
    expect($("home-primary").getAttribute("href")).toBe("/timetable");
    expect(text("home-primary")).toBe("Open the timetable");
    expect($("home-secondary").getAttribute("href")).toBe("/rooms/free");
  });

  it("shows only the blocks that apply to a student", async () => {
    await setup();

    expect($("home-today").hidden).toBe(false);
    expect($("home-mine").hidden).toBe(false);
    expect($("home-ann").hidden).toBe(false);
    expect($("home-how").hidden).toBe(false);
    expect($("home-pending").hidden).toBe(true);
    expect($("home-stats").hidden).toBe(true);
  });

  it("asks for today's classes of the saved group", async () => {
    const fetch = await setup();

    const asked = fetch.mock.calls
      .filter(([url]) => url.startsWith("/api/schedule"))
      .map(([url]) => queryOf(url));
    expect(asked).toEqual([
      { date: "2026-11-25", faculty_id: "f1", group_id: "g1" },
    ]);
  });

  it("lists today's classes by time, and leaves out other days", async () => {
    await setup();

    expect(text("home-today-title")).toBe("Today · Group ISM_31/1");
    const rows = lines("home-today-body").map((row) => row.textContent);
    expect(rows).toHaveLength(3);
    expect(rows[0]).toContain("08:00");
    expect(rows[0]).toContain("Analysis I");
    expect(rows[0]).toContain("A101");
    expect(rows[1]).toContain("12:00");
    expect(rows[2]).toContain("16:00");
    expect(text("home-today-body")).not.toContain("Tomorrow only");
  });

  it("marks no class as next when all of today's classes are over", async () => {
    await setup({
      routes: {
        "/api/schedule": () => response({ ...WEEK, items: [WEEK.items[1]] }),
      },
    });

    expect(lines("home-today-body")).toHaveLength(1);
    expect($("home-today-body").querySelector(".pill--info")).toBeNull();
  });

  it("marks as next the first class that has not ended", async () => {
    await setup();

    const marked = lines("home-today-body").filter((row) =>
      row.querySelector(".pill--info"),
    );
    expect(marked).toHaveLength(1);
    expect(marked[0].textContent).toContain("12:00");
    expect(marked[0].textContent).toContain("Next");
  });

  it("says so when there is no class today", async () => {
    await setup({
      routes: {
        "/api/schedule": () => response({ ...WEEK, items: [WEEK.items[3]] }),
      },
    });

    expect(text("home-today-body")).toContain("No classes today.");
  });

  it("points a student with no saved group to Profile and asks for nothing", async () => {
    const fetch = await setup({
      user: { ...USERS.student, faculty_id: null, study_formation_id: null },
    });

    expect(paths(fetch)).not.toContain("/api/schedule");
    expect(text("home-today-title")).toBe("Today");
    expect($("home-today-body").querySelector("a").getAttribute("href")).toBe(
      "/profile",
    );
  });

  it("asks for the group alone when no faculty is saved", async () => {
    const fetch = await setup({
      user: { ...USERS.student, faculty_id: null },
    });

    const asked = fetch.mock.calls
      .filter(([url]) => url.startsWith("/api/schedule"))
      .map(([url]) => queryOf(url));
    expect(asked).toEqual([{ date: "2026-11-25", group_id: "g1" }]);
  });

  it("says so when today's classes cannot be loaded, and keeps the other blocks", async () => {
    await setup({ routes: { "/api/schedule": () => response({}, 500) } });

    expect($("home-today-body").textContent).toContain(
      "Your classes could not be loaded.",
    );
    expect(lines("home-mine-body").length).toBeGreaterThan(0);
    expect(lines("home-ann-body").length).toBeGreaterThan(0);
  });

  it("shows the last five booking requests, newest first, with their status", async () => {
    await setup();

    const rows = lines("home-mine-body");
    expect(rows).toHaveLength(5);
    expect(rows.map((row) => row.querySelector("strong").textContent)).toEqual([
      "Event 2",
      "Event 4",
      "Event 3",
      "Event 5",
      "Event 6",
    ]);
    expect(rows[0].querySelector(".pill--pending").textContent).toBe("Pending");
    expect(rows[1].querySelector(".pill").textContent).toBe("Cancelled");
    expect(rows[0].textContent).toContain("A2");
    expect(rows[0].textContent).toContain("18:00–20:00");
  });

  it("shows an unknown status as it is, and puts a request with no date last", async () => {
    await setup({
      routes: {
        "/api/bookings/my": () =>
          response([
            { ...booking(1, "mystery", null) },
            { ...booking(2, "pending", "2026-11-20T10:00:00") },
          ]),
      },
    });

    const rows = lines("home-mine-body");
    expect(rows[0].querySelector("strong").textContent).toBe("Event 2");
    expect(rows[1].querySelector(".pill").textContent).toBe("mystery");
  });

  it("invites a student with no request yet to send one", async () => {
    await setup({ routes: { "/api/bookings/my": () => response([]) } });

    expect(text("home-mine-body")).toContain(
      "You have not requested a room yet.",
    );
  });

  it("says so when the requests cannot be loaded", async () => {
    await setup({ routes: { "/api/bookings/my": () => response({}, 500) } });

    expect(text("home-mine-body")).toContain(
      "Your requests could not be loaded.",
    );
  });

  it("shows three free rooms, linked to their timetable", async () => {
    const fetch = await setup();

    const cards = [...$("home-free-body").querySelectorAll("a.card")];
    expect(cards).toHaveLength(3);
    expect(cards[0].textContent).toContain("Room 1");
    expect(cards[0].textContent).toContain("40 seats");
    expect(cards[0].textContent).toContain("Free until 11:00");
    expect(cards[0].getAttribute("href")).toBe(
      "/timetable?mode=room&faculty_id=f1&id=r1&date=2026-11-25",
    );
    expect(cards[2].textContent).toContain("Unknown capacity");
    expect(paths(fetch)).toContain("/api/classrooms/free");
  });

  it("opens a campus room with the campus faculty", async () => {
    await setup({
      routes: { "/api/classrooms/free": () => response([FREE[3]]) },
    });

    expect(
      $("home-free-body").querySelector("a.card").getAttribute("href"),
    ).toContain("faculty_id=campus");
  });

  it("says so when no room is free, or the booking hours are over", async () => {
    await setup({ routes: { "/api/classrooms/free": () => response([]) } });
    expect(text("home-free-body")).toContain("No room is free right now.");
  });

  it.each([
    ["before the first module", new Date(2026, 10, 25, 6, 0)],
    ["after the last module", new Date(2026, 10, 25, 22, 0)],
  ])("asks for no free room %s, and says none is free", async (_, now) => {
    const fetch = await setup({ now });

    expect(paths(fetch)).not.toContain("/api/classrooms/free");
    expect(text("home-free-body")).toContain("No room is free right now.");
  });

  it("says so when the free rooms cannot be loaded", async () => {
    await setup({
      routes: { "/api/classrooms/free": () => response({}, 500) },
    });

    expect(text("home-free-body")).toContain(
      "The free rooms could not be loaded.",
    );
  });

  it("shows the latest three announcements, with their kind", async () => {
    const fetch = await setup();

    const rows = lines("home-ann-body");
    expect(rows).toHaveLength(3);
    expect(rows[0].textContent).toContain("News 1");
    expect(rows[1].querySelector(".pill--busy").textContent).toBe("Cancelled");
    const asked = fetch.mock.calls
      .filter(([url]) => url.startsWith("/api/announcements"))
      .map(([url]) => queryOf(url));
    expect(asked).toEqual([{ limit: "3" }]);
  });

  it("says so when there are no announcements, or they cannot be loaded", async () => {
    await setup({ routes: { "/api/announcements": () => response([]) } });
    expect(text("home-ann-body")).toContain("No announcements yet.");

    document.body.innerHTML = "";
    vi.resetModules();
    await setup({ routes: { "/api/announcements": () => response({}, 500) } });
    expect(text("home-ann-body")).toContain(
      "The announcements could not be loaded.",
    );
  });
});

describe("home.js: a professor", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("sees their own classes today and the same other blocks", async () => {
    const fetch = await setup({ role: "professor" });

    expect(text("hero-title")).toBe("Your week and your rooms.");
    expect(text("home-today-title")).toBe("Today");
    expect(lines("home-today-body")).toHaveLength(2);
    expect(lines("home-today-body")[0].textContent).toContain("10:00");
    expect(lines("home-today-body")[0].textContent).toContain("Next");
    expect(paths(fetch)).not.toContain("/api/schedule");
    expect($("home-mine").hidden).toBe(false);
    expect($("home-ann").hidden).toBe(false);
    expect($("home-how").hidden).toBe(false);
    expect($("home-pending").hidden).toBe(true);
  });

  it("is told when the account is not linked to a professor", async () => {
    await setup({
      role: "professor",
      routes: {
        "/api/professors/me/timetable": () =>
          response({ linked: false, activities: [] }),
      },
    });

    expect(text("home-today-body")).toContain("not linked");
  });

  it("says so when there is no class today", async () => {
    await setup({
      role: "professor",
      routes: {
        "/api/professors/me/timetable": () =>
          response({ linked: true, activities: [] }),
      },
    });

    expect(text("home-today-body")).toContain("No classes today.");
  });

  it("says so when the classes cannot be loaded", async () => {
    await setup({
      role: "professor",
      routes: { "/api/professors/me/timetable": () => response({}, 500) },
    });

    expect(text("home-today-body")).toContain(
      "Your classes could not be loaded.",
    );
  });
});

describe("home.js: a student organization", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("is led to request a room, with no classes and no announcements", async () => {
    const fetch = await setup({ role: "org" });

    expect(text("hero-title")).toBe("Find a room for your activity.");
    expect($("home-primary").getAttribute("href")).toBe("/bookings/");
    expect(text("home-primary")).toBe("Request a room");
    expect($("home-today").hidden).toBe(true);
    expect($("home-ann").hidden).toBe(true);
    expect($("home-mine").hidden).toBe(false);
    expect($("home-how").hidden).toBe(false);
    expect(paths(fetch)).not.toContain("/api/announcements");
    expect(paths(fetch)).not.toContain("/api/schedule");
  });
});

describe("home.js: an admin", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("sees what is waiting for a decision, and real numbers", async () => {
    await setup({ role: "admin" });

    expect(text("hero-title")).toBe("Requests waiting for you.");
    expect($("home-primary").getAttribute("href")).toBe("/admin/");
    expect($("home-stats").hidden).toBe(false);
    expect(text("home-stat-pending")).toBe("7");
    expect(text("home-stat-free")).toBe("4");
    expect(text("home-stat-rooms")).toBe("2");
    expect($("home-pending").hidden).toBe(false);
    expect($("home-mine").hidden).toBe(true);
    expect($("home-today").hidden).toBe(true);
    expect($("home-how").hidden).toBe(true);
    expect($("home-ann").hidden).toBe(false);
  });

  it("lists the five oldest pending requests with who asked", async () => {
    await setup({ role: "admin" });

    expect(text("home-pending-title")).toBe("Pending requests · 7 waiting");
    const rows = lines("home-pending-body");
    expect(rows).toHaveLength(5);
    expect(rows[0].textContent).toContain("Event 1");
    expect(rows[0].textContent).toContain("Person 1");
    expect(rows[0].textContent).toContain("Student organization");
    expect(rows[1].textContent).toContain("Student");
  });

  it("says so when nothing is waiting", async () => {
    await setup({
      role: "admin",
      routes: { "/api/admin/bookings/pending": () => response([]) },
    });

    expect(text("home-pending-title")).toBe("Pending requests");
    expect(text("home-pending-body")).toContain("No request is waiting.");
    expect(text("home-stat-pending")).toBe("0");
  });

  it("shows a dash and a message when the requests cannot be loaded", async () => {
    await setup({
      role: "admin",
      routes: { "/api/admin/bookings/pending": () => response({}, 500) },
    });

    expect(text("home-pending-body")).toContain(
      "The requests could not be loaded.",
    );
    expect(text("home-stat-pending")).toBe("–");
  });

  it("shows a dash for the numbers that cannot be loaded", async () => {
    await setup({
      role: "admin",
      routes: {
        "/api/classrooms/free": () => response({}, 500),
        "/api/classrooms": () => response({}, 500),
      },
    });

    expect(text("home-stat-free")).toBe("–");
    expect(text("home-stat-rooms")).toBe("–");
  });

  it("counts no free room after the booking hours", async () => {
    await setup({ role: "admin", now: new Date(2026, 10, 25, 22, 0) });

    expect(text("home-stat-free")).toBe("0");
  });
});

describe("home.js: language and late answers", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  it("is written in Romanian when the language is Romanian", async () => {
    await setup({ language: "ro" });

    expect(text("hero-title")).toBe(
      window.UniSpaceI18n.t("home.heroTitleStudent"),
    );
    expect(text("home-today-title")).toContain("Astăzi");
  });

  it("draws the blocks again in the new language", async () => {
    await setup();

    window.UniSpaceI18n.setLanguage("ro");
    await flush();

    expect(text("home-today-title")).toContain("Astăzi");
    expect(text("hero-title")).toBe(
      window.UniSpaceI18n.t("home.heroTitleStudent"),
    );
    expect(lines("home-mine-body")).toHaveLength(5);
  });

  it("does nothing when the page has no session", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    mountPage("pages/shared/index.html");
    await loadI18n("en");
    await loadScript("js/api.js");
    await loadScript("js/modules.js");
    await loadScript("js/bookings.js");
    window.UniSpaceAuth = { ready: Promise.resolve(null) };
    const fetch = stubFetch({});
    await loadScript("js/pages/home.js");
    await flush();

    expect(fetch).not.toHaveBeenCalled();
  });

  it("waits for the session before it draws", async () => {
    const session = deferred();
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(NOW);
    mountPage("pages/shared/index.html");
    await loadI18n("en");
    await loadScript("js/api.js");
    await loadScript("js/modules.js");
    await loadScript("js/bookings.js");
    window.UniSpaceAuth = {
      ready: session.promise,
      roleLabel: (value) => value,
    };
    const fetch = stubFetch({ "/api/classrooms/free": () => response(FREE) });
    await loadScript("js/pages/home.js");
    await flush();
    expect(fetch).not.toHaveBeenCalled();

    session.resolve(USERS.org);
    await flush();
    await flush();

    expect(fetch).toHaveBeenCalled();
  });
});
