/*
 * Admin: the Data import tab (D-032, D-033, C-012). A button starts the import of the timetable and the
 * professors on the server; the tab then asks for its state every 3 seconds until it ends, and
 * shows the faculties held for confirmation, the counts, what to check, what could not be
 * imported. A held faculty is applied by a new run that names it. The conflicts to resolve are a
 * section of their own, which the admin can accept one or many at a time.
 * Room names and titles are shown as they arrive (D-012); the words around them are translated.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;
  var POLL_MS = 3000;
  var PAGE_SIZE = 15; // conflicts to a page

  var tab = document.querySelector('[role="tab"][data-tab="import"]');
  var startButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("imp-start")
  );
  var statusLine = document.getElementById("imp-status");
  var resultBox = document.getElementById("imp-result");
  var counts = document.getElementById("imp-counts");
  var problemsBlock = document.getElementById("imp-problems-block");
  var problems = document.getElementById("imp-problems");
  var conflictsBlock = document.getElementById("imp-conflicts-block");
  var noConflicts = document.getElementById("imp-no-conflicts");
  var conflictsBody = document.getElementById("imp-conflicts-body");
  var conflictsError = document.getElementById("imp-conflicts-error");
  var conflictsCount = document.getElementById("imp-conflicts-count");
  var conflictRows = document.getElementById("imp-conflicts");
  var typeFilter = /** @type {HTMLSelectElement} */ (
    document.getElementById("imp-conflict-type")
  );
  var facultyFilter = /** @type {HTMLSelectElement} */ (
    document.getElementById("imp-conflict-faculty")
  );
  var selectAll = /** @type {HTMLInputElement} */ (
    document.getElementById("imp-select-all")
  );
  var selectAllLabel = document.getElementById("imp-select-all-label");
  var pager = document.getElementById("imp-pager");
  var prevButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("imp-prev")
  );
  var nextButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("imp-next")
  );
  var rangeLabel = document.getElementById("imp-range");
  var acceptButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("imp-accept-selected")
  );
  var meta = document.getElementById("imp-meta");
  var heldBlock = document.getElementById("imp-held-block");
  var held = document.getElementById("imp-held");
  var confirmButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("imp-confirm")
  );
  var reviewBlock = document.getElementById("imp-review-block");
  var review = document.getElementById("imp-review");
  var peopleBlock = document.getElementById("imp-people-block");
  var people = document.getElementById("imp-people");
  var skippedBlock = document.getElementById("imp-skipped-block");
  var skippedTitle = document.getElementById("imp-skipped-title");
  var skipped = document.getElementById("imp-skipped");
  var DAYS = [
    "day.mon",
    "day.tue",
    "day.wed",
    "day.thu",
    "day.fri",
    "day.sat",
    "day.sun",
  ];

  // Literal keys, so the key check reads them.
  var STEPS = {
    faculties: "admin.import.stepFaculties",
    planning_units: "admin.import.stepPlanningUnits",
    schedules: "admin.import.stepSchedules",
    timetable: "admin.import.stepTimetable",
    professors: "admin.import.stepProfessors",
    clashes: "admin.import.stepClashes",
  };
  var PROBLEMS = {
    planning: "admin.import.problemPlanning",
    no_unit: "admin.import.problemNoUnit",
    download: "admin.import.problemDownload",
    empty: "admin.import.problemEmpty",
    load: "admin.import.problemLoad",
    professors: "admin.import.problemProfessors",
    professors_save: "admin.import.problemProfessorsSave",
  };
  var SIDES = {
    imported: "admin.import.sideImported",
    added: "admin.import.sideAdded",
    exam: "admin.import.sideExam",
  };
  var SHARED = {
    room: "admin.import.sharedRoom",
    professor: "admin.import.sharedProfessor",
    group: "admin.import.sharedGroup",
  };
  var PARITY = {
    ALL: "admin.import.everyWeek",
    ODD: "admin.import.oddWeeks",
    EVEN: "admin.import.evenWeeks",
  };

  var current = null; // the last state the server answered
  var errorKey = "";
  var request = 0;
  var timer = 0;
  var ticked = new Set(); // the held faculties the admin ticked
  var found = null; // the conflicts: { items, accepted }
  var chosen = new Set(); // fingerprints of the selected conflicts
  var page = 0; // the page of conflicts shown, from 0
  var conflictError = "";
  var accepting = false;

  function element(tag, text) {
    var node = document.createElement(tag);
    node.textContent = text;
    return node;
  }

  function withFaculties(text, key) {
    var codes = current.completed || [];
    return codes.length
      ? text + " " + t(key, { list: codes.join(", ") })
      : text;
  }

  function statusText() {
    if (errorKey) return t(errorKey);
    if (current.status === "running")
      return withFaculties(
        t("admin.import.running", {
          step: t(STEPS[current.step] || STEPS.faculties),
        }),
        "admin.import.doneFaculties",
      );
    if (current.status === "failed")
      return withFaculties(
        t("admin.import.failed", {
          step: t(STEPS[current.step] || STEPS.faculties),
        }),
        "admin.import.savedFaculties",
      );
    if (current.status === "done")
      return t("admin.import.done", {
        time: new Date(current.finished_at).toLocaleString(
          window.UniSpaceI18n.current(),
        ),
      });
    return "";
  }

  function row(body, texts) {
    var line = document.createElement("tr");
    texts.forEach((text) => {
      line.appendChild(element("td", text));
    });
    body.appendChild(line);
    return line;
  }

  function list(node, texts) {
    node.textContent = "";
    texts.forEach((text) => {
      node.appendChild(element("li", text));
    });
  }

  function renderCounts(result) {
    var lines = [];
    var schedule = result.schedule;
    if (schedule) {
      lines.push(t("admin.import.classes", schedule));
      lines.push(t("admin.import.classesGone", schedule));
      if (schedule.kept_edited)
        lines.push(t("admin.import.keptEdited", { n: schedule.kept_edited }));
    }
    if (result.professors)
      lines.push(t("admin.import.professorCounts", result.professors));
    list(counts, lines);
  }

  function renderHeld(result) {
    held.textContent = "";
    result.held.forEach((item) => {
      var line = row(held, [
        "",
        item.faculty,
        t("admin.import.lost", {
          lost: item.lost,
          total: item.total,
          share: Math.round((item.lost * 100) / item.total),
        }),
      ]);
      var box = document.createElement("input");
      box.type = "checkbox";
      box.checked = ticked.has(item.faculty);
      box.setAttribute(
        "aria-label",
        t("admin.import.confirmOne", { faculty: item.faculty }),
      );
      box.addEventListener("change", () => {
        if (box.checked) ticked.add(item.faculty);
        else ticked.delete(item.faculty);
        confirmButton.disabled = ticked.size === 0;
      });
      line.firstElementChild.appendChild(box);
    });
    heldBlock.hidden = result.held.length === 0;
    confirmButton.disabled = ticked.size === 0;
  }

  function renderChecks(result) {
    review.textContent = "";
    result.review.forEach((item) => {
      row(review, [
        item.faculty,
        item.room + ", " + t(DAYS[item.day - 1]) + " " + item.start,
        item.professor || "",
        item.moves.join(", "),
      ]);
    });
    reviewBlock.hidden = result.review.length === 0;

    var lines = [
      ...result.email_changes.map((p) =>
        t("admin.import.emailKept", { name: p.name }),
      ),
      ...result.missing_professors.map((p) =>
        t("admin.import.professorGone", { name: p.name }),
      ),
      ...result.missing_groups.map((name) =>
        t("admin.import.groupEmpty", { name }),
      ),
    ];
    list(people, lines);
    peopleBlock.hidden = lines.length === 0;
  }

  // Reasons arrive from the server as they are (D-012).
  function renderSkipped(result) {
    var who = t("admin.import.professorsSource");
    var rows = [
      ...result.items.map((i) => [i.source, i.id, i.subject, i.reason]),
      ...result.skipped_professors.map((i) => [i.faculty, i.id, "", i.reason]),
      ...result.failed_professors.map((i) => [who, i.id, "", i.reason]),
      ...result.professor_warnings.map((text) => [who, "", "", text]),
      ...result.errors.map((text) => ["", "", "", text]),
    ];
    skipped.textContent = "";
    rows.forEach((cells) => {
      row(
        skipped,
        cells.map((cell) => String(cell ?? "")),
      );
    });
    skippedTitle.textContent = t("admin.import.skippedTitle", {
      n: rows.length,
    });
    skippedBlock.hidden = rows.length === 0;
  }

  function renderResult(result) {
    meta.textContent = t(
      current.source === "cli"
        ? "admin.import.fromCli"
        : "admin.import.fromPanel",
    );
    renderHeld(result);
    renderCounts(result);
    renderChecks(result);

    // A held faculty has its own section.
    var found = result.problems.filter((problem) => problem.kind !== "held");
    list(
      problems,
      found.map((problem) =>
        t(PROBLEMS[problem.kind], { faculty: problem.faculty || "" }),
      ),
    );
    problemsBlock.hidden = found.length === 0;
    renderSkipped(result);
  }

  function when(item) {
    if (item.date) return item.date + " " + item.start + "–" + item.end;
    return (
      t(DAYS[item.weekday - 1]) +
      " " +
      item.start +
      "–" +
      item.end +
      ", " +
      t(PARITY[item.parity])
    );
  }

  function sharedText(shared) {
    var parts = [];
    if (shared.room) parts.push(t(SHARED.room, { name: shared.room }));
    if (shared.professor)
      parts.push(t(SHARED.professor, { name: shared.professor }));
    shared.groups.forEach((name) => {
      parts.push(t(SHARED.group, { name }));
    });
    return parts.join("; ");
  }

  function sideText(side) {
    // Each side's own room and times: the overlap alone does not say what would be accepted.
    var where = side.room + ", " + side.start + "–" + side.end;
    if (side.kind === "booking")
      return (
        t("admin.import.sideBooking", { title: side.title }) + " · " + where
      );
    var text = [side.title, side.professor, side.groups.join(", "), where]
      .filter(Boolean)
      .join(" · ");
    var about = [side.faculty, t(SIDES[side.kind])].filter(Boolean);
    return text + " (" + about.join(", ") + ")";
  }

  function visibleConflicts() {
    var type = typeFilter.value;
    var faculty = facultyFilter.value;
    return found.items.filter(
      (item) =>
        (!type || item.types.includes(type)) &&
        (!faculty || item.faculties.includes(faculty)),
    );
  }

  // The conflicts of the current page. A page past the end (after accepting the last ones) steps back.
  function pageConflicts() {
    var all = visibleConflicts();
    page = Math.min(page, Math.max(0, Math.ceil(all.length / PAGE_SIZE) - 1));
    return all.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  }

  function fillFaculties() {
    var codes = [...new Set(found.items.flatMap((item) => item.faculties))];
    var selected = facultyFilter.value;
    while (facultyFilter.options.length > 1) facultyFilter.remove(1);
    codes.sort().forEach((code) => {
      facultyFilter.add(new Option(code, code));
    });
    facultyFilter.value = codes.includes(selected) ? selected : "";
  }

  // "Select all" ticks the page that is shown; the ticks of other pages stay, and Accept takes
  // every tick that the filters still show.
  function updateSelection() {
    var shown = pageConflicts();
    var onPage = shown.filter((item) => chosen.has(item.fingerprint)).length;
    var picked = visibleConflicts().filter((item) =>
      chosen.has(item.fingerprint),
    ).length;
    selectAll.checked = shown.length > 0 && onPage === shown.length;
    selectAllLabel.textContent = t("admin.import.selectAll", {
      n: shown.length,
    });
    acceptButton.disabled = accepting || picked === 0;
  }

  function renderPager() {
    var total = visibleConflicts().length;
    var start = page * PAGE_SIZE;
    pager.hidden = total === 0;
    rangeLabel.textContent =
      total === 0
        ? ""
        : t("adminHistory.range", {
            from: start + 1,
            to: Math.min(start + PAGE_SIZE, total),
            total: total,
          });
    prevButton.disabled = page === 0;
    nextButton.disabled = start + PAGE_SIZE >= total;
  }

  function renderConflicts() {
    // On its own, not part of the result: what waits stays in view while a run goes or after
    // one fails.
    conflictsBlock.hidden = !(
      conflictError ||
      current?.result ||
      found?.items.length ||
      found?.accepted
    );
    conflictsError.hidden = !conflictError;
    conflictsError.textContent = conflictError ? t(conflictError) : "";
    noConflicts.hidden = !found || found.items.length > 0;
    conflictsBody.hidden = !found || found.items.length === 0;
    conflictRows.textContent = "";
    if (!found) return;
    conflictsCount.textContent = t("admin.import.conflictCounts", {
      open: found.items.length,
      accepted: found.accepted,
    });
    fillFaculties();
    pageConflicts().forEach((item, index) => {
      var line = row(conflictRows, [
        "",
        when(item),
        sharedText(item.shared),
        sideText(item.first),
        sideText(item.second),
        "",
      ]);
      var box = document.createElement("input");
      box.type = "checkbox";
      box.checked = chosen.has(item.fingerprint);
      box.setAttribute(
        "aria-label",
        t("admin.import.selectOne", { n: page * PAGE_SIZE + index + 1 }),
      );
      box.addEventListener("change", () => {
        if (box.checked) chosen.add(item.fingerprint);
        else chosen.delete(item.fingerprint);
        updateSelection();
      });
      line.firstElementChild.appendChild(box);
      var button = document.createElement("button");
      button.type = "button";
      button.className = "btn";
      button.disabled = accepting;
      button.textContent = t("admin.import.accept");
      button.addEventListener("click", () => accept([item.fingerprint]));
      line.lastElementChild.appendChild(button);
    });
    renderPager();
    updateSelection();
  }

  function loadConflicts(mine) {
    return api
      .dataConflicts()
      .then((answer) => {
        if (mine !== request) return;
        found = answer;
        conflictError = "";
        renderConflicts();
      })
      .catch(() => {
        if (mine !== request) return;
        found = null;
        conflictError = "admin.import.conflictsError";
        renderConflicts();
      });
  }

  function accept(fingerprints) {
    accepting = true;
    renderConflicts();
    return api
      .acceptConflicts(fingerprints)
      .then((answer) => {
        found = answer;
        chosen.clear();
        conflictError = "";
      })
      .catch(() => {
        conflictError = "admin.import.acceptError";
      })
      .then(() => {
        accepting = false;
        renderConflicts();
      });
  }

  function render() {
    var text = statusText();
    var failed = Boolean(errorKey) || current?.status === "failed";
    statusLine.hidden = !text;
    statusLine.textContent = text;
    statusLine.className = failed ? "notice notice--error mt-3" : "notice mt-3";
    startButton.disabled = current?.status === "running";
    resultBox.hidden = !current?.result;
    if (current?.result) renderResult(current.result);
    renderConflicts();
  }

  function later() {
    window.clearTimeout(timer);
    timer = window.setTimeout(load, POLL_MS);
  }

  function load() {
    var mine = ++request;
    window.clearTimeout(timer);
    return api
      .dataImport()
      .then((state) => {
        if (mine !== request) return;
        current = state;
        errorKey = "";
        render();
        if (state.status === "running") later();
        // Read after every run, failed or not. While one goes, the list read before stays.
        if (state.status === "idle") return;
        if (state.status !== "running" || !found) loadConflicts(mine);
      })
      .catch(() => {
        if (mine !== request) return;
        errorKey = "admin.import.stateError";
        render();
        if (current?.status === "running") later();
      });
  }

  function start(confirm) {
    startButton.disabled = true;
    confirmButton.disabled = true;
    return api
      .startDataImport(confirm)
      .then(() => {
        ticked.clear();
        return load();
      })
      .catch((error) => {
        if (error.status === 409)
          return load().then(() => {
            // One is already running: follow it, or say so when it cannot be seen.
            if (current?.status === "running") return;
            errorKey = "admin.import.busy";
            render();
          });
        errorKey = "admin.import.startError";
        render();
      });
  }

  tab.addEventListener("click", load);
  startButton.addEventListener("click", () => start([]));
  confirmButton.addEventListener("click", () => start([...ticked]));
  function backToFirstPage() {
    page = 0;
    renderConflicts();
  }
  typeFilter.addEventListener("change", backToFirstPage);
  facultyFilter.addEventListener("change", backToFirstPage);
  prevButton.addEventListener("click", () => {
    page -= 1;
    renderConflicts();
  });
  nextButton.addEventListener("click", () => {
    page += 1;
    renderConflicts();
  });
  selectAll.addEventListener("change", () => {
    pageConflicts().forEach((item) => {
      if (selectAll.checked) chosen.add(item.fingerprint);
      else chosen.delete(item.fingerprint);
    });
    renderConflicts();
  });
  acceptButton.addEventListener("click", () =>
    accept(
      visibleConflicts()
        .map((item) => item.fingerprint)
        .filter((fingerprint) => chosen.has(fingerprint)),
    ),
  );
  document.addEventListener("unispace:langchange", () => {
    if (current || errorKey) render();
  });
})();
