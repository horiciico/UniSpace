/*
 * Admin: the Rooms tab (C-007). Lists the rooms of a faculty (or campus) with the attributes the admin
 * sets: bookable, projector, board types, access notes and equipment notes. A room is edited in a panel
 * that opens right under its row (the rooms below move down). The projector is a tickbox: an
 * unspecified projector (null) shows unticked and stays null unless the admin changes the box.
 * The rooms load when the tab is opened. The backend decides who may change them and answers 400, 403 or 422.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;

  var tab = document.querySelector('[role="tab"][data-tab="rooms"]');
  var facultySelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("rooms-faculty")
  );
  var searchInput = /** @type {HTMLInputElement} */ (
    document.getElementById("rooms-search")
  );
  var statusLine = document.getElementById("rooms-status");
  var body = document.getElementById("rooms-body");
  var emptyCard = document.getElementById("rooms-empty");
  var pager = document.getElementById("rooms-pager");
  var prevButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("rooms-prev")
  );
  var nextButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("rooms-next")
  );
  var rangeLabel = document.getElementById("rooms-range");
  var editCard = document.getElementById("rooms-edit");
  var editTitle = document.getElementById("rooms-edit-title");
  var editSub = document.getElementById("rooms-edit-sub");
  var form = document.getElementById("rooms-form");
  var bookableInput = /** @type {HTMLInputElement} */ (
    document.getElementById("rooms-bookable")
  );
  var projectorInput = /** @type {HTMLInputElement} */ (
    document.getElementById("rooms-projector")
  );
  var boardBoxes = /** @type {HTMLInputElement[]} */ (
    Array.from(document.querySelectorAll("#rooms-board input"))
  );
  var accessInput = /** @type {HTMLInputElement} */ (
    document.getElementById("rooms-access")
  );
  var equipmentInput = /** @type {HTMLTextAreaElement} */ (
    document.getElementById("rooms-equipment")
  );
  var cancelButton = document.getElementById("rooms-cancel");

  // The editor card lives in a table row of its own while a room is edited, and goes back here
  // (hidden) when it is closed.
  var editHome = editCard.parentNode;
  var editHomeNext = editCard.nextSibling;
  var editRow = document.createElement("tr");
  editRow.className = "rooms-edit-row";
  var editCell = document.createElement("td");
  editCell.colSpan = 8;
  editRow.appendChild(editCell);

  // The board labels: literal keys, so the key check reads them.
  var BOARD_KEYS = {
    whiteboard: "rooms.boardWhiteboard",
    blackboard: "rooms.boardBlackboard",
    smartboard: "rooms.boardSmartboard",
    none: "rooms.boardNone",
  };

  var PAGE_SIZE = 15;

  var state = {
    rooms: [],
    facultyNames: {},
    editing: null,
    request: 0,
    page: 0,
  };

  function setStatus(key, isError) {
    statusLine.hidden = false;
    statusLine.textContent = t(key);
    statusLine.className = isError ? "notice notice--error" : "notice";
  }

  function hideStatus() {
    statusLine.hidden = true;
    statusLine.textContent = "";
  }

  function yesNo(value) {
    return value ? t("rooms.yes") : t("rooms.no");
  }

  // Projector: null is unspecified (the admin has not said), true and false are yes and no.
  function projectorLabel(value) {
    if (value == null) return t("rooms.unspecified");
    return yesNo(value);
  }

  // The kinds of board, e.g. "Whiteboard, Blackboard"; nothing set is unspecified.
  function boardLabel(values) {
    return values.length
      ? values.map((value) => t(BOARD_KEYS[value])).join(", ")
      : t("rooms.unspecified");
  }

  function seatsLabel(room) {
    return room.capacity == null
      ? t("rooms.seatsUnknown")
      : String(room.capacity);
  }

  function facultyLabel(room) {
    return room.faculty_id
      ? state.facultyNames[room.faculty_id]
      : t("common.campus");
  }

  function placeholderOption(text) {
    var option = document.createElement("option");
    option.value = "";
    option.textContent = text;
    return option;
  }

  // The faculties, then "Campus". Keeps the choice that is on screen.
  function loadFaculties() {
    var chosen = facultySelect.value;
    return api
      .faculties()
      .then((faculties) => {
        state.facultyNames = {};
        facultySelect.textContent = "";
        facultySelect.appendChild(
          placeholderOption(t("adminHistory.allFaculties")),
        );
        var campus = document.createElement("option");
        campus.value = "campus";
        campus.textContent = t("common.campus");
        facultySelect.appendChild(campus);
        faculties.forEach((faculty) => {
          state.facultyNames[faculty.id] = faculty.name;
          var option = document.createElement("option");
          option.value = faculty.id;
          option.textContent = faculty.name;
          facultySelect.appendChild(option);
        });
        facultySelect.value = chosen;
      })
      .catch(() => {
        setStatus("rooms.loadError", true);
      });
  }

  // The rooms of the chosen faculty (or campus), or every room when no faculty is chosen.
  // An older answer that arrives after a newer request is ignored.
  function loadRooms() {
    var request = ++state.request;
    return api
      .adminClassrooms(facultySelect.value || undefined)
      .then((rooms) => {
        if (request !== state.request) return;
        state.rooms = rooms;
        render();
      })
      .catch(() => {
        setStatus("rooms.loadError", true);
      });
  }

  function cell(text) {
    var td = document.createElement("td");
    td.textContent = text;
    return td;
  }

  function row(room) {
    var tr = document.createElement("tr");
    tr.appendChild(cell(room.name));
    tr.appendChild(cell(facultyLabel(room)));
    tr.appendChild(cell(seatsLabel(room)));
    tr.appendChild(cell(yesNo(room.is_bookable)));
    tr.appendChild(cell(projectorLabel(room.has_projector)));
    tr.appendChild(cell(boardLabel(room.board_types)));
    tr.appendChild(cell(room.access_notes || t("rooms.unspecified")));

    var actions = document.createElement("td");
    var edit = document.createElement("button");
    edit.className = "btn btn-secondary btn-small";
    edit.type = "button";
    edit.textContent = t("rooms.edit");
    edit.setAttribute("aria-label", t("rooms.editAria", { name: room.name }));
    edit.addEventListener("click", () => {
      openEditor(room);
      if (editCard.scrollIntoView) {
        editCard.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    });
    actions.appendChild(edit);
    tr.appendChild(actions);
    return tr;
  }

  // Draws the rooms whose name contains the search text (ignoring case), 15 to a page.
  function render() {
    var query = searchInput.value.trim().toLowerCase();
    var shown = state.rooms.filter(
      (room) => room.name.toLowerCase().indexOf(query) !== -1,
    );
    var total = shown.length;
    var start = state.page * PAGE_SIZE;
    var pageItems = shown.slice(start, start + PAGE_SIZE);

    // The editor card goes back home first, so clearing the table does not take it along.
    editHome.insertBefore(editCard, editHomeNext);
    editRow.remove();
    body.textContent = "";
    var editorShown = false;
    pageItems.forEach((room) => {
      body.appendChild(row(room));
      if (room.id === state.editing) {
        editCell.appendChild(editCard);
        body.appendChild(editRow);
        editorShown = true;
      }
    });
    editCard.hidden = !editorShown;
    emptyCard.hidden = total > 0;
    pager.hidden = total === 0;
    if (total > 0) {
      const from = start + 1;
      const to = Math.min(start + PAGE_SIZE, total);
      rangeLabel.textContent = t("adminHistory.range", {
        from: from,
        to: to,
        total: total,
      });
    } else {
      rangeLabel.textContent = "";
    }
    prevButton.disabled = state.page === 0;
    nextButton.disabled = start + PAGE_SIZE >= total;
  }

  function openEditor(room) {
    state.editing = room.id;
    editTitle.textContent = t("rooms.editTitle", { name: room.name });
    editSub.textContent = facultyLabel(room) + " · " + seatsLabel(room);
    bookableInput.checked = Boolean(room.is_bookable);
    projectorInput.checked = room.has_projector === true;
    boardBoxes.forEach((box) => {
      box.checked = room.board_types.indexOf(box.value) !== -1;
    });
    accessInput.value = room.access_notes || "";
    equipmentInput.value = room.equipment_notes || "";
    render();
  }

  function closeEditor() {
    state.editing = null;
    render();
  }

  // Sends the form. No board ticked is an empty list; blank notes are sent as they are
  // (the backend trims them and stores null for blank text).
  function save() {
    var room = state.rooms.filter((item) => item.id === state.editing)[0];
    var payload = {
      is_bookable: bookableInput.checked,
      board_types: boardBoxes
        .filter((box) => box.checked)
        .map((box) => box.value),
      access_notes: accessInput.value,
      equipment_notes: equipmentInput.value,
    };
    // The projector is sent only when the box was changed: unspecified (null) shows unticked, and an
    // untouched box must not turn it into "no".
    if (projectorInput.checked !== (room.has_projector === true)) {
      payload.has_projector = projectorInput.checked;
    }
    return api
      .patchAdminClassroom(state.editing, payload)
      .then((saved) => {
        state.rooms = state.rooms.map((room) =>
          room.id === saved.id ? saved : room,
        );
        render();
        closeEditor();
        setStatus("rooms.saved");
      })
      .catch((error) => {
        setStatus(
          error.status === 422 ? "rooms.invalid" : "rooms.saveError",
          true,
        );
      });
  }

  tab.addEventListener("click", () => {
    state.page = 0;
    hideStatus();
    loadFaculties();
    loadRooms();
  });
  facultySelect.addEventListener("change", () => {
    state.page = 0;
    loadRooms();
  });
  searchInput.addEventListener("input", () => {
    state.page = 0;
    render();
  });
  prevButton.addEventListener("click", () => {
    state.page -= 1;
    render();
  });
  nextButton.addEventListener("click", () => {
    state.page += 1;
    render();
  });
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    save();
  });
  cancelButton.addEventListener("click", closeEditor);
  // "No board" cannot go with another kind: ticking one clears the other side.
  boardBoxes.forEach((box) => {
    box.addEventListener("change", () => {
      if (!box.checked) return;
      boardBoxes.forEach((other) => {
        if (other !== box && (box.value === "none" || other.value === "none")) {
          other.checked = false;
        }
      });
    });
  });

  // Labels built by the script are built again in the new language, and the open editor too.
  document.addEventListener("unispace:langchange", () => {
    loadFaculties();
    render();
    if (state.editing) {
      const editing = state.rooms.filter(
        (room) => room.id === state.editing,
      )[0];
      openEditor(editing);
    }
  });
})();
