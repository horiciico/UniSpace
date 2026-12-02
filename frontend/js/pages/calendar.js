/*
 * Calendar page (C-013): the student's timetable in a calendar app. Two tabs.
 *
 * Download: a period (this week, this month, the current semester, or two dates) and whether to
 * include the user's own room bookings. The file comes from GET /api/calendar/export.ics, opened
 * as a download. The checks the backend makes too (a group chosen, the dates in order, at most a
 * year) are made here first, so a mistake is explained on the page and not as a bare error.
 *
 * Subscribe: the user's personal feed address (made the first time it is asked for), with a copy
 * button (components/toast.js) and a new-link button that asks first, because the old link stops
 * working at once (D-040).
 *
 * Dates here are local calendar dates written as YYYY-MM-DD. Names and dates from the backend are
 * shown as they arrive (D-012); the words around them come from the dictionaries.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;

  var panels = {
    download: document.getElementById("cal-panel-download"),
    subscribe: document.getElementById("cal-panel-subscribe"),
  };
  if (!panels.download) return;
  var rangeText = document.getElementById("cal-range");
  var customBox = document.getElementById("cal-custom");
  var fromInput = /** @type {HTMLInputElement} */ (
    document.getElementById("cal-from")
  );
  var toInput = /** @type {HTMLInputElement} */ (
    document.getElementById("cal-to")
  );
  var bookingsBox = /** @type {HTMLInputElement} */ (
    document.getElementById("cal-bookings")
  );
  var errorBox = document.getElementById("cal-error");
  var semesterChip = /** @type {HTMLButtonElement} */ (
    document.querySelector('[data-cal-period="semester"]')
  );
  var subStatus = document.getElementById("cal-sub-status");
  var urlField = document.getElementById("cal-url-field");
  var urlInput = /** @type {HTMLInputElement} */ (
    document.getElementById("cal-url")
  );
  var regenerateButton = document.getElementById("cal-regenerate");
  var confirmBox = document.getElementById("cal-confirm");

  var MAX_DAYS = 366;
  var LINK_TEXT = {
    loading: "calendar.linkLoading",
    error: "calendar.linkError",
  };
  var state = {
    period: "week",
    semester: null, // { start_date, end_date } once known, else null
    user: null,
    error: null, // the dictionary key of the message under the Download form
    linkLoaded: false,
    linkStatus: null, // "loading" | "error" | null
  };

  function all(selector) {
    return /** @type {NodeListOf<HTMLElement>} */ (
      document.querySelectorAll(selector)
    );
  }

  function pad(number) {
    return String(number).padStart(2, "0");
  }

  function iso(date) {
    return (
      date.getFullYear() +
      "-" +
      pad(date.getMonth() + 1) +
      "-" +
      pad(date.getDate())
    );
  }

  function parse(text) {
    var parts = text.split("-").map(Number);
    return new Date(parts[0], parts[1] - 1, parts[2]);
  }

  // Monday to Sunday of the week that contains the day (a Sunday belongs to the week before).
  function weekOf(today) {
    var monday = new Date(
      today.getFullYear(),
      today.getMonth(),
      today.getDate() - ((today.getDay() + 6) % 7),
    );
    var sunday = new Date(
      monday.getFullYear(),
      monday.getMonth(),
      monday.getDate() + 6,
    );
    return { from: iso(monday), to: iso(sunday) };
  }

  // The first and last day (YYYY-MM-DD) of the chosen period.
  function range() {
    var today = new Date();
    if (state.period === "week") return weekOf(today);
    if (state.period === "month") {
      return {
        from: iso(new Date(today.getFullYear(), today.getMonth(), 1)),
        to: iso(new Date(today.getFullYear(), today.getMonth() + 1, 0)),
      };
    }
    if (state.period === "semester") {
      return { from: state.semester.start_date, to: state.semester.end_date };
    }
    return { from: fromInput.value, to: toInput.value };
  }

  function formatDay(text) {
    return parse(text).toLocaleDateString(window.UniSpaceI18n.current(), {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  }

  function renderRange() {
    var custom = state.period === "custom";
    customBox.hidden = !custom;
    if (custom) {
      rangeText.textContent = "";
      return;
    }
    var found = range();
    rangeText.textContent = t("calendar.range", {
      from: formatDay(found.from),
      to: formatDay(found.to),
    });
  }

  function renderSemesterChip() {
    semesterChip.disabled = state.semester === null;
    semesterChip.title =
      state.semester === null ? t("calendar.noSemester") : "";
  }

  function renderError() {
    errorBox.hidden = state.error === null;
    errorBox.textContent = state.error === null ? "" : t(state.error);
  }

  function renderPeriod() {
    all("[data-cal-period]").forEach((chip) => {
      chip.setAttribute(
        "aria-pressed",
        String(chip.dataset.calPeriod === state.period),
      );
    });
    renderRange();
    renderSemesterChip();
  }

  function renderLink() {
    subStatus.className =
      state.linkStatus === "error" ? "notice notice--error" : "muted";
    subStatus.textContent = LINK_TEXT[state.linkStatus]
      ? t(LINK_TEXT[state.linkStatus])
      : "";
  }

  function showLink(link) {
    urlInput.value = link.url;
    urlField.hidden = false;
    regenerateButton.hidden = false;
    state.linkLoaded = true;
    state.linkStatus = null;
    renderLink();
  }

  function loadLink() {
    state.linkStatus = "loading";
    renderLink();
    return api
      .calendarToken()
      .then(showLink)
      .catch(() => {
        state.linkStatus = "error";
        renderLink();
      });
  }

  function selectTab(name) {
    all("[data-cal-tab]").forEach((tab) => {
      tab.setAttribute("aria-selected", String(tab.dataset.calTab === name));
    });
    panels.download.hidden = name !== "download";
    panels.subscribe.hidden = name !== "subscribe";
    if (
      name === "subscribe" &&
      !state.linkLoaded &&
      state.linkStatus !== "loading"
    ) {
      loadLink();
    }
  }

  // The message to show for the chosen period, or null when it can be downloaded.
  function problem(found) {
    // A professor's file holds the classes they teach, so they need no group.
    var teaches = state.user && state.user.role === "PROFESSOR";
    if (!teaches && !(state.user && state.user.study_formation_id))
      return "calendar.errNoGroup";
    if (!found.from || !found.to) return "calendar.errMissing";
    if (found.to < found.from) return "calendar.errOrder";
    var days =
      (parse(found.to).getTime() - parse(found.from).getTime()) / 86400000;
    return days >= MAX_DAYS ? "calendar.errTooLong" : null;
  }

  function download() {
    var found = range();
    state.error = problem(found);
    renderError();
    if (state.error) return;
    var link = document.createElement("a");
    link.href =
      "/api/calendar/export.ics?start_date=" +
      found.from +
      "&end_date=" +
      found.to +
      "&include_bookings=" +
      bookingsBox.checked;
    link.download = "unispace-timetable.ics";
    document.body.appendChild(link);
    link.click();
    link.remove();
  }

  function regenerate() {
    confirmBox.hidden = true;
    api
      .regenerateCalendarToken()
      .then((link) => {
        showLink(link);
        window.UniSpaceUI.toast(t("calendar.regenerated"));
      })
      .catch(() => {
        state.linkStatus = "error";
        renderLink();
      });
  }

  all("[data-cal-tab]").forEach((tab) => {
    tab.addEventListener("click", () => selectTab(tab.dataset.calTab));
  });
  all("[data-cal-period]").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.period = chip.dataset.calPeriod;
      state.error = null;
      renderPeriod();
      renderError();
    });
  });
  document.getElementById("cal-download").addEventListener("click", download);
  regenerateButton.addEventListener("click", () => {
    confirmBox.hidden = false;
  });
  document
    .getElementById("cal-confirm-yes")
    .addEventListener("click", regenerate);
  document.getElementById("cal-confirm-no").addEventListener("click", () => {
    confirmBox.hidden = true;
  });
  document.addEventListener("unispace:langchange", () => {
    renderRange();
    renderSemesterChip();
    renderError();
    renderLink();
  });

  renderPeriod();
  window.UniSpaceAuth.ready.then((user) => {
    state.user = user;
  });
  api
    .calendarSemester()
    .then((semester) => {
      state.semester = semester.start_date ? semester : null;
      renderSemesterChip();
    })
    .catch(() => {});
})();
