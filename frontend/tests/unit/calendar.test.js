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

// Wednesday 16 December 2026, 10:00 local.
const NOW = new Date(2026, 11, 16, 10, 0);
const SEMESTER = { start_date: "2026-10-05", end_date: "2027-01-31" };
const LINK = {
  token: "tok123",
  url: "https://example.org/api/calendar/feed/tok123.ics",
};
const NEW_LINK = {
  token: "tok456",
  url: "https://example.org/api/calendar/feed/tok456.ics",
};

const $ = (id) => document.getElementById(id);
const chip = (period) =>
  document.querySelector(`[data-cal-period="${period}"]`);
const tabButton = (name) => document.querySelector(`[data-cal-tab="${name}"]`);

// Mounts the real calendar page and loads its scripts as the browser does.
async function setup({
  user = { id: "u1", study_formation_id: "g1" },
  semester = () => response(SEMESTER),
  token = () => response(LINK),
  regenerate = () => response(NEW_LINK),
  language = "en",
} = {}) {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(NOW);
  mountPage("pages/student/calendar.html");
  await loadI18n(language);
  window.UniSpaceAuth = { ready: Promise.resolve(user) };
  await loadScript("js/api.js");
  window.UniSpaceUI = { toast: vi.fn() };
  const fetch = stubFetch({
    "/api/calendar/semester": semester,
    "/api/calendar/ical-token": token,
    "/api/calendar/ical-token/regenerate": regenerate,
  });
  await loadScript("js/pages/calendar.js");
  await flush();
  return { fetch };
}

// Clicks Download and returns the address the browser was sent to (null when nothing was sent).
function download() {
  const sent = [];
  const click = vi
    .spyOn(HTMLAnchorElement.prototype, "click")
    .mockImplementation(function () {
      sent.push({ href: this.getAttribute("href"), name: this.download });
    });
  $("cal-download").click();
  click.mockRestore();
  return sent[0] || null;
}

function setDates(from, to) {
  $("cal-from").value = from;
  $("cal-to").value = to;
}

