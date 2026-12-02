import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  flush,
  loadI18n,
  loadScript,
  mountPage,
  response,
  stubFetch,
} from "../helpers.js";

// The room description above the timetable (Liber acum opens the room view with a room id in the URL).
const NOW = new Date(2026, 10, 23, 10, 0);

const FACULTIES = [{ id: "f1", code: "dre", name: "Facultatea de Drept" }];
const CLASSROOMS = [
  {
    id: "r1",
    name: "Sala 107",
    faculty_id: "f1",
    capacity: 30,
    is_bookable: true,
    is_field_verified: true,
    access_notes: "Cheia la portar, parterul",
    has_projector: true,
    board_types: ["whiteboard", "smartboard"],
    equipment_notes: "24 PC-uri, 10 osciloscoape",
  },
  {
    id: "r2",
    name: "Lab 2",
    faculty_id: "f1",
    capacity: 20,
    is_bookable: true,
    is_field_verified: false,
    access_notes: null,
    has_projector: false,
    board_types: ["none"],
    equipment_notes: null,
  },
  {
    id: "r3",
    name: "Aula",
    faculty_id: "f1",
    capacity: null,
    is_bookable: true,
    is_field_verified: false,
    access_notes: null,
    has_projector: null,
    board_types: [],
    equipment_notes: null,
  },
  {
    id: "r4",
    name: "IE002",
    faculty_id: "f1",
    capacity: 15,
    is_bookable: true,
    is_field_verified: true,
    access_notes: "Cheia la portar",
    has_projector: true,
    board_types: ["whiteboard"],
    equipment_notes: "10 PC-uri",
  },
  {
    id: "r5",
    name: "IE101",
    faculty_id: "f1",
    capacity: 72,
    is_bookable: true,
    is_field_verified: true,
    access_notes: "Mereu deschisă",
    has_projector: true,
    board_types: ["blackboard"],
    equipment_notes: "12 PC-uri",
  },
];
const GROUPS = [{ id: "g1", name: "Grupa 1", faculty_id: "f1" }];
const ROOM_SCHEDULE = {
  week_start: "2026-11-23",
  week_end: "2026-11-29",
  week_number: 9,
  parity: "ODD",
  entity_type: "room",
  entity_label: "Sala 107",
  items: [],
};
const GROUP_SCHEDULE = {
  week_start: "2026-11-23",
  week_end: "2026-11-29",
  week_number: 9,
  parity: "ODD",
  entity_type: "group",
  entity_label: "Grupa 1",
  items: [],
};

async function setup(search) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  window.history.replaceState(null, "", `/timetable?${search}`);
  mountPage("pages/student/timetable.html");
  await loadI18n("en");
  await loadScript("js/modules.js");
  await loadScript("js/api.js");
  await loadScript("js/grid.js");
  await loadScript("js/bookings.js");
  stubFetch({
    "/api/faculties": () => response(FACULTIES),
    "/api/classrooms": () => response(CLASSROOMS),
    "/api/groups": () => response(GROUPS),
    "/api/schedule": (url) =>
      response(
        new URL(url, "http://x").searchParams.has("room_id")
          ? ROOM_SCHEDULE
          : GROUP_SCHEDULE,
      ),
  });
  await loadScript("js/pages/timetable.js");
  await flush();
  await flush();
}

const $ = (id) => document.getElementById(id);

