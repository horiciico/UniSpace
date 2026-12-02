/*
 * Rooms page (free now and a custom interval). "Free now" sends the exact local time of every visit (on load,
 * on switching to the tab, and when the page is shown again). "Custom interval" picks whole
 * modules. The backend decides who is free; this script sends the filters and draws the cards.
 * Each card links to the room's timetable (/timetable?mode=room&faculty_id=...&id=...), and has a
 * second action, "Book this room", that opens the Bookings page for this search's window.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;
  var modules = window.UniSpaceModules;

  var modeButtons = document.querySelectorAll("[data-free-mode]");
  var customFields = document.getElementById("free-custom");
  var dateInput = /** @type {HTMLInputElement} */ (
    document.getElementById("free-date")
  );
  var fromSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("free-from")
  );
  var toSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("free-to")
  );
  var facultySelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("free-faculty")
  );
  var capacityInput = /** @type {HTMLInputElement} */ (
    document.getElementById("free-capacity")
  );
  var projectorInput = /** @type {HTMLInputElement} */ (
    document.getElementById("free-projector")
  );
  var boardChips = Array.from(
    document.querySelectorAll("#free-boards [data-board]"),
  );
  var statusLine = document.getElementById("free-status");
  var list = document.getElementById("free-list");
  if (!list) return;

  // The board labels: literal keys, so the key check reads them. "none" is not shown on a card.
  var BOARD_KEYS = {
    whiteboard: "rooms.boardWhiteboard",
    blackboard: "rooms.boardBlackboard",
    smartboard: "rooms.boardSmartboard",
  };

  var mode = "now";
  var requestNumber = 0;
  var shownModule = -1; // the module index the list was loaded for (free now)

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function todayIso(now) {
    return (
      now.getFullYear() +
      "-" +
      pad(now.getMonth() + 1) +
      "-" +
      pad(now.getDate())
    );
  }

  function setStatus(text, isError) {
    statusLine.textContent = text;
    statusLine.className = isError ? "notice notice--error" : "muted";
  }

  // The index of the module that contains the moment, or the next one during a break.
  // -1 outside the booking hours (before the first module, or after the last one).
  function moduleIndexAt(minutes) {
    if (minutes < modules.list[0].startMin) return -1;
    for (let index = 0; index < modules.list.length; index++) {
      if (minutes < modules.list[index].endMin) return index;
    }
    return -1;
  }

  // Fills the two module pickers. Each option reads "1 · 08:00–09:30".
  function fillModules(selectedFrom, selectedTo) {
    [fromSelect, toSelect].forEach((select) => {
      select.textContent = "";
      modules.list.forEach((module, index) => {
        var option = document.createElement("option");
        option.value = String(index);
        option.textContent =
          module.number + " · " + module.start + "–" + module.end;
        select.appendChild(option);
      });
    });
    fromSelect.value = String(selectedFrom);
    toSelect.value = String(selectedTo);
  }

  // The request for the current mode. Free now: the exact local date and time, no end.
  function now() {
    var moment = new Date();
    var minutes = moment.getHours() * 60 + moment.getMinutes();
    return {
      date: todayIso(moment),
      minutes: minutes,
      time: pad(moment.getHours()) + ":" + pad(moment.getMinutes()),
    };
  }

  function filters() {
    var values = {
      faculty_id: facultySelect.value,
      min_capacity: capacityInput.value ? capacityInput.value : null,
      has_projector: projectorInput.checked ? true : null,
      // The pressed kinds, comma-separated: a room must have all of them. None pressed: no filter.
      board_types:
        boardChips
          .filter((chip) => chip.getAttribute("aria-pressed") === "true")
          .map((chip) => chip.getAttribute("data-board"))
          .join(",") || null,
    };
    if (mode === "custom") {
      const from = modules.list[Number(fromSelect.value)];
      const to = modules.list[Number(toSelect.value)];
      values.date = dateInput.value || todayIso(new Date());
      values.start_time = from.start;
      values.end_time = to.end;
    } else {
      // Free now: the rooms free for the whole current module (the next one during a break).
      const moment = now();
      const current = modules.list[moduleIndexAt(moment.minutes)];
      values.date = moment.date;
      values.start_time = current.start;
      values.end_time = current.end;
    }
    return values;
  }

  // The room's timetable, opened on the week of the date the list was made for.
  function roomHref(room, date) {
    var params = new URLSearchParams({
      mode: "room",
      faculty_id: room.faculty_id || "campus",
      id: room.id,
      date: date,
    });
    return "/timetable?" + params.toString();
  }

  // The Bookings page, with this room, the search's date and window already set (C-005).
  function bookHref(room, values) {
    return window.UniSpaceBookings.link({
      faculty_id: room.faculty_id || "campus",
      room: room.id,
      date: values.date,
      start: values.start_time,
      end: values.end_time,
    });
  }

  function card(room, values) {
    var item = document.createElement("li");
    item.className = "room-card-wrap";
    var link = document.createElement("a");
    // A room inventoried on site gets a red outline, to tell it from the estimated ones.
    link.className =
      "room-card" + (room.is_field_verified ? " room-card--verified" : "");
    link.href = roomHref(room, values.date);
    link.setAttribute("aria-label", t("free.openRoom", { name: room.name }));

    var name = document.createElement("h2");
    name.className = "room-card__name";
    name.textContent = room.name;
    link.appendChild(name);

    var faculty = document.createElement("p");
    faculty.className = "room-card__faculty";
    faculty.textContent = room.faculty_name || t("common.campus");
    link.appendChild(faculty);

    var badges = document.createElement("p");
    badges.className = "room-card__badges";
    var availability = document.createElement("span");
    availability.className = "pill pill--info";
    availability.textContent = t("free.freeUntil", { time: room.free_until });
    badges.appendChild(availability);
    var verified = document.createElement("span");
    verified.className =
      "pill " + (room.is_field_verified ? "pill--confirmed" : "pill--pending");
    verified.textContent = room.is_field_verified
      ? t("free.verified")
      : t("free.estimate");
    badges.appendChild(verified);
    link.appendChild(badges);

    var details = document.createElement("p");
    details.className = "room-card__details";
    details.textContent =
      room.capacity !== null && room.capacity !== undefined
        ? t("free.seats", { n: room.capacity })
        : t("free.seatsUnknown");
    link.appendChild(details);

    var equipment = [];
    if (room.has_projector) equipment.push(t("free.projectorTag"));
    if (room.has_outlets) equipment.push(t("free.outletsTag"));
    (room.board_types || []).forEach((kind) => {
      if (BOARD_KEYS[kind]) equipment.push(t(BOARD_KEYS[kind]));
    });
    if (equipment.length) {
      const tags = document.createElement("p");
      tags.className = "room-card__tags";
      equipment.forEach((label) => {
        var tag = document.createElement("span");
        tag.className = "tag";
        tag.textContent = label;
        tags.appendChild(tag);
      });
      link.appendChild(tags);
    }

    item.appendChild(link);

    var book = document.createElement("a");
    book.className = "btn btn-secondary btn-small";
    book.href = bookHref(room, values);
    book.textContent = t("bookings.bookRoom");
    book.setAttribute(
      "aria-label",
      t("bookings.bookRoomAria", { name: room.name }),
    );
    item.appendChild(book);
    return item;
  }

  function draw(rooms, values) {
    list.textContent = "";
    rooms.forEach((room) => {
      list.appendChild(card(room, values));
    });
  }

  function load() {
    var current = ++requestNumber;
    // No rooms until a faculty is chosen: the page asks for one instead of listing every room.
    if (!facultySelect.value) {
      draw([], null);
      setStatus(t("free.pickFaculty"));
      return;
    }
    if (mode === "now") {
      const index = moduleIndexAt(now().minutes);
      shownModule = index;
      // Before the first module and after the last one no room can be booked: say so, and do not ask.
      if (index < 0) {
        draw([], null);
        setStatus(t("free.closed"));
        return;
      }
    }
    if (
      mode === "custom" &&
      Number(toSelect.value) < Number(fromSelect.value)
    ) {
      draw([], null);
      setStatus(t("free.badRange"), true);
      return;
    }
    var values = filters();
    setStatus(t("free.loading"));
    api
      .freeClassrooms(values)
      .then((rooms) => {
        if (current !== requestNumber) return;
        draw(rooms, values);
        var count = rooms.length
          ? t("free.count", { n: rooms.length })
          : t("free.empty");
        if (mode === "now") {
          const module = modules.list[shownModule];
          setStatus(
            count +
              " · " +
              t("free.inModule", { start: module.start, end: module.end }),
          );
        } else {
          setStatus(count);
        }
      })
      .catch((error) => {
        if (current !== requestNumber) return;
        draw([], null);
        setStatus(
          t(error.status === 400 ? "free.badRange" : "free.error"),
          true,
        );
      });
  }

  function setMode(next) {
    mode = next;
    modeButtons.forEach((button) => {
      var selected = button.getAttribute("data-free-mode") === next;
      button.setAttribute("aria-selected", String(selected));
    });
    customFields.hidden = next !== "custom";
    load();
  }

  function loadFaculties() {
    var chosen = facultySelect.value;
    api
      .faculties()
      .then((faculties) => {
        var placeholder = document.createElement("option");
        placeholder.value = "";
        placeholder.textContent = t("free.chooseFaculty");
        facultySelect.textContent = "";
        facultySelect.appendChild(placeholder);
        var campus = document.createElement("option");
        campus.value = "campus";
        campus.textContent = t("common.campus");
        facultySelect.appendChild(campus);
        faculties.forEach((faculty) => {
          var option = document.createElement("option");
          option.value = faculty.id;
          option.textContent = faculty.name;
          facultySelect.appendChild(option);
        });
        facultySelect.value = chosen;
        if (!chosen) setStatus(t("free.pickFaculty"));
      })
      .catch(() => {
        setStatus(t("free.error"), true);
      });
  }

  modeButtons.forEach((button) => {
    button.addEventListener("click", () => {
      setMode(button.getAttribute("data-free-mode"));
    });
  });
  boardChips.forEach((chip) => {
    chip.addEventListener("click", () => {
      chip.setAttribute(
        "aria-pressed",
        String(chip.getAttribute("aria-pressed") !== "true"),
      );
      load();
    });
  });
  [
    facultySelect,
    dateInput,
    fromSelect,
    toSelect,
    capacityInput,
    projectorInput,
  ].forEach((control) => {
    control.addEventListener("change", load);
  });

  // Every visit gets the exact local time: when the page is shown again (back button,
  // returning to the tab), the free-now list is asked again.
  window.addEventListener("pageshow", () => {
    if (mode === "now") load();
  });
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && mode === "now") load();
  });

  var moment = now();
  var index = moduleIndexAt(moment.minutes);
  // A module changes while the page is open: the free-now list follows it.
  window.setInterval(() => {
    if (mode === "now" && moduleIndexAt(now().minutes) !== shownModule) load();
  }, 30000);
  dateInput.value = moment.date;
  fillModules(index < 0 ? 0 : index, index < 0 ? 0 : index);
  loadFaculties();
  setMode("now");
  facultySelect.focus();

  // The cards, the status and the module labels are built by the script: build them again.
  document.addEventListener("unispace:langchange", () => {
    fillModules(Number(fromSelect.value), Number(toSelect.value));
    loadFaculties();
    load();
  });
})();