describe("calendar.js: export and subscribe", () => {
  beforeEach(() => {
    vi.resetModules();
  });

  afterEach(() => {
    vi.useRealTimers();
    delete window.UniSpaceAuth;
    delete window.UniSpaceUI;
  });

  describe("the Download tab", () => {
    it("starts on this week, Monday to Sunday, with bookings ticked", async () => {
      await setup();

      expect(chip("week").getAttribute("aria-pressed")).toBe("true");
      expect($("cal-range").textContent).toBe("Dec 14, 2026 – Dec 20, 2026");
      expect($("cal-bookings").checked).toBe(true);
      expect($("cal-custom").hidden).toBe(true);
      expect($("cal-panel-subscribe").hidden).toBe(true);
    });

    it("downloads this week, bookings included", async () => {
      await setup();

      expect(download()).toEqual({
        href: "/api/calendar/export.ics?start_date=2026-12-14&end_date=2026-12-20&include_bookings=true",
        name: "unispace-timetable.ics",
      });
      expect($("cal-error").hidden).toBe(true);
    });

    it("counts a Sunday in the week before", async () => {
      vi.useFakeTimers({ toFake: ["Date"] });
      await setup();
      vi.setSystemTime(new Date(2026, 11, 20, 10, 0));
      chip("month").click();
      chip("week").click();

      expect($("cal-range").textContent).toBe("Dec 14, 2026 – Dec 20, 2026");
    });

    it("downloads this month, without bookings when unticked", async () => {
      await setup();
      chip("month").click();
      $("cal-bookings").checked = false;

      expect(chip("month").getAttribute("aria-pressed")).toBe("true");
      expect(chip("week").getAttribute("aria-pressed")).toBe("false");
      expect(download().href).toBe(
        "/api/calendar/export.ics?start_date=2026-12-01&end_date=2026-12-31&include_bookings=false",
      );
    });

    it("downloads the current semester when one covers today", async () => {
      await setup();
      chip("semester").click();

      expect(chip("semester").disabled).toBe(false);
      expect(download().href).toBe(
        "/api/calendar/export.ics?start_date=2026-10-05&end_date=2027-01-31&include_bookings=true",
      );
    });

    it("switches the semester choice off when none covers today", async () => {
      await setup({
        semester: () => response({ start_date: null, end_date: null }),
      });

      expect(chip("semester").disabled).toBe(true);
      expect(chip("semester").title).toContain("No semester covers today");
    });

    it("also switches it off when the semester cannot be loaded", async () => {
      await setup({ semester: () => response({ detail: "x" }, 500) });

      expect(chip("semester").disabled).toBe(true);
    });

    it("takes custom dates from the two fields", async () => {
      await setup();
      chip("custom").click();
      setDates("2026-12-14", "2027-01-31");

      expect($("cal-custom").hidden).toBe(false);
      expect($("cal-range").textContent).toBe("");
      expect(download().href).toBe(
        "/api/calendar/export.ics?start_date=2026-12-14&end_date=2027-01-31&include_bookings=true",
      );
      chip("week").click();
      expect($("cal-custom").hidden).toBe(true);
    });

    it("explains a missing date, a reversed range and a range over a year", async () => {
      await setup();
      chip("custom").click();

      expect(download()).toBeNull();
      expect($("cal-error").hidden).toBe(false);
      expect($("cal-error").textContent).toBe("Choose both dates.");

      setDates("2026-12-20", "2026-12-14");
      expect(download()).toBeNull();
      expect($("cal-error").textContent).toBe(
        "The end date is before the start date.",
      );

      setDates("2026-01-01", "2027-01-02");
      expect(download()).toBeNull();
      expect($("cal-error").textContent).toBe("Ask for at most one year.");

      setDates("2026-01-01", "2026-12-31");
      expect(download()).not.toBeNull();
      expect($("cal-error").hidden).toBe(true);
    });

    it("clears an error when another period is chosen", async () => {
      await setup();
      chip("custom").click();
      download();
      expect($("cal-error").hidden).toBe(false);

      chip("week").click();

      expect($("cal-error").hidden).toBe(true);
    });

    it("asks for a group first when the student has not chosen one", async () => {
      await setup({ user: { id: "u1", study_formation_id: null } });

      expect(download()).toBeNull();
      expect($("cal-error").textContent).toContain("Choose your group first");
    });

    it("lets a professor download without a group", async () => {
      await setup({
        user: { id: "p1", role: "PROFESSOR", study_formation_id: null },
      });

      expect(download().href).toContain("/api/calendar/export.ics?start_date=");
      expect($("cal-error").hidden).toBe(true);
    });

    it("asks for a group when nobody is signed in", async () => {
      await setup({ user: null });

      expect(download()).toBeNull();
      expect($("cal-error").textContent).toContain("Choose your group first");
    });
  });

  describe("the Subscribe tab", () => {
    it("loads the link the first time the tab is opened, and only then", async () => {
      const { fetch } = await setup();
      const tokenCalls = () =>
        fetch.mock.calls.filter((c) => c[0] === "/api/calendar/ical-token");
      expect(tokenCalls()).toHaveLength(0);

      tabButton("subscribe").click();
      await flush();

      expect($("cal-panel-subscribe").hidden).toBe(false);
      expect($("cal-panel-download").hidden).toBe(true);
      expect(tabButton("subscribe").getAttribute("aria-selected")).toBe("true");
      expect($("cal-url").value).toBe(LINK.url);
      expect($("cal-url-field").hidden).toBe(false);
      expect($("cal-regenerate").hidden).toBe(false);
      expect($("cal-sub-status").textContent).toBe("");

      tabButton("download").click();
      tabButton("subscribe").click();
      await flush();
      expect(tokenCalls()).toHaveLength(1);
      expect($("cal-panel-download").hidden).toBe(true);
    });

    it("shows a loading note while the link is on its way", async () => {
      const held = deferred();
      await setup({ token: () => held.promise });

      tabButton("subscribe").click();
      expect($("cal-sub-status").textContent).toBe("Loading your link…");
      tabButton("download").click();
      tabButton("subscribe").click();

      held.resolve(response(LINK));
      await flush();
      expect($("cal-url").value).toBe(LINK.url);
    });

    it("says so when the link cannot be loaded, and tries again on the next visit", async () => {
      let fail = true;
      await setup({
        token: () => (fail ? response({ detail: "x" }, 500) : response(LINK)),
      });

      tabButton("subscribe").click();
      await flush();
      expect($("cal-sub-status").className).toBe("notice notice--error");
      expect($("cal-sub-status").textContent).toContain("could not be loaded");
      expect($("cal-url-field").hidden).toBe(true);

      fail = false;
      tabButton("download").click();
      tabButton("subscribe").click();
      await flush();
      expect($("cal-url").value).toBe(LINK.url);
      expect($("cal-sub-status").className).toBe("muted");
    });

    it("asks before making a new link, and keeps the old one when told to", async () => {
      const { fetch } = await setup();
      tabButton("subscribe").click();
      await flush();
      expect($("cal-confirm").hidden).toBe(true);

      $("cal-regenerate").click();
      expect($("cal-confirm").hidden).toBe(false);
      $("cal-confirm-no").click();

      expect($("cal-confirm").hidden).toBe(true);
      expect($("cal-url").value).toBe(LINK.url);
      expect(fetch.mock.calls.some((c) => c[0].endsWith("/regenerate"))).toBe(
        false,
      );
    });

    it("makes a new link when confirmed", async () => {
      const { fetch } = await setup();
      tabButton("subscribe").click();
      await flush();
      $("cal-regenerate").click();

      $("cal-confirm-yes").click();
      await flush();

      const call = fetch.mock.calls.find((c) => c[0].endsWith("/regenerate"));
      expect(call[1].method).toBe("POST");
      expect($("cal-confirm").hidden).toBe(true);
      expect($("cal-url").value).toBe(NEW_LINK.url);
      expect(window.UniSpaceUI.toast).toHaveBeenCalledWith(
        "A new link was made",
      );
    });

    it("keeps the old link and says so when making a new one fails", async () => {
      await setup({ regenerate: () => response({ detail: "x" }, 500) });
      tabButton("subscribe").click();
      await flush();
      $("cal-regenerate").click();

      $("cal-confirm-yes").click();
      await flush();

      expect($("cal-url").value).toBe(LINK.url);
      expect($("cal-sub-status").className).toBe("notice notice--error");
      expect(window.UniSpaceUI.toast).not.toHaveBeenCalled();
    });
  });

  describe("language", () => {
    it("writes the range, the error and the link note again in the new language", async () => {
      await setup({ token: () => response({ detail: "x" }, 500) });
      chip("custom").click();
      download();
      tabButton("subscribe").click();
      await flush();

      window.UniSpaceI18n.setLanguage("ro");
      document.dispatchEvent(new Event("unispace:langchange"));

      expect($("cal-error").textContent).toBe("Alege ambele date.");
      expect($("cal-sub-status").textContent).toContain(
        "Linkul nu a putut fi încărcat",
      );
      chip("week").click();
      expect($("cal-range").textContent).toContain("2026");
      window.UniSpaceI18n.setLanguage("en");
    });
  });

  it("does nothing on a page without the calendar panels", async () => {
    document.body.innerHTML = "";
    await loadI18n("en");
    await loadScript("js/api.js");
    await loadScript("js/pages/calendar.js");
  });
});