describe("timetable.js: the room description above the timetable", () => {
  beforeEach(() => vi.resetModules());

  it("shows the access notes of the room, above the grid and inside the timetable", async () => {
    await setup("mode=room&faculty_id=f1&id=r1&date=2026-11-23");

    const room = $("tt-room");
    expect(room.hidden).toBe(false);
    expect($("tt-room-access").textContent).toBe("Cheia la portar, parterul");
    expect($("tt-body").contains(room)).toBe(true);
    expect(
      room.compareDocumentPosition($("tt-grid")) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("lists the capacity, the projector, the boards, the access and the equipment, between the week buttons and the legend", async () => {
    await setup("mode=room&faculty_id=f1&id=r1&date=2026-11-23");

    expect($("tt-room-capacity").textContent).toBe("30");
    expect($("tt-room-projector").textContent).toBe("Yes");
    expect($("tt-room-board").textContent).toBe("Whiteboard, Smartboard");
    expect($("tt-room-access").textContent).toBe("Cheia la portar, parterul");
    expect($("tt-room-equipment").textContent).toBe(
      "24 PC-uri, 10 osciloscoape",
    );
    const after = Node.DOCUMENT_POSITION_FOLLOWING;
    expect(
      $("tt-week-label").compareDocumentPosition($("tt-room")) & after,
    ).toBeTruthy();
    expect(
      $("tt-room").compareDocumentPosition(document.querySelector(".legend")) &
        after,
    ).toBeTruthy();
  });

  it("says no projector and no board when the admin set so", async () => {
    await setup("mode=room&faculty_id=f1&id=r2&date=2026-11-23");

    expect($("tt-room-capacity").textContent).toBe("20");
    expect($("tt-room-projector").textContent).toBe("No");
    expect($("tt-room-board").textContent).toBe("None");
    expect($("tt-room-equipment").textContent).toBe("Unspecified");
  });

  it("says unknown or unspecified for what nobody has set", async () => {
    await setup("mode=room&faculty_id=f1&id=r3&date=2026-11-23");

    expect($("tt-room-capacity").textContent).toBe("Unknown capacity");
    expect($("tt-room-projector").textContent).toBe("Unspecified");
    expect($("tt-room-board").textContent).toBe("Unspecified");
    expect($("tt-room-access").textContent).toBe("Unspecified");
    expect($("tt-room-equipment").textContent).toBe("Unspecified");
  });

  it("translates the access and equipment phrases the seeding writes", async () => {
    await setup("mode=room&faculty_id=f1&id=r4&date=2026-11-23");
    expect($("tt-room-access").textContent).toBe("Key from the porter");
    expect($("tt-room-equipment").textContent).toBe("10 PCs");
  });

  it("translates the other access phrase too", async () => {
    await setup("mode=room&faculty_id=f1&id=r5&date=2026-11-23");
    expect($("tt-room-access").textContent).toBe("Always open");
    expect($("tt-room-equipment").textContent).toBe("12 PCs");
  });

  it("shows the notes an admin wrote as they are (D-012)", async () => {
    await setup("mode=room&faculty_id=f1&id=r1&date=2026-11-23");
    expect($("tt-room-access").textContent).toBe("Cheia la portar, parterul");
    expect($("tt-room-equipment").textContent).toBe(
      "24 PC-uri, 10 osciloscoape",
    );
  });

  it("writes them again in the new language", async () => {
    await setup("mode=room&faculty_id=f1&id=r4&date=2026-11-23");
    window.UniSpaceI18n.setLanguage("ro");
    window.UniSpaceI18n.apply(document.body);
    document.dispatchEvent(new Event("unispace:langchange"));
    await flush();
    expect($("tt-room-access").textContent).toBe("Cheia la portar");
    expect($("tt-room-equipment").textContent).toBe("10 PC-uri");
    expect($("tt-room-projector").textContent).toBe("Da");
    expect($("tt-room-board").textContent).toBe("Tablă albă");
    window.UniSpaceI18n.setLanguage("en");
  });

  it("says unspecified when the room has no access notes", async () => {
    await setup("mode=room&faculty_id=f1&id=r2&date=2026-11-23");

    expect($("tt-room").hidden).toBe(false);
    expect($("tt-room-access").textContent).toBe("Unspecified");
  });

  it("is hidden for a group timetable", async () => {
    await setup("mode=group&faculty_id=f1&id=g1&date=2026-11-23");

    expect($("tt-body").hidden).toBe(false);
    expect($("tt-room").hidden).toBe(true);
  });
});
