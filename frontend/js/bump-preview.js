/*
 * The bump preview (D-037, mock DS-unispace-bump-preview): what would move or be cancelled if the
 * new activity takes a slot, or why it cannot. Shared by the Move Activity and Schedule Exam
 * dialogs, the booking form and the admin approval. The server leaves pending requests out of the
 * plan. Titles and room names are shown as they arrive (D-012).
 *
 * UniSpaceBumpPreview.create(container) -> { show(plan, options), loading(), failed(), clear(),
 * redraw(), isOpen() }. `options`: mode ("move" | "exam" | "book" | "approve" | "request"),
 * changed, onConfirm(planToken), onBack(). The caller redraws on a language change.
 */
(() => {
  var t = window.UniSpaceI18n.t;

  // The reasons the server gives, in the user's language.
  var REASONS = {
    "2h cutoff": "bump.reasonCutoff",
    "occupied by equal or higher priority": "bump.reasonOutranked",
    "professor or group busy": "bump.reasonBusy",
    "unresolvable EXAM/FACULTY_EVENT/STUDENT_ORG": "bump.reasonUnresolvable",
  };
  var LEVELS = {
    1: "bump.level.student",
    2: "bump.level.organization",
    3: "bump.level.faculty",
    4: "bump.level.exam",
    5: "bump.level.course",
  };
  var CONFIRM = {
    move: "bump.confirmMove",
    exam: "bump.confirmExam",
    book: "bump.confirmBook",
    approve: "bump.confirmApprove",
    request: "bump.send",
  };

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text;
    return node;
  }

  function formatSlot(slot) {
    var parts = slot.date.split("-");
    var day = new Intl.DateTimeFormat(
      window.UniSpaceI18n.current() === "ro" ? "ro-RO" : "en-GB",
      { weekday: "short", day: "numeric", month: "short" },
    ).format(
      new Date(Number(parts[0]), Number(parts[1]) - 1, Number(parts[2])),
    );
    return (
      slot.room_name +
      " · " +
      day +
      " · " +
      slot.start_time +
      "–" +
      slot.end_time
    );
  }

  // One bumped activity: where it is now, and where it goes or that it is cancelled.
  function item(entry) {
    var row = el("li", "bump-item");
    var head = el("div", "bump-item__head");
    head.appendChild(el("strong", "", entry.title));
    head.appendChild(
      entry.to
        ? el("span", "pill", t(LEVELS[entry.level]))
        : el("span", "pill pill--bumped", t("bump.willCancel")),
    );
    row.appendChild(head);
    row.appendChild(
      el("p", "muted", t("bump.now", { slot: formatSlot(entry.from) })),
    );
    row.appendChild(
      entry.to
        ? el(
            "p",
            "bump-item__to",
            t("bump.movesTo", { slot: formatSlot(entry.to) }),
          )
        : el("p", "", t("bump.noAlternative")),
    );
    return row;
  }

  function addList(box, titleKey, entries) {
    if (!entries.length) return;
    box.appendChild(el("h4", "", t(titleKey, { count: entries.length })));
    var list = el("ul", "bump-list");
    entries.forEach((entry) => {
      list.appendChild(item(entry));
    });
    box.appendChild(list);
  }

  function create(container) {
    var state = null; // { kind: "loading" | "failed" | "plan", plan, options }

    function button(name, className, labelKey, onClick) {
      var node = el("button", className, t(labelKey));
      node.type = "button";
      node.setAttribute("data-action", name);
      node.addEventListener("click", onClick);
      return node;
    }

    function planSection(plan, options) {
      var blocked = !plan.resolvable;
      var request = options.mode === "request";
      var box = el("section", "bump-preview");
      box.setAttribute("role", "region");
      box.setAttribute("aria-label", t("bump.region"));
      var heading = request ? "bump.requestHeading" : "bump.heading";
      box.appendChild(
        el("h3", "", t(blocked ? "bump.blockedHeading" : heading)),
      );
      if (options.changed) {
        const changed = el("p", "notice notice--error", t("bump.changed"));
        changed.setAttribute("role", "alert");
        box.appendChild(changed);
      }
      if (!blocked) {
        box.appendChild(
          el("p", "notice", t(request ? "bump.requestNote" : "bump.note")),
        );
      } else if (REASONS[plan.blocking_reason]) {
        box.appendChild(
          el("p", "notice notice--error", t(REASONS[plan.blocking_reason])),
        );
      }
      addList(box, "bump.moving", plan.moves);
      addList(box, "bump.cancelled", plan.cancellations);

      var actions = el("div", "bump-actions");
      actions.appendChild(
        button("back", "btn", blocked ? "bump.choose" : "bump.back", () => {
          clear();
          options.onBack();
        }),
      );
      var confirm = button(
        "confirm",
        "btn btn-primary",
        CONFIRM[options.mode],
        () => {
          confirm.disabled = true;
          options.onConfirm(plan.plan_token);
        },
      );
      confirm.disabled = blocked;
      actions.appendChild(confirm);
      box.appendChild(actions);
      return box;
    }

    function draw() {
      container.textContent = "";
      if (!state) return;
      if (state.kind === "plan") {
        container.appendChild(planSection(state.plan, state.options));
      } else if (state.kind === "loading") {
        container.appendChild(el("p", "notice", t("bump.checking")));
      } else {
        container.appendChild(
          el("p", "notice notice--error", t("bump.failed")),
        );
      }
    }

    function set(next) {
      state = next;
      draw();
    }

    function clear() {
      set(null);
    }

    return {
      show: (plan, options) => set({ kind: "plan", plan, options }),
      loading: () => set({ kind: "loading" }),
      failed: () => set({ kind: "failed" }),
      clear: clear,
      redraw: draw,
      isOpen: () => state !== null,
    };
  }

  window.UniSpaceBumpPreview = { create: create };
})();
