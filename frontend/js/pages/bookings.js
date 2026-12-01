/*
 * Rezervări (room bookings) page. A signed-in user asks for a room: faculty, room (only the rooms
 * that can be booked), date, a module range and a title. The backend decides: it checks the
 * clashes and the dates, and answers 201, 400, 404 or 409. The list shows the user's own requests,
 * upcoming first, and a pending one can be cancelled. The link from the timetable or Free Now
 * fills the form in (see js/bookings.js for the link). Names and times from the backend are shown
 * as they arrive (D-012); the words around them come from the dictionaries.
 *
 * When an admin's booking or an organization's request would move or cancel something, the 409
 * carries the plan: it is shown, and confirmed with the plan's token (D-037).
 *
 * The academic calendar of the room's faculty (D-028, C-010) shapes the time pickers by the date: modules on a
 * teaching day (also when no period covers it), half-hour steps from 08:00 to 22:00 (at least one
 * hour, D-030) in an exam session, and no booking on a holiday. The backend checks the same rules when the form is sent.
 * A time from the link that the date does not offer is never replaced: the picker stays unchosen
 * and a note asks for it.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;
  var modules = window.UniSpaceModules;
  var bookings = window.UniSpaceBookings;

  var list = document.getElementById("bk-list");
  if (!list) return;
  var mineStatus = document.getElementById("bk-mine-status");
  var facultySelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("bk-faculty")
  );
  var roomSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("bk-room")
  );
  var roomNote = document.getElementById("bk-room-note");
  var dateInput = /** @type {HTMLInputElement} */ (
    document.getElementById("bk-date")
  );
  var fromSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("bk-from")
  );
  var toSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("bk-to")
  );
  var titleInput = /** @type {HTMLInputElement} */ (
    document.getElementById("bk-title")
  );
  var formStatus = document.getElementById("bk-form-status");
  var sendButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("bk-send")
  );
  var form = document.getElementById("bk-form");
  var prefillNote = document.getElementById("bk-prefill-note");
  var adminNote = document.getElementById("bk-admin-note");
  var fromLabel = document.querySelector('label[for="bk-from"]');
  var toLabel = document.querySelector('label[for="bk-to"]');
  var periodNote = document.getElementById("bk-period-note");
  var timeNote = document.getElementById("bk-time-note");

  var bumpView = null;
  var prefill = bookings.readPrefill(window.location.search);
  var state = {
    user: null,
    mineKey: "",
    mine: [],
    confirm: null, // { id, sending }: the approved booking being cancelled
    mineError: false,
    formKey: "",
    formError: false,
    facultyRequest: 0,
    roomRequest: 0,
    // The academic periods (C-010); empty until loaded or when they cannot be: a teaching day.
    periods: [],
    // True once the periods have arrived or failed: only then is the date's type final.
    periodsSettled: false,
    // The type of the day the pickers are filled for.
    dayType: "TEACHING",
  };

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function todayIso() {
    var now = new Date();
    return (
      now.getFullYear() +
      "-" +
      pad(now.getMonth() + 1) +
      "-" +
      pad(now.getDate())
    );
  }

  function locale() {
    return window.UniSpaceI18n.current() === "ro" ? "ro-RO" : "en-GB";
  }

  function formatDate(iso) {
    var parts = iso.split("-");
    var day = new Date(
      Number(parts[0]),
      Number(parts[1]) - 1,
      Number(parts[2]),
    );
    return new Intl.DateTimeFormat(locale(), {
      weekday: "short",
      day: "numeric",
      month: "short",
    }).format(day);
  }

  function setMineStatus(key, isError) {
    state.mineKey = key || "";
    state.mineError = Boolean(isError);
    mineStatus.textContent = key ? t(key) : "";
    mineStatus.className = state.mineError ? "notice notice--error" : "muted";
  }

  function setFormStatus(key, isError) {
    state.formKey = key || "";
    state.formError = Boolean(isError);
    formStatus.hidden = !key;
    formStatus.textContent = key ? t(key) : "";
    formStatus.className = state.formError ? "notice notice--error" : "notice";
  }

  // The slots of the chosen date: hours in an exam session, modules otherwise.
  function slots() {
    return modules.slotsFor(state.dayType);
  }

  // The index of the slot whose start (or end) is this clock time, or -1.
  function moduleIndex(clock, field) {
    var list = slots();
    for (let index = 0; index < list.length; index++) {
      if (list[index][field] === clock) return index;
    }
    return -1;
  }

  // The picker index for a time from the link, and -1 (nothing chosen) when the date offers no
  // slot with that time. With no time in the link: the first slot, or in an exam session the first
  // hour (two half hours).
  function prefillIndex(clock, field) {
    if (clock) return moduleIndex(clock, field);
    return field === "end" && state.dayType === "EXAM_SESSION" ? 1 : 0;
  }

  // The chosen index of a picker, or -1 when nothing is chosen.
  function chosenIndex(select) {
    return select.value === "" ? -1 : Number(select.value);
  }

  function showTimeNote() {
    timeNote.hidden = !(
      state.periodsSettled &&
      state.dayType !== "HOLIDAY" &&
      (chosenIndex(fromSelect) < 0 || chosenIndex(toSelect) < 0)
    );
  }

  // Fills the two pickers. A module reads "1 · 08:00–09:30"; a half hour reads "08:00–08:30".
  // An index of -1 leaves its picker unchosen.
  function fillModules(fromIndex, toIndex) {
    var hourly = state.dayType === "EXAM_SESSION";
    [fromSelect, toSelect].forEach((select) => {
      select.textContent = "";
      slots().forEach((module, index) => {
        var option = document.createElement("option");
        option.value = String(index);
        var range = module.start + "–" + module.end;
        option.textContent = hourly ? range : module.number + " · " + range;
        select.appendChild(option);
      });
    });
    fromSelect.selectedIndex = fromIndex;
    toSelect.selectedIndex = toIndex;
  }

  function setLabel(label, key) {
    label.setAttribute("data-i18n", key);
    label.textContent = t(key);
  }

  // The faculty whose calendar counts: the one whose rooms are listed ("campus" has none of its
  // own). Until the faculties are listed, the one from the link.
  function calendarFaculty() {
    return facultySelect.options.length > 1
      ? facultySelect.value
      : prefill.faculty_id;
  }

  // The pickers, their labels and the note follow the type of the chosen date for that faculty. On
  // a holiday the form cannot be sent. Called when the date or the faculty changes and when the
  // periods or the faculties arrive.
  function refreshDay() {
    var type = window.UniSpaceModules.typeOnDate(
      state.periods,
      dateInput.value,
      calendarFaculty(),
    );
    var hourlyChanged =
      (type === "EXAM_SESSION") !== (state.dayType === "EXAM_SESSION");
    state.dayType = type;
    if (hourlyChanged) {
      fillModules(
        prefillIndex(prefill.start, "start"),
        prefillIndex(prefill.end, "end"),
      );
    }
    var hourly = type === "EXAM_SESSION";
    setLabel(fromLabel, hourly ? "bookings.fromHour" : "bookings.from");
    setLabel(toLabel, hourly ? "bookings.toHour" : "bookings.to");
    var noteKey = {
      EXAM_SESSION: "bookings.examNote",
      HOLIDAY: "bookings.holidayNote",
    }[type];
    periodNote.hidden = !noteKey;
    if (noteKey) {
      periodNote.setAttribute("data-i18n", noteKey);
      periodNote.textContent = t(noteKey);
    }
    sendButton.disabled = type === "HOLIDAY";
    showTimeNote();
  }

  function placeholder(text) {
    var option = document.createElement("option");
    option.value = "";
    option.textContent = text;
    return option;
  }

  // The faculties, then "Campus" for rooms with no faculty. Keeps the choice that is on screen.
  function loadFaculties() {
    var chosen = facultySelect.value || prefill.faculty_id;
    return api
      .faculties()
      .then((faculties) => {
        facultySelect.textContent = "";
        facultySelect.appendChild(placeholder(t("bookings.chooseFaculty")));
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
        refreshDay();
      })
      .catch(() => {
        setFormStatus("bookings.loadError", true);
      });
  }

  // The rooms of the chosen faculty that can be booked. Keeps the room on screen if it is still listed.
  function loadRooms() {
    var request = ++state.roomRequest;
    var wanted = roomSelect.value || prefill.room;
    roomSelect.textContent = "";
    roomSelect.appendChild(placeholder(t("bookings.chooseRoom")));
    roomSelect.disabled = !facultySelect.value;
    roomNote.textContent = t("bookings.onlyBookable");
    if (!facultySelect.value) return Promise.resolve();
    return api
      .classrooms(facultySelect.value)
      .then((rows) => {
        if (request !== state.roomRequest) return;
        var bookable = rows.filter((row) => row.is_bookable);
        bookable.forEach((room) => {
          var option = document.createElement("option");
          option.value = room.id;
          option.textContent = room.name;
          roomSelect.appendChild(option);
        });
        roomSelect.value = wanted;
        if (!bookable.length) roomNote.textContent = t("bookings.noRooms");
      })
      .catch(() => {
        if (request !== state.roomRequest) return;
        setFormStatus("bookings.loadError", true);
      });
  }

  // Why the system changed a booking, in the chosen language.
  var SYSTEM_NOTES = {
    no_replacement: "bookings.system.noReplacement",
    room_taken: "bookings.system.roomTaken",
  };

  // The note under a request: the system's reason, or the administrator's message (issue #23).
  function noteFor(booking) {
    var key = SYSTEM_NOTES[booking.system_reason];
    if (key) return t(key);
    if (!booking.decision_message) return "";
    return t("bookings.decisionNote", { message: booking.decision_message });
  }

  // One request of the signed-in user, as a list row.
  function row(booking) {
    var item = document.createElement("li");
    var text = document.createElement("span");
    var title = document.createElement("strong");
    title.textContent = booking.title;
    text.appendChild(title);
    text.appendChild(document.createElement("br"));
    var meta = document.createElement("span");
    meta.className = "muted booking-meta";
    meta.textContent =
      booking.room_name +
      " · " +
      (booking.faculty_name || t("common.campus")) +
      " · " +
      formatDate(booking.specific_date) +
      " · " +
      booking.start_time +
      "–" +
      booking.end_time;
    text.appendChild(meta);
    const explanation = noteFor(booking);
    if (explanation) {
      text.appendChild(document.createElement("br"));
      const note = document.createElement("span");
      note.className = "muted decision-note";
      note.textContent = explanation;
      text.appendChild(note);
    }
    item.appendChild(text);

    var actions = document.createElement("span");
    actions.className = "btn-group";
    if (state.confirm && state.confirm.id === booking.id) {
      askToCancel(booking, text, actions);
      item.appendChild(actions);
      return item;
    }
    var info = bookings.statusInfo(booking.status);
    var pill = document.createElement("span");
    pill.className = info.pill;
    pill.textContent = info.key ? t(info.key) : booking.status;
    actions.appendChild(pill);
    if (bookings.canCancel(booking)) {
      const cancel = document.createElement("button");
      cancel.type = "button";
      cancel.className = "btn btn-small";
      cancel.textContent = t("bookings.cancel");
      cancel.setAttribute(
        "aria-label",
        t("bookings.cancelAria", { title: booking.title }),
      );
      cancel.addEventListener("click", () => {
        // A pending request is cancelled at once; an approved booking asks first.
        if (booking.status !== "approved") {
          cancelRequest(booking.id);
          return;
        }
        state.confirm = { id: booking.id, sending: false };
        setMineStatus("");
        drawMine();
      });
      actions.appendChild(cancel);
    }
    item.appendChild(actions);
    return item;
  }

  function actionButton(className, key, disabled, onClick) {
    var node = document.createElement("button");
    node.type = "button";
    node.className = className;
    node.textContent = t(key);
    node.disabled = disabled;
    node.addEventListener("click", onClick);
    return node;
  }

  // The confirm step, in the booking's own row.
  function askToCancel(booking, text, actions) {
    var ask = document.createElement("span");
    ask.setAttribute("role", "alert");
    ask.textContent = t("bookings.confirmCancel");
    text.appendChild(document.createElement("br"));
    text.appendChild(ask);
    var sending = state.confirm.sending;
    actions.appendChild(
      actionButton("btn btn-small", "bookings.keep", sending, () => {
        state.confirm = null;
        drawMine();
      }),
    );
    actions.appendChild(
      actionButton(
        "btn btn-small btn-primary",
        "bookings.cancelBooking",
        sending,
        () => {
          cancelApproved(booking.id);
        },
      ),
    );
  }

  function cancelApproved(id) {
    state.confirm.sending = true;
    drawMine();
    api
      .cancelBooking(id)
      .then(() => {
        state.confirm = null;
        window.UniSpaceUI.toast(t("bookings.cancelledBooking"));
        return loadMine();
      })
      .catch((error) => {
        state.confirm = null;
        drawMine();
        setMineStatus(
          error.status === 409
            ? "bookings.errorCancelBooking"
            : "bookings.errorGeneric",
          true,
        );
      });
  }

  function drawMine() {
    list.textContent = "";
    state.mine.forEach((booking) => {
      list.appendChild(row(booking));
    });
  }

  function loadMine() {
    setMineStatus("bookings.loading");
    return api
      .myBookings()
      .then((rows) => {
        state.mine = rows;
        drawMine();
        setMineStatus(rows.length ? "" : "bookings.emptyMine");
      })
      .catch(() => {
        list.textContent = "";
        setMineStatus("bookings.loadError", true);
      });
  }

  function cancelRequest(id) {
    api
      .cancelBooking(id)
      .then(() => {
        setMineStatus("bookings.cancelled");
        return loadMine();
      })
      .catch((error) => {
        setMineStatus(
          error.status === 409
            ? "bookings.errorCancelState"
            : "bookings.errorGeneric",
          true,
        );
      });
  }

  // The error the backend's status stands for, in words the user can act on.
  function errorKey(status) {
    if (status === 409) return "bookings.errorClash";
    if (status === 400) return "bookings.errorInvalid";
    if (status === 404) return "bookings.errorRoom";
    return "bookings.errorGeneric";
  }

  // An admin's booking is approved at once, so the button says so. Anyone else is making a request.
  // The label is a dictionary key, so it is translated again on a language change.
  function setSubmitLabel() {
    var key =
      state.user && state.user.role === "ADMIN"
        ? "bookings.book"
        : "bookings.requestBook";
    sendButton.setAttribute("data-i18n", key);
    sendButton.textContent = t(key);
  }

  function send(event) {
    event.preventDefault();
    if (sendButton.hidden) return; // a preview is open: it has its own buttons
    var from = chosenIndex(fromSelect);
    var to = chosenIndex(toSelect);
    if (!roomSelect.value) return setFormStatus("bookings.errorNoRoom", true);
    if (!dateInput.value) return setFormStatus("bookings.errorNoDate", true);
    if (!titleInput.value.trim())
      return setFormStatus("bookings.errorNoTitle", true);
    if (state.dayType === "HOLIDAY")
      return setFormStatus("bookings.errorHoliday", true);
    if (from < 0 || to < 0) return setFormStatus("bookings.errorNoTime", true);
    if (to < from) return setFormStatus("bookings.errorRange", true);
    // Two half hours at least in an exam session (D-030).
    if (state.dayType === "EXAM_SESSION" && to === from)
      return setFormStatus("bookings.errorMinHour", true);

    post({
      classroom_id: roomSelect.value,
      specific_date: dateInput.value,
      start_time: slots()[from].start,
      end_time: slots()[to].end,
      title: titleInput.value.trim(),
    });
  }

  function post(body) {
    sendButton.disabled = true;
    api
      .createBooking(body)
      .then(() => {
        dropPreview();
        refreshDay();
        titleInput.value = "";
        setFormStatus(
          state.user && state.user.role === "ADMIN"
            ? "bookings.sentApproved"
            : "bookings.sentPending",
        );
        return loadMine();
      })
      .catch((error) => {
        refreshDay();
        var plan = error.status === 409 && error.body && error.body.plan;
        if (plan) return showPlan(body, plan);
        dropPreview();
        setFormStatus(errorKey(error.status), true);
      });
  }

  function dropPreview() {
    bumpView?.clear();
    sendButton.hidden = false;
  }

  function showPlan(body, plan) {
    bumpView ||= window.UniSpaceBumpPreview.create(
      document.getElementById("bk-bump"),
    );
    setFormStatus("");
    sendButton.hidden = true;
    bumpView.show(plan, {
      mode: state.user && state.user.role === "ADMIN" ? "book" : "request",
      changed: Boolean(body.plan_token),
      onConfirm: (token) => {
        post(Object.assign({}, body, { allow_bump: true, plan_token: token }));
      },
      onBack: () => {
        sendButton.hidden = false;
      },
    });
  }

  // The link may have filled the form in: say so, and set the date and the modules it gave.
  function applyPrefill() {
    var given =
      prefill.faculty_id ||
      prefill.room ||
      prefill.date ||
      prefill.start ||
      prefill.end;
    prefillNote.hidden = !given;
    dateInput.value = prefill.date || todayIso();
    fillModules(
      prefillIndex(prefill.start, "start"),
      prefillIndex(prefill.end, "end"),
    );
  }

  function init() {
    dateInput.min = todayIso();
    applyPrefill();
    facultySelect.addEventListener("change", () => {
      // A new faculty starts with no room chosen; the room from the link applies only once.
      prefill.room = "";
      roomSelect.value = "";
      refreshDay();
      loadRooms();
    });
    dateInput.addEventListener("change", refreshDay);
    fromSelect.addEventListener("change", showTimeNote);
    toSelect.addEventListener("change", showTimeNote);
    form.addEventListener("submit", send);
    // A preview belongs to what was sent: any change to the form drops it.
    form.addEventListener("input", dropPreview);
    form.addEventListener("change", dropPreview);
    // The periods can arrive after the form is filled in; the pickers follow the date.
    api
      .academicPeriods()
      .then((periods) => {
        state.periods = periods;
        state.periodsSettled = true;
        refreshDay();
      })
      .catch(() => {
        state.periods = [];
        state.periodsSettled = true;
        showTimeNote();
      });
    window.UniSpaceAuth.ready.then((user) => {
      state.user = user;
      adminNote.hidden = !(user && user.role === "ADMIN");
      setSubmitLabel();
    });
    loadFaculties().then(loadRooms).then(loadMine);
  }

  // Everything built by the script is translated again when the language changes; the
  // choices on screen stay as they are.
  document.addEventListener("unispace:langchange", () => {
    fillModules(chosenIndex(fromSelect), chosenIndex(toSelect));
    refreshDay();
    setFormStatus(state.formKey, state.formError);
    bumpView?.redraw();
    setMineStatus(state.mineKey, state.mineError);
    loadFaculties().then(loadRooms).then(loadMine);
  });

  init();
})();
