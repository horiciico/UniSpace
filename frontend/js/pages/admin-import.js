/*
 * Admin: the Data import tab (D-032, C-012). A button starts the import of the timetable and the
 * professors on the server; the tab then asks for its state every 3 seconds until it ends, and
 * shows the faculties held for confirmation, the counts, what to check, what could not be
 * imported and the clashes to resolve. A held faculty is applied by a new run that names it.
 * Room names and titles are shown as they arrive (D-012); the words around them are translated.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;
  var POLL_MS = 3000;

  var tab = document.querySelector('[role="tab"][data-tab="import"]');
  var startButton = /** @type {HTMLButtonElement} */ (
    document.getElementById("imp-start")
  );
  var statusLine = document.getElementById("imp-status");
  var resultBox = document.getElementById("imp-result");
  var counts = document.getElementById("imp-counts");
  var problemsBlock = document.getElementById("imp-problems-block");
  var problems = document.getElementById("imp-problems");
  var noClashes = document.getElementById("imp-no-clashes");
  var clashesWrap = document.getElementById("imp-clashes-wrap");
  var clashes = document.getElementById("imp-clashes");
  var clashesBlock = document.getElementById("imp-clashes-block");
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
  var KINDS = {
    booking: "admin.import.whatBooking",
    class: "admin.import.whatClass",
    exam: "admin.import.whatExam",
  };
  var REASONS = {
    room: "admin.import.reasonRoom",
    professor: "admin.import.reasonProfessor",
    group: "admin.import.reasonGroup",
  };

  var current = null; // the last state the server answered
  var errorKey = "";
  var request = 0;
  var timer = 0;
  var ticked = new Set(); // the held faculties the admin ticked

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

    // A command-line run does not look for clashes.
    clashesBlock.hidden = current.source === "cli";
    clashes.textContent = "";
    result.clashes.forEach((clash) => {
      row(clashes, [
        clash.date + " " + clash.start + "–" + clash.end,
        clash.room,
        t(KINDS[clash.what]) + ": " + clash.title,
        clash.class_room + ", " + clash.class_start + "–" + clash.class_end,
        clash.reasons.map((reason) => t(REASONS[reason])).join(", "),
      ]);
    });
    clashesWrap.hidden = result.clashes.length === 0;
    noClashes.hidden = result.clashes.length !== 0;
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
  document.addEventListener("unispace:langchange", () => {
    if (current || errorKey) render();
  });
})();
