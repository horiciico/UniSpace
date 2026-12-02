/*
 * Orar (timetable) page. The tabs choose what to show (group, professor or room), the
 * faculty narrows the list, and the entity input (with a datalist) picks one. The week comes
 * from /api/schedule and is drawn by grid.js. The selection is kept in the URL, so
 * /timetable?mode=room&faculty_id=...&id=... opens a room (from the free-rooms page).
 * Names and times from the backend are shown as they arrive (D-012).
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;
  var grid = window.UniSpaceGrid;

  var gridElement = document.getElementById("tt-grid");
  if (!gridElement) return;
  var body = document.getElementById("tt-body");
  var emptyNote = document.getElementById("tt-empty");
  var statusLine = document.getElementById("tt-status");
  var facultySelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("tt-faculty")
  );
  var entityInput = /** @type {HTMLInputElement} */ (
    document.getElementById("tt-entity")
  );
  var entityLabel = document.getElementById("tt-entity-label");
  var entityList = document.getElementById("entity-list");
  var weekLabel = document.getElementById("tt-week-label");
  var dialog = /** @type {HTMLDialogElement} */ (
    document.getElementById("tt-dialog")
  );
  var tabs = document.querySelectorAll("[role='tab'][data-mode]");
  var bookHint = document.getElementById("tt-hint");
  var roomBox = document.getElementById("tt-room");
  var roomAccess = document.getElementById("tt-room-access");
  var roomCapacity = document.getElementById("tt-room-capacity");
  var roomProjector = document.getElementById("tt-room-projector");
  var roomBoard = document.getElementById("tt-room-board");
  var roomEquipment = document.getElementById("tt-room-equipment");

  // The board labels: literal keys, so the key check reads them.
  var BOARD_KEYS = {
    whiteboard: "rooms.boardWhiteboard",
    blackboard: "rooms.boardBlackboard",
    smartboard: "rooms.boardSmartboard",
    none: "rooms.boardNone",
  };
  var mineTab = document.getElementById("tt-tab-mine");
  var facultyField = document.getElementById("tt-filter-faculty");
  var entityField = document.getElementById("tt-filter-entity");
  var unlinkedNote = document.getElementById("tt-unlinked");
  var noGroupNote = document.getElementById("tt-no-group");
  var mineLine = document.getElementById("tt-mine-line");
  var moveBar = document.getElementById("tt-move-bar");
  var moveButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("tt-move")
  );
  var examButton = document.getElementById("tt-exam");
  var scheduleButton = document.getElementById("tt-schedule");
  var periodNote = document.getElementById("tt-period");
  var notices = document.getElementById("tt-notices");
  var noticesList = document.getElementById("tt-notices-list");
  var periodPill = document.getElementById("tt-period-pill");
  var periodText = document.getElementById("tt-period-text");
  var periodMore = document.getElementById("tt-period-more");

  var ENTITY_LABEL_KEYS = {
    group: "timetable.entityGroup",
    professor: "timetable.entityProfessor",
    room: "timetable.entityRoom",
  };
  var PARITY_KEYS = {
    ALL: "timetable.parityAll",
    ODD: "timetable.parityOdd",
    EVEN: "timetable.parityEven",
  };
  var DAY_KEYS = [
    "day.mon",
    "day.tue",
    "day.wed",
    "day.thu",
    "day.fri",
    "day.sat",
    "day.sun",
  ];
  // The banner of a week that is not a teaching week (D-027): the pill, the pill class, the text
  // when every day has the type, and the text that names the days when only some do.
  var PERIOD_BANNERS = {
    EXAM_SESSION: {
      pill: "timetable.periodExamPill",
      pillClass: "pill pill--pending",
      text: "timetable.periodExamText",
      partText: "timetable.periodExamPartText",
      facultyText: "timetable.periodExamFaculty",
    },
    HOLIDAY: {
      pill: "timetable.periodHolidayPill",
      pillClass: "pill pill--busy",
      text: "timetable.periodHolidayText",
      partText: "timetable.periodHolidayPartText",
      facultyText: "timetable.periodHolidayFaculty",
    },
  };
  var KIND_KEYS = {
    COURSE: "kind.course",
    SEMINAR: "kind.seminar",
    LAB: "kind.lab",
    EXAM: "kind.exam",
    RESERVATION: "kind.reservation",
    BOOKING: "kind.booking",
  };

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function isoDate(date) {
    return (
      date.getFullYear() +
      "-" +
      pad(date.getMonth() + 1) +
      "-" +
      pad(date.getDate())
    );
  }

  function parseIso(text) {
    var parts = text.split("-");
    return new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2]));
  }

  function addDays(date, days) {
    return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
  }

  // Monday of the week that contains the date (Sunday belongs to the week before).
  function mondayOf(date) {
    return addDays(date, -((date.getDay() + 6) % 7));
  }

  function locale() {
    return window.UniSpaceI18n.current() === "ro" ? "ro-RO" : "en-GB";
  }

  var params = new URLSearchParams(window.location.search);
  var state = {
    mode: ENTITY_LABEL_KEYS[params.get("mode")] ? params.get("mode") : "group",
    facultyId: params.get("faculty_id") || "",
    urlEntityId: params.get("id") || "",
    faculties: [],
    entities: [],
    entity: null,
    monday: mondayOf(
      /^\d{4}-\d{2}-\d{2}$/.test(params.get("date") || "")
        ? parseIso(params.get("date"))
        : new Date(),
    ),
    week: null,
    // The academic periods (C-010). Empty until loaded, or when they cannot be: every week is then
    // a teaching week.
    periods: [],
    // The faculties of the professor's courses, for "Orarul meu" (C-009).
    mineFaculties: [],
    // True once "Orarul meu" has loaded for an account linked to a professor.
    linked: false,
    items: null,
    statusKey: "",
    statusError: false,
    requestNumber: 0,
    noticeRequest: 0,
    entityRequestNumber: 0,
    // "Orarul meu" (mode mine) is for professors only: the tab shows once the role is known,
    // and a link that asks for it opens it only for a professor (wantMine).
    wantMine: params.get("mode") === "mine",
    canMine: false,
    // The signed-in role, once known. "Orarul meu" is the professor's own classes, or, for a
    // student, the week of the group saved on their account (mineGroup).
    role: "",
    mineGroup: null, // { id, facultyId }
    noGroup: false, // a student with no saved group
    mineGroupLabel: "", // the group's name, once its week is loaded
    unlinked: false,
  };

  function setStatus(key, isError) {
    state.statusKey = key;
    state.statusError = Boolean(isError);
    statusLine.textContent = key ? t(key) : "";
    statusLine.className = state.statusError ? "notice notice--error" : "muted";
  }

  function renderWeek() {
    var sunday = addDays(state.monday, 6);
    var format = new Intl.DateTimeFormat(locale(), {
      day: "numeric",
      month: "short",
    });
    var range = format.format(state.monday) + " – " + format.format(sunday);
    if (state.week && state.week.number) {
      const parity = t(PARITY_KEYS[state.week.parity] || "timetable.parityAll");
      weekLabel.textContent =
        range +
        " · " +
        t("timetable.weekLabel", { n: state.week.number, parity: parity });
    } else {
      weekLabel.textContent = range;
    }
    renderPeriod();
  }

  // The faculties whose calendar the view follows (D-028): the professor's in "Orarul meu", the
  // room's in the room view, otherwise the selected one. "" is no faculty: only the periods of
  // all faculties count.
  function viewFaculties() {
    if (state.mode === "mine")
      return state.mineFaculties.length ? state.mineFaculties : [{ id: "" }];
    if (state.mode === "room" && state.entity)
      return [{ id: state.entity.facultyId || "" }];
    return [{ id: state.facultyId }];
  }

  // The week for each of those faculties, and what the grid shows: hourly when any of them is in
  // an exam session; a day has a type only when all of them agree on it.
  function weekInfo() {
    var weeks = viewFaculties().map((faculty) =>
      Object.assign(
        { name: faculty.name },
        window.UniSpaceModules.weekInfo(
          state.periods,
          isoDate(state.monday),
          faculty.id,
        ),
      ),
    );
    var days = weeks[0].days.map((type, index) =>
      weeks.every((week) => week.days[index] === type) ? type : "TEACHING",
    );
    return { weeks: weeks, days: days, hourly: weeks.some((w) => w.hourly) };
  }

  function dayNames(days, type) {
    return DAY_KEYS.filter((_, index) => days[index] === type)
      .map((key) => t(key))
      .join(", ");
  }

  // The banner lines. When the faculties share the week, one line as for a single faculty;
  // otherwise one line for each faculty and each type it has this week.
  function bannerLines(info) {
    var first = info.weeks[0];
    if (info.weeks.every((week) => week.days.join() === first.days.join())) {
      const banner = PERIOD_BANNERS[first.type];
      if (!banner) return [];
      const whole = first.days.every((type) => type === first.type);
      const text = whole
        ? t(banner.text)
        : t(banner.partText, { days: dayNames(first.days, first.type) });
      return [{ banner: banner, text: text }];
    }
    var lines = [];
    info.weeks.forEach((week) => {
      Object.keys(PERIOD_BANNERS).forEach((type) => {
        if (week.days.indexOf(type) === -1) return;
        const banner = PERIOD_BANNERS[type];
        lines.push({
          banner: banner,
          text: t(banner.facultyText, {
            faculty: week.name,
            days: dayNames(week.days, type),
          }),
        });
      });
    });
    return lines;
  }

  function extraLine(line) {
    var paragraph = document.createElement("p");
    paragraph.className = "m-0 mt-3";
    var pill = document.createElement("span");
    pill.className = line.banner.pillClass;
    pill.textContent = t(line.banner.pill);
    var text = document.createElement("span");
    text.textContent = line.text;
    paragraph.append(pill, " ", text);
    return paragraph;
  }

  function nextSession() {
    return window.UniSpaceModules.nextExamSession(
      state.periods,
      isoDate(new Date()),
      viewFaculties().map((faculty) => faculty.id),
    );
  }

  // The banner for an exam-session or holiday week, and the "Sesiune" jump while a current or
  // upcoming exam session exists.
  function renderPeriod() {
    var lines = bannerLines(weekInfo());
    periodNote.hidden = !lines.length;
    periodMore.textContent = "";
    if (lines.length) {
      periodPill.className = lines[0].banner.pillClass;
      periodPill.textContent = t(lines[0].banner.pill);
      periodText.textContent = lines[0].text;
      lines.slice(1).forEach((line) => {
        periodMore.appendChild(extraLine(line));
      });
    }
    examButton.hidden = !nextSession();
  }

  function renderEntityLabel() {
    if (state.mode === "mine") return; // the filters are hidden in this view
    entityLabel.textContent = t(ENTITY_LABEL_KEYS[state.mode]);
  }

  // The faculty and entity filters, and the move button, belong to the views that pick an entity
  // or to "Orarul meu" only. The unlinked notice shows in "Orarul meu" for an unlinked account.
  function renderMineControls() {
    var mine = state.mode === "mine";
    facultyField.hidden = mine;
    entityField.hidden = mine;
    moveBar.hidden = !(mine && state.role === "PROFESSOR");
    moveButton.disabled = state.unlinked;
    scheduleButton.hidden = !state.linked;
    unlinkedNote.hidden = !(mine && state.unlinked);
    noGroupNote.hidden = !(mine && state.noGroup);
    renderMineLine();
  }

  // "Showing group X · Faculty" above a student's own week. The faculty is left out until its name
  // is known.
  function renderMineLine() {
    var show = state.mode === "mine" && !!state.mineGroupLabel;
    mineLine.hidden = !show;
    if (!show) return;
    var faculty = state.faculties.filter(
      (item) => item.id === state.mineGroup.facultyId,
    )[0];
    mineLine.textContent =
      t("timetable.mineShowing", { group: state.mineGroupLabel }) +
      (faculty ? " · " + faculty.name : "");
  }

  function renderTabs() {
    tabs.forEach((tab) => {
      tab.setAttribute(
        "aria-selected",
        String(tab.getAttribute("data-mode") === state.mode),
      );
    });
  }

  function populateFaculties() {
    var chosen = state.facultyId;
    if (chosen === "campus" && state.mode !== "room") chosen = "";
    facultySelect.textContent = "";
    var placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = t("timetable.chooseFaculty");
    facultySelect.appendChild(placeholder);
    if (state.mode === "room") {
      const campus = document.createElement("option");
      campus.value = "campus";
      campus.textContent = t("common.campus");
      facultySelect.appendChild(campus);
    }
    state.faculties.forEach((faculty) => {
      var option = document.createElement("option");
      option.value = faculty.id;
      option.textContent = faculty.name;
      facultySelect.appendChild(option);
    });
    facultySelect.value = chosen;
    state.facultyId = facultySelect.value;
  }

  function showEmpty() {
    body.hidden = true;
    emptyNote.hidden = false;
  }

  // Notes are free text an admin wrote and are shown as written (D-012), except the three phrases
  // the room seeding writes ("Mereu deschisă", "Cheia la portar", "N PC-uri"): those are translated.
  var NOTE_KEYS = {
    "Mereu deschisă": "rooms.noteAlwaysOpen",
    "Cheia la portar": "rooms.notePorterKey",
  };

  function noteText(text) {
    if (!text) return t("rooms.unspecified");
    if (NOTE_KEYS[text]) return t(NOTE_KEYS[text]);
    var pcs = /^(\d+) PC-uri$/.exec(text);
    return pcs ? t("rooms.notePcs", { n: pcs[1] }) : text;
  }

  // The room's description above the timetable (room view only): seats, projector, boards, access
  // and equipment notes, as the admin set them (C-003). Anything not set reads "Unspecified".
  function renderRoomDescription() {
    roomBox.hidden = state.mode !== "room";
    if (state.mode !== "room") return;
    var room = state.entity;
    var unspecified = t("rooms.unspecified");
    roomCapacity.textContent =
      room.capacity === null ? t("rooms.seatsUnknown") : String(room.capacity);
    if (room.hasProjector === null) {
      roomProjector.textContent = unspecified;
    } else {
      roomProjector.textContent = room.hasProjector
        ? t("rooms.yes")
        : t("rooms.no");
    }
    roomBoard.textContent = room.boardTypes.length
      ? room.boardTypes.map((kind) => t(BOARD_KEYS[kind])).join(", ")
      : unspecified;
    roomAccess.textContent = noteText(room.accessNotes);
    roomEquipment.textContent = noteText(room.equipmentNotes);
  }

  function showBody() {
    emptyNote.hidden = true;
    body.hidden = false;
  }

  function fillEntityList() {
    entityList.textContent = "";
    state.entities.forEach((entity) => {
      var option = document.createElement("option");
      option.value = entity.name;
      entityList.appendChild(option);
    });
  }

  // Loads the groups, professors or rooms of the faculty into the datalist.
  function loadEntities() {
    if (state.mode === "mine") return Promise.resolve(); // nothing to pick in this view
    var request = ++state.entityRequestNumber;
    entityInput.disabled = !state.facultyId;
    // Drop the previous list at once, so the datalist never offers the old tab's names.
    state.entities = [];
    fillEntityList();
    if (!state.facultyId) return Promise.resolve();
    var source;
    if (state.mode === "group") {
      source = api
        .groups(state.facultyId)
        .then((rows) => rows.map((row) => ({ id: row.id, name: row.name })));
    } else if (state.mode === "professor") {
      source = api
        .professors(state.facultyId)
        .then((rows) => rows.map((row) => ({ id: row.name, name: row.name })));
    } else {
      // A room that cannot be booked stays in the list, but its free modules are not clickable.
      source = api.classrooms(state.facultyId).then((rows) =>
        rows.map((row) => ({
          id: row.id,
          name: row.name,
          bookable: row.is_bookable,
          facultyId: row.faculty_id,
          capacity: row.capacity,
          hasProjector: row.has_projector,
          boardTypes: row.board_types,
          accessNotes: row.access_notes,
          equipmentNotes: row.equipment_notes,
        })),
      );
    }
    return source
      .then((entities) => {
        if (request !== state.entityRequestNumber) return;
        state.entities = entities;
        fillEntityList();
      })
      .catch(() => {
        if (request !== state.entityRequestNumber) return;
        state.entities = [];
        fillEntityList();
        setStatus("timetable.error", true);
      });
  }

  function findEntity(name) {
    for (let i = 0; i < state.entities.length; i++) {
      if (state.entities[i].name === name) return state.entities[i];
    }
    return null;
  }

  function updateUrl() {
    var search = new URLSearchParams();
    search.set("mode", state.mode);
    if (state.facultyId) search.set("faculty_id", state.facultyId);
    if (state.entity) search.set("id", state.entity.id);
    search.set("date", isoDate(state.monday));
    window.history.replaceState(null, "", "?" + search.toString());
  }

  function scheduleParams() {
    var values = { date: isoDate(state.monday) };
    // The faculty picks the planning unit to draw ("campus" is not a faculty id: none is sent).
    if (state.facultyId && state.facultyId !== "campus")
      values.faculty_id = state.facultyId;
    if (state.mode === "group") values.group_id = state.entity.id;
    else if (state.mode === "professor") values.professor = state.entity.name;
    else values.room_id = state.entity.id;
    return values;
  }

  // "Orarul meu": the signed-in professor's own week (C-009). An unlinked account gets the notice
  // and no grid; the move button stays disabled.
  function hideBody() {
    body.hidden = true;
    emptyNote.hidden = true;
  }

  // The announcements dated in the shown week, above the grid: for the viewed group, or for the
  // professor's own week. Other views have none. A failure leaves the notice hidden.
  var NOTICE_KINDS = {
    note: "announce.kindNote",
    cancelled: "announce.kindCancelled",
    room_changed: "announce.kindRoomChanged",
    moved: "announce.kindMoved",
    exam: "announce.kindExam",
  };

  function loadNotices() {
    var request = ++state.noticeRequest;
    notices.hidden = true;
    var params = {
      date_from: isoDate(state.monday),
      date_to: isoDate(addDays(state.monday, 6)),
    };
    if (state.mode === "group") params.group_id = state.entity.id;
    else if (state.mode === "mine" && state.role === "STUDENT")
      params.group_id = state.mineGroup.id;
    else if (state.mode !== "mine") return;
    api
      .announcements(params)
      .then((items) => {
        if (request !== state.noticeRequest || !items.length) return;
        noticesList.textContent = "";
        items.forEach((item) => {
          var row = document.createElement("li");
          var head = document.createElement("span");
          var pill = document.createElement("span");
          pill.className = "pill";
          pill.textContent = t(NOTICE_KINDS[item.kind]);
          var title = document.createElement("strong");
          title.textContent = item.title;
          head.append(pill, " ", title);
          var when = document.createElement("span");
          when.className = "muted";
          when.textContent = [
            parseIso(item.event_date).toLocaleDateString(locale(), {
              weekday: "short",
              day: "numeric",
              month: "short",
            }),
            item.groups.join(", "),
          ]
            .filter(Boolean)
            .join(" · ");
          row.append(head, when);
          noticesList.appendChild(row);
        });
        notices.hidden = false;
      })
      .catch(() => {});
  }

  // A student's own week: the group saved on their account, drawn as in the group view. With no
  // saved group nothing is asked and the page points to Profile.
  function loadStudentMine() {
    state.noGroup = !state.mineGroup.id;
    state.mineGroupLabel = "";
    state.mineFaculties = state.mineGroup.facultyId
      ? [{ id: state.mineGroup.facultyId }]
      : [];
    renderWeek();
    renderMineControls();
    if (state.noGroup) {
      setStatus("");
      hideBody();
      return;
    }
    var request = ++state.requestNumber;
    setStatus("timetable.loading");
    var params = { date: isoDate(state.monday), group_id: state.mineGroup.id };
    if (state.mineGroup.facultyId)
      params.faculty_id = state.mineGroup.facultyId;
    api
      .schedule(params)
      .then((data) => {
        if (request !== state.requestNumber) return;
        state.items = data.items;
        state.week = { number: data.week_number, parity: data.parity };
        state.mineGroupLabel = data.entity_label;
        renderWeek();
        renderMineLine();
        setStatus(data.items.length ? "" : "timetable.noItems");
        drawGrid();
        showBody();
        loadNotices();
      })
      .catch(() => {
        if (request !== state.requestNumber) return;
        state.items = null;
        renderWeek();
        setStatus("timetable.error", true);
        hideBody();
      });
  }

  function loadMine() {
    if (state.role === "STUDENT") return loadStudentMine();
    var request = ++state.requestNumber;
    setStatus("timetable.loading");
    api
      .professorTimetable(isoDate(state.monday))
      .then((data) => {
        if (request !== state.requestNumber) return;
        state.unlinked = !data.linked;
        state.linked = data.linked;
        state.mineFaculties = data.faculties || [];
        state.week = null;
        renderWeek();
        renderMineControls();
        if (!data.linked) {
          setStatus("");
          hideBody();
          return;
        }
        state.items = data.activities;
        setStatus(data.activities.length ? "" : "timetable.noItems");
        drawGrid();
        showBody();
        loadNotices();
      })
      .catch(() => {
        if (request !== state.requestNumber) return;
        state.items = null;
        renderWeek();
        setStatus("timetable.error", true);
        hideBody();
      });
  }

  function loadSchedule() {
    if (state.mode === "mine") return loadMine();
    if (!state.entity) {
      state.items = null;
      state.week = null;
      renderWeek();
      setStatus("");
      showEmpty();
      return;
    }
    var request = ++state.requestNumber;
    setStatus("timetable.loading");
    api
      .schedule(scheduleParams())
      .then((data) => {
        if (request !== state.requestNumber) return;
        state.items = data.items;
        state.week = { number: data.week_number, parity: data.parity };
        renderWeek();
        setStatus(data.items.length ? "" : "timetable.noItems");
        drawGrid();
        renderRoomDescription();
        showBody();
        loadNotices();
      })
      .catch((error) => {
        if (request !== state.requestNumber) return;
        state.items = null;
        renderWeek();
        setStatus(
          error.status === 404 ? "timetable.notFound" : "timetable.error",
          true,
        );
        showEmpty();
      });
  }

  // The free slots of a bookable room, for each day of the week: the modules of a teaching day, or
  // the hours of an exam-session day (D-027), that no activity covers. The day decides, not the
  // week: a mixed week has both on its hourly grid. A slot that has started is shown but
  // disabled. A holiday has none. Each one opens the Bookings page.
  // The free blocks of the day that can be booked: each module, or, in an exam session, each whole
  // hour. A half-hour time is chosen on the Bookings page (D-030).
  function freeBlocks(type, dayIndex) {
    var modules = window.UniSpaceModules;
    var list = type === "EXAM_SESSION" ? modules.hourRows : modules.list;
    return list.filter(
      (block) =>
        !state.items.some(
          (item) =>
            Number(item.day_of_week) === dayIndex + 1 &&
            grid.toMinutes(item.start_time) < block.endMin &&
            grid.toMinutes(item.end_time) > block.startMin,
        ),
    );
  }

  function freeSlots() {
    if (state.mode !== "room" || !state.entity || !state.entity.bookable)
      return [];
    var now = new Date();
    var slots = [];
    var info = weekInfo();
    DAY_KEYS.forEach((dayKey, dayIndex) => {
      if (info.days[dayIndex] === "HOLIDAY") return;
      var date = addDays(state.monday, dayIndex);
      var iso = isoDate(date);
      freeBlocks(info.days[dayIndex], dayIndex).forEach((module) => {
        var opens = new Date(
          date.getFullYear(),
          date.getMonth(),
          date.getDate(),
          Math.floor(module.startMin / 60),
          module.startMin % 60,
        );
        var range = module.start + "–" + module.end;
        slots.push({
          day_of_week: dayIndex + 1,
          startMin: module.startMin,
          endMin: module.endMin,
          disabled: opens <= now,
          label: t("bookings.bookSlotShort"),
          ariaLabel:
            opens <= now
              ? t("bookings.slotPast")
              : t("bookings.bookSlotAria", { range: range, day: t(dayKey) }),
          onClick: () => {
            window.location.assign(
              window.UniSpaceBookings.link({
                faculty_id: state.facultyId,
                room: state.entity.id,
                date: iso,
                start: module.start,
                end: module.end,
              }),
            );
          },
        });
      });
    });
    return slots;
  }

  // Callers draw only when there are items. The helper line shows for a bookable room only.
  function drawGrid() {
    var info = weekInfo();
    grid.render(gridElement, state.items, openDetails, freeSlots(), {
      hourly: info.hourly,
      holidays: info.days.map((type) => type === "HOLIDAY"),
    });
    bookHint.hidden = !(
      state.mode === "room" &&
      state.entity &&
      state.entity.bookable
    );
  }

  function openDetails(item) {
    var fill = (id, text) => {
      document.getElementById(id).textContent = text;
    };
    var kind = KIND_KEYS[item.activity_type]
      ? t(KIND_KEYS[item.activity_type])
      : item.activity_type;
    var day = new Intl.DateTimeFormat(locale(), {
      weekday: "long",
      day: "numeric",
      month: "long",
    }).format(parseIso(item.date));
    fill("tt-d-title", item.title);
    fill("tt-d-kind", kind);
    fill("tt-d-date", day);
    fill("tt-d-time", item.start_time + "–" + item.end_time);
    fill("tt-d-room", item.room_name);
    fill("tt-d-professor", item.professor || t("timetable.unknown"));
    fill(
      "tt-d-groups",
      item.groups && item.groups.length
        ? item.groups.join(", ")
        : t("timetable.unknown"),
    );
    // An approved room booking has no priority (C-005): it is not a timetable activity.
    fill(
      "tt-d-priority",
      item.priority === null ? t("timetable.unknown") : String(item.priority),
    );
    fill("tt-d-parity", t(PARITY_KEYS[item.parity] || "timetable.parityAll"));
    fill(
      "tt-d-recurring",
      item.is_recurring ? t("timetable.recurring") : t("timetable.oneOff"),
    );
    showExamStep("info");
    openedExam = item;
    document.getElementById("tt-d-cancel-exam").hidden = !canCancelExam(item);
    if (typeof dialog.showModal === "function") dialog.showModal();
    else dialog.setAttribute("open", "");
  }

  // --- cancelling an exam (mock DS-unispace-cancel) ------------------------------------------
  var openedExam = null; // the item in the details dialog
  var cancelRequestNumber = 0;

  // The professor's own one-off exam that has not started, in "Orarul meu" only.
  function canCancelExam(item) {
    var starts = new Date(item.date + "T" + item.start_time);
    return (
      state.mode === "mine" &&
      state.role === "PROFESSOR" &&
      item.activity_type === "EXAM" &&
      !item.is_recurring &&
      starts.getTime() > Date.now()
    );
  }

  // A label that also follows a language switch.
  function label(element, key) {
    element.setAttribute("data-i18n", key);
    element.textContent = t(key);
  }

  // "info": the details. "ask": the confirm step. "failed": why it was not cancelled.
  function showExamStep(step, failure) {
    var ask = document.getElementById("tt-d-ask");
    var keep = /** @type {HTMLButtonElement} */ (
      document.getElementById("tt-d-keep")
    );
    var confirm = /** @type {HTMLButtonElement} */ (
      document.getElementById("tt-d-confirm")
    );
    cancelRequestNumber++;
    document.getElementById("tt-d-info").hidden = step !== "info";
    document.getElementById("tt-d-cancel").hidden = step === "info";
    keep.disabled = false;
    confirm.disabled = false;
    confirm.hidden = step === "failed";
    label(keep, step === "failed" ? "timetable.close" : "timetable.keep");
    ask.className = step === "failed" ? "notice notice--error" : "notice";
    if (step === "failed") {
      ask.removeAttribute("data-i18n");
      ask.textContent = failure;
    } else {
      label(ask, "timetable.cancelExamAsk");
    }
  }

  function cancelExam() {
    document.getElementById("tt-d-keep").setAttribute("disabled", "");
    document.getElementById("tt-d-confirm").setAttribute("disabled", "");
    var request = ++cancelRequestNumber;
    api
      .cancelExam(openedExam.id)
      .then(() => {
        dialog.close();
        window.UniSpaceUI.toast(t("timetable.examCancelled"));
        loadMine();
      })
      .catch((error) => {
        if (request !== cancelRequestNumber) return;
        var why = window.UniSpaceI18n.reasons(
          error.body?.reasons,
          error.body?.detail,
        );
        showExamStep(
          "failed",
          t("timetable.examCancelFailed") +
            (typeof why === "string" ? " " + why : ""),
        );
      });
  }

  function chooseEntity(entity) {
    state.entity = entity;
    updateUrl();
    loadSchedule();
  }

  function onEntityChange(isFinal) {
    var name = entityInput.value.trim();
    if (!name) {
      if (state.entity) {
        state.entity = null;
        updateUrl();
        loadSchedule();
      }
      return;
    }
    var found = findEntity(name);
    if (found) {
      if (!state.entity || state.entity.id !== found.id) chooseEntity(found);
    } else if (isFinal) {
      state.entity = null;
      state.items = null;
      renderWeek();
      setStatus("timetable.notFound", true);
      showEmpty();
    }
  }

  function setMode(mode) {
    state.mode = mode;
    state.requestNumber++; // an answer still on its way belongs to the old tab
    state.unlinked = false;
    state.noGroup = false;
    state.mineGroupLabel = "";
    renderTabs();
    renderEntityLabel();
    entityInput.value = "";
    state.entity = null;
    state.items = null;
    populateFaculties();
    updateUrl();
    renderMineControls();
    renderWeek(); // the view decides whose calendar the banner follows
    if (mode === "mine") {
      loadMine();
      return;
    }
    loadEntities();
    setStatus("");
    showEmpty();
  }

  // The "Orarul meu" tab is shown to a professor (their classes) and to a student (their saved
  // group). A link asking for it opens it then.
  function showMineTab() {
    if (!window.UniSpaceAuth) return;
    window.UniSpaceAuth.ready.then((user) => {
      if (!user || (user.role !== "PROFESSOR" && user.role !== "STUDENT"))
        return;
      state.role = user.role;
      state.mineGroup = {
        id: user.study_formation_id || "",
        facultyId: user.faculty_id || "",
      };
      state.canMine = true;
      mineTab.hidden = false;
      if (state.wantMine) setMode("mine");
    });
  }

  // The academic periods decide the grid of each week. When they cannot be loaded every week is a
  // teaching week, as before.
  function loadPeriods() {
    return api
      .academicPeriods()
      .then((periods) => {
        state.periods = periods;
        renderWeek();
        if (state.items && !body.hidden) drawGrid();
      })
      .catch(() => {
        state.periods = [];
      });
  }

  function init() {
    renderTabs();
    renderEntityLabel();
    renderWeek();
    showEmpty();

    tabs.forEach((tab) => {
      tab.addEventListener("click", () => {
        setMode(tab.getAttribute("data-mode"));
      });
    });

    facultySelect.addEventListener("change", () => {
      state.facultyId = facultySelect.value;
      entityInput.value = "";
      state.entity = null;
      updateUrl();
      loadEntities();
      loadSchedule();
    });

    entityInput.addEventListener("input", () => {
      onEntityChange(false);
    });
    entityInput.addEventListener("change", () => {
      onEntityChange(true);
    });

    document.getElementById("tt-prev").addEventListener("click", () => {
      state.monday = addDays(state.monday, -7);
      updateUrl();
      loadSchedule();
    });
    document.getElementById("tt-next").addEventListener("click", () => {
      state.monday = addDays(state.monday, 7);
      updateUrl();
      loadSchedule();
    });
    document.getElementById("tt-today").addEventListener("click", () => {
      state.monday = mondayOf(new Date());
      updateUrl();
      loadSchedule();
    });
    // The first week of the current or next exam session.
    examButton.addEventListener("click", () => {
      var session = nextSession();
      state.monday = mondayOf(parseIso(session.start_date));
      updateUrl();
      loadSchedule();
    });
    document.getElementById("tt-d-close").addEventListener("click", () => {
      dialog.close();
    });
    document
      .getElementById("tt-d-cancel-exam")
      .addEventListener("click", () => {
        showExamStep("ask");
      });
    document.getElementById("tt-d-keep").addEventListener("click", () => {
      // After a failure the same button closes the dialog.
      if (document.getElementById("tt-d-confirm").hidden) dialog.close();
      else showExamStep("info");
    });
    document
      .getElementById("tt-d-confirm")
      .addEventListener("click", cancelExam);
    moveButton.addEventListener("click", () => {
      window.UniSpaceMove.open(() => {
        loadMine();
      });
    });
    scheduleButton.addEventListener("click", () => {
      window.UniSpaceExam.open(() => {
        loadMine();
      });
    });
    showMineTab();
    loadPeriods();

    api
      .faculties()
      .then((faculties) => {
        state.faculties = faculties;
        populateFaculties();
        renderMineLine();
        return loadEntities();
      })
      .then(() => {
        // Nothing to look the address up in: no faculty, no entity named, or no list loaded.
        if (!state.facultyId || !state.urlEntityId || !state.entities.length) {
          updateUrl();
          return;
        }
        var match = state.entities.filter(
          (entity) => entity.id === state.urlEntityId,
        )[0];
        if (match) {
          entityInput.value = match.name;
          chooseEntity(match);
        } else {
          setStatus("timetable.notFound", true);
        }
      })
      .catch(() => {
        setStatus("timetable.error", true);
      });
  }

  // Everything built by the script is translated again when the language changes.
  document.addEventListener("unispace:langchange", () => {
    renderTabs();
    renderEntityLabel();
    renderWeek();
    renderMineLine();
    populateFaculties();
    fillEntityList();
    setStatus(state.statusKey, state.statusError);
    if (dialog.open) dialog.close();
    if (state.items && !body.hidden) {
      drawGrid();
      renderRoomDescription();
    }
  });

  init();
})();
