/*
 * Announcements page (C-014, D-041). Everyone signed in sees the list the backend returns for
 * them (a student: their group's; a professor: their subjects'; an admin: all). A professor or an
 * admin also gets the form. A professor picks one of their subjects and some of its groups; an
 * admin picks a faculty, any groups, and may name a subject. The author or an admin deletes an
 * announcement after a confirmation on the card.
 *
 * Titles, messages, subjects, group names and author names come from the backend and are shown as
 * they arrive (D-012); the words around them come from the dictionaries.
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;

  var list = document.getElementById("ann-list");
  if (!list) return;
  var statusLine = document.getElementById("ann-status");
  var emptyBox = document.getElementById("ann-empty");
  var post = document.getElementById("ann-post");
  var unlinked = document.getElementById("ann-unlinked");
  var form = document.getElementById("ann-form");
  var formError = document.getElementById("ann-form-error");
  var facultyField = document.getElementById("ann-faculty-field");
  var facultySelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("ann-faculty")
  );
  var subjectSelectField = document.getElementById("ann-subject-select-field");
  var subjectSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("ann-subject")
  );
  var subjectTextField = document.getElementById("ann-subject-text-field");
  var subjectText = /** @type {HTMLInputElement} */ (
    document.getElementById("ann-subject-text")
  );
  var kindSelect = /** @type {HTMLSelectElement} */ (
    document.getElementById("ann-kind")
  );
  var groupsBox = document.getElementById("ann-groups");
  var groupsHint = document.getElementById("ann-groups-hint");
  var titleInput = /** @type {HTMLInputElement} */ (
    document.getElementById("ann-title")
  );
  var dateInput = /** @type {HTMLInputElement} */ (
    document.getElementById("ann-date")
  );
  var messageInput = /** @type {HTMLTextAreaElement} */ (
    document.getElementById("ann-message")
  );
  var submit = /** @type {HTMLButtonElement} */ (
    document.getElementById("ann-submit")
  );

  // Every key is written out so that the i18n key check can see it.
  var KINDS = {
    note: { key: "announce.kindNote", pill: "pill--info" },
    cancelled: { key: "announce.kindCancelled", pill: "pill--busy" },
    room_changed: { key: "announce.kindRoomChanged", pill: "pill--soon" },
    moved: { key: "announce.kindMoved", pill: "pill--info" },
    exam: { key: "announce.kindExam", pill: "pill--soon" },
  };

  var state = {
    user: null,
    items: [],
    kind: "",
    deleting: null, // the id of the card asking "are you sure?"
    subjects: [], // the professor's: [{ name, groups: [{ id, name }] }]
    requestNumber: 0,
  };

  function locale() {
    return window.UniSpaceI18n.current();
  }

  function element(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function setStatus(key, isError) {
    statusLine.textContent = key ? t(key) : "";
    statusLine.className = isError ? "notice notice--error" : "muted";
  }

  function showFormMessage(key, isError) {
    formError.hidden = !key;
    formError.textContent = key ? t(key) : "";
    formError.className = isError ? "notice notice--error mt-3" : "notice mt-3";
    formError.setAttribute("role", isError ? "alert" : "status");
  }

  function parseDay(text) {
    var parts = text.split("-").map(Number);
    return new Date(parts[0], parts[1] - 1, parts[2]);
  }

  function dayText(text) {
    return parseDay(text).toLocaleDateString(locale(), {
      weekday: "short",
      day: "numeric",
      month: "short",
    });
  }

  function whenText(iso) {
    return new Date(iso).toLocaleString(locale(), {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  // ---- The list ----

  function card(item) {
    var kind = KINDS[item.kind];
    var article = element("article", "card");
    var meta = element("div", "card__meta");
    meta.appendChild(element("span", "pill " + kind.pill, t(kind.key)));
    var when = whenText(item.created_at);
    meta.appendChild(
      element(
        "span",
        "muted",
        item.is_automatic ? when + " · " + t("announce.automatic") : when,
      ),
    );
    article.appendChild(meta);
    article.appendChild(element("h2", "", item.title));
    var message = element("p", "muted", item.message);
    message.style.whiteSpace = "pre-line";
    article.appendChild(message);
    var tags = element("div", "card__actions");
    if (item.subject_name)
      tags.appendChild(
        element(
          "span",
          "tag",
          t("announce.subjectTag", { name: item.subject_name }),
        ),
      );
    if (item.groups.length)
      tags.appendChild(
        element(
          "span",
          "tag",
          t(item.groups.length === 1 ? "announce.group" : "announce.groups", {
            names: item.groups.join(", "),
          }),
        ),
      );
    if (item.event_date)
      tags.appendChild(element("span", "tag", dayText(item.event_date)));
    if (item.author_name && !item.is_automatic)
      tags.appendChild(
        element("span", "tag", t("announce.by", { name: item.author_name })),
      );
    if (item.can_delete) addDelete(tags, article, item);
    article.appendChild(tags);
    return article;
  }

  function addDelete(tags, article, item) {
    if (state.deleting === item.id) {
      article.querySelector("p").textContent = t("announce.deleteAsk");
      const yes = element(
        "button",
        "btn btn-primary btn-small",
        t("announce.deleteYes"),
      );
      yes.type = "button";
      yes.addEventListener("click", () => remove(item.id));
      const no = element(
        "button",
        "btn btn-ghost btn-small",
        t("announce.deleteNo"),
      );
      no.type = "button";
      no.addEventListener("click", () => {
        state.deleting = null;
        render();
      });
      tags.textContent = "";
      tags.appendChild(yes);
      tags.appendChild(no);
      return;
    }
    var button = element(
      "button",
      "btn btn-ghost btn-small",
      t("announce.delete"),
    );
    button.type = "button";
    button.addEventListener("click", () => {
      state.deleting = item.id;
      render();
    });
    tags.appendChild(button);
  }

  function render() {
    list.textContent = "";
    var shown = state.items.filter(
      (item) => !state.kind || item.kind === state.kind,
    );
    for (const item of shown) {
      list.appendChild(card(item));
    }
    emptyBox.hidden = shown.length > 0 || statusLine.textContent !== "";
  }

  function load() {
    var request = ++state.requestNumber;
    setStatus("announce.loading");
    emptyBox.hidden = true;
    return api
      .announcements({ limit: 200 })
      .then((items) => {
        if (request !== state.requestNumber) return;
        state.items = items;
        setStatus("");
        render();
      })
      .catch(() => {
        if (request !== state.requestNumber) return;
        state.items = [];
        setStatus("announce.error", true);
        render();
      });
  }

  function remove(id) {
    api
      .deleteAnnouncement(id)
      .then(() => {
        state.deleting = null;
        return load();
      })
      .catch(() => {
        state.deleting = null;
        render();
        setStatus("announce.deleteError", true);
      });
  }

  // ---- The form ----

  function checked() {
    return Array.from(
      groupsBox.querySelectorAll("input[type=checkbox]:checked"),
    ).map((box) => /** @type {HTMLInputElement} */ (box).value);
  }

  function fillGroups(groups) {
    groupsBox.textContent = "";
    groupsHint.hidden = groups.length > 0;
    groups.forEach((group) => {
      var label = element("label", "check");
      var box = document.createElement("input");
      box.type = "checkbox";
      box.value = group.id;
      label.appendChild(box);
      label.appendChild(document.createTextNode(" " + group.name));
      groupsBox.appendChild(label);
    });
  }

  function fillSubjects() {
    subjectSelect.textContent = "";
    var first = element("option", "", t("announce.subjectChoose"));
    first.value = "";
    subjectSelect.appendChild(first);
    state.subjects.forEach((subject) => {
      var option = element("option", "", subject.name);
      option.value = subject.name;
      subjectSelect.appendChild(option);
    });
  }

  function onSubject() {
    var found = state.subjects.find(
      (subject) => subject.name === subjectSelect.value,
    );
    fillGroups(found ? found.groups : []);
  }

  function loadFacultyGroups() {
    fillGroups([]);
    if (!facultySelect.value) return;
    var wanted = facultySelect.value;
    api
      .groups(wanted)
      .then((groups) => {
        if (facultySelect.value === wanted) fillGroups(groups);
      })
      .catch(() => showFormMessage("announce.groupsError", true));
  }

  function setupProfessor() {
    subjectSelect.addEventListener("change", onSubject);
    return api
      .professorSubjects()
      .then((data) => {
        if (!data.linked) {
          unlinked.hidden = false;
          form.hidden = true;
          return;
        }
        state.subjects = data.subjects;
        fillSubjects();
      })
      .catch(() => showFormMessage("announce.subjectsError", true));
  }

  function setupAdmin() {
    facultyField.hidden = false;
    subjectSelectField.hidden = true;
    subjectTextField.hidden = false;
    facultySelect.addEventListener("change", loadFacultyGroups);
    return api
      .faculties()
      .then((faculties) => {
        faculties.forEach((faculty) => {
          var option = element("option", "", faculty.name);
          option.value = faculty.id;
          facultySelect.appendChild(option);
        });
        loadFacultyGroups();
      })
      .catch(() => showFormMessage("announce.groupsError", true));
  }

  // The first problem with the form, as a dictionary key, or null.
  function problem(isAdmin, groupIds) {
    if (!isAdmin && !subjectSelect.value) return "announce.errSubject";
    if (!groupIds.length) return "announce.errGroups";
    if (!titleInput.value.trim()) return "announce.errTitle";
    if (!messageInput.value.trim()) return "announce.errMessage";
    return null;
  }

  function onSubmit(event) {
    event.preventDefault();
    var isAdmin = state.user.role === "ADMIN";
    var groupIds = checked();
    var found = problem(isAdmin, groupIds);
    if (found) return showFormMessage(found, true);
    showFormMessage("");
    submit.disabled = true;
    api
      .postAnnouncement({
        subject_name: isAdmin ? subjectText.value : subjectSelect.value,
        group_ids: groupIds,
        kind: kindSelect.value,
        title: titleInput.value,
        message: messageInput.value,
        event_date: dateInput.value || null,
      })
      .then(() => {
        titleInput.value = "";
        messageInput.value = "";
        dateInput.value = "";
        Array.from(groupsBox.querySelectorAll("input")).forEach((box) => {
          /** @type {HTMLInputElement} */ (box).checked = false;
        });
        showFormMessage("announce.posted", false);
        return load();
      })
      .catch((error) => {
        showFormMessage(
          error.status === 403 || error.status === 400
            ? "announce.errRefused"
            : "announce.errPost",
          true,
        );
      })
      .then(() => {
        submit.disabled = false;
      });
  }

  Array.from(document.querySelectorAll("[data-ann-kind]")).forEach((chip) => {
    chip.addEventListener("click", () => {
      state.kind = /** @type {HTMLElement} */ (chip).dataset.annKind;
      document.querySelectorAll("[data-ann-kind]").forEach((other) => {
        other.setAttribute("aria-pressed", String(other === chip));
      });
      render();
    });
  });
  form.addEventListener("submit", onSubmit);

  window.UniSpaceAuth.ready.then((user) => {
    state.user = user;
    load();
    if (!user) return;
    if (user.role === "ADMIN") {
      post.hidden = false;
      setupAdmin();
    } else if (user.role === "PROFESSOR") {
      post.hidden = false;
      setupProfessor();
    }
  });
})();
