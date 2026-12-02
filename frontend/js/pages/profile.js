/*
 * Profile page (students only): the account, and the faculty and group the student chose on first
 * sign-in (D-022), which they can change here. Saving uses the same endpoint as that first step
 * (PUT /api/me/study-profile). The server decides who is a student and which groups a faculty has;
 * this page only shows the choice. Anyone who is not a student is sent to the home page.
 *
 * Faculty and group names come from the backend and are shown as they arrive (D-012).
 */
(() => {
  var t = window.UniSpaceI18n.t;
  var api = window.UniSpaceApi;

  function $(id) {
    return document.getElementById(id);
  }

  var form = $("pf-form");
  if (!form) return;

  var state = {
    faculties: [],
    facultiesFailed: false,
    facultyId: "",
    groups: [],
    groupsFailed: false,
    loadingGroups: false,
    groupId: "",
    saved: { facultyId: "", groupId: "" },
    busy: false,
    message: null, // { key, params, error }
  };

  function option(value, label) {
    var element = document.createElement("option");
    element.value = value;
    element.textContent = label;
    return element;
  }

  function fill(select, placeholder, items, value) {
    select.textContent = "";
    select.appendChild(option("", placeholder));
    for (const item of items) {
      select.appendChild(option(item.id, item.name));
    }
    select.value = value;
  }

  function render() {
    var facultySelect = /** @type {HTMLSelectElement} */ ($("pf-faculty"));
    var groupSelect = /** @type {HTMLSelectElement} */ ($("pf-group"));
    var empty =
      !!state.facultyId &&
      !state.loadingGroups &&
      !state.groupsFailed &&
      state.groups.length === 0;
    var placeholder = t("profile.pickGroup");
    if (!state.facultyId) placeholder = t("profile.chooseFacultyFirst");
    else if (state.loadingGroups) placeholder = t("profile.loading");
    fill(
      facultySelect,
      t("profile.pickFaculty"),
      state.faculties,
      state.facultyId,
    );
    fill(groupSelect, placeholder, state.groups, state.groupId);
    facultySelect.disabled = state.busy || state.facultiesFailed;
    groupSelect.disabled =
      !state.facultyId ||
      state.loadingGroups ||
      state.groupsFailed ||
      empty ||
      state.busy;
    $("pf-hint").hidden = !empty;
    $("pf-hint").textContent = empty ? t("profile.noGroups") : "";
    var loadFailed = state.facultiesFailed || state.groupsFailed;
    $("pf-error").hidden = !loadFailed;
    $("pf-error-text").textContent = loadFailed ? t("profile.loadFailed") : "";
    var message = $("pf-message");
    message.hidden = !state.message;
    message.textContent = state.message
      ? t(state.message.key, state.message.params)
      : "";
    message.className = state.message?.error
      ? "notice notice--error mt-3"
      : "notice mt-3";
    var save = /** @type {HTMLButtonElement} */ ($("pf-save"));
    save.textContent = t(state.busy ? "profile.saving" : "profile.save");
    save.disabled =
      state.busy || !state.groupId || state.groupId === state.saved.groupId;
  }

  function loadFaculties() {
    state.facultiesFailed = false;
    render();
    api
      .faculties()
      .then((list) => {
        state.faculties = list;
      })
      .catch(() => {
        state.facultiesFailed = true;
      })
      .then(render);
  }

  // Each load is tied to the faculty it was asked for: an answer that arrives after another
  // faculty was chosen is dropped. `keep` is the group to leave chosen (the saved one at the start).
  function loadGroups(keep) {
    var asked = state.facultyId;
    state.groups = [];
    state.groupsFailed = false;
    state.loadingGroups = true;
    state.groupId = "";
    render();
    api
      .groups(asked)
      .then((list) => {
        if (asked !== state.facultyId) return;
        state.groups = list;
        if (list.some((group) => group.id === keep)) state.groupId = keep;
      })
      .catch(() => {
        if (asked === state.facultyId) state.groupsFailed = true;
      })
      .then(() => {
        if (asked !== state.facultyId) return;
        state.loadingGroups = false;
        render();
      });
  }

  function onFaculty() {
    state.facultyId = /** @type {HTMLSelectElement} */ ($("pf-faculty")).value;
    state.message = null;
    if (state.facultyId) {
      loadGroups("");
    } else {
      state.groups = [];
      state.groupsFailed = false;
      state.loadingGroups = false;
      state.groupId = "";
      render();
    }
  }

  function onGroup() {
    state.groupId = /** @type {HTMLSelectElement} */ ($("pf-group")).value;
    state.message = null;
    render();
  }

  function retry() {
    if (state.facultiesFailed) loadFaculties();
    else
      loadGroups(
        state.facultyId === state.saved.facultyId ? state.saved.groupId : "",
      );
  }

  function onSubmit(event) {
    event.preventDefault();
    if (
      state.busy ||
      !state.facultyId ||
      !state.groupId ||
      state.groupId === state.saved.groupId
    )
      return;
    state.busy = true;
    state.message = null;
    render();
    api
      .saveStudyProfile(state.facultyId, state.groupId)
      .then(() => {
        state.saved = { facultyId: state.facultyId, groupId: state.groupId };
        var group = state.groups.find((item) => item.id === state.groupId);
        state.message = {
          key: "profile.saved",
          params: { group: group.name },
          error: false,
        };
      })
      .catch(() => {
        state.message = { key: "profile.saveFailed", error: true };
      })
      .then(() => {
        state.busy = false;
        render();
      });
  }

  window.UniSpaceAuth.ready.then((user) => {
    if (!user || user.role !== "STUDENT") {
      window.location.replace("/");
      return;
    }
    $("pf-name").textContent = user.name;
    $("pf-email").textContent = user.email;
    $("pf-role").textContent = window.UniSpaceAuth.roleLabel(user.role);
    state.facultyId = user.faculty_id || "";
    state.saved = {
      facultyId: state.facultyId,
      groupId: user.study_formation_id || "",
    };
    $("pf-faculty").addEventListener("change", onFaculty);
    $("pf-group").addEventListener("change", onGroup);
    $("pf-retry").addEventListener("click", retry);
    form.addEventListener("submit", onSubmit);
    document.addEventListener("unispace:langchange", render);
    loadFaculties();
    if (state.facultyId) loadGroups(state.saved.groupId);
    else render();
  });
})();
