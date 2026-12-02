/*
 * Home page: what a signed-in user needs at first glance, by role. Every block loads on its own and
 * has its own loading, empty and error text, so one failure does not blank the page.
 *   - a student: today's classes of the saved group (C-003), the last 5 booking requests (C-005),
 *     three free rooms (C-003) and the latest announcements (C-014);
 *   - a professor: the same, with their own classes today (C-009);
 *   - a student organization: the last 5 requests and three free rooms;
 *   - an admin: the requests waiting for a decision (C-006), three numbers, free rooms and the
 *     announcements.
 *
 * Titles, names, rooms and announcement texts come from the backend and are shown as they arrive
 * (D-012); the words around them come from the dictionaries.
 */
(() => {
  const t = window.UniSpaceI18n.t;
  const api = window.UniSpaceApi;
  const bookings = window.UniSpaceBookings;
  const modules = window.UniSpaceModules;

  const heroTitle = document.getElementById("hero-title");

  const ids = [
    "home-lead",
    "home-primary",
    "home-stats",
    "home-stat-pending",
    "home-stat-free",
    "home-stat-rooms",
    "home-today",
    "home-today-title",
    "home-today-body",
    "home-mine",
    "home-mine-body",
    "home-pending",
    "home-pending-title",
    "home-pending-body",
    "home-free-body",
    "home-ann",
    "home-ann-body",
    "home-how",
  ];
  const el = {};
  ids.forEach((id) => {
    el[id] = document.getElementById(id);
  });

  // The words of each role: every key is written out so that the i18n key check can see it.
  const HERO = {
    STUDENT: {
      title: "home.heroTitleStudent",
      lead: "home.leadMember",
      primary: "home.openTimetable",
      href: "/timetable",
    },
    PROFESSOR: {
      title: "home.heroTitleProfessor",
      lead: "home.leadMember",
      primary: "home.openTimetable",
      href: "/timetable",
    },
    STUDENT_ORG: {
      title: "home.heroTitleOrg",
      lead: "home.leadOrg",
      primary: "home.requestRoom",
      href: "/bookings/",
    },
    ADMIN: {
      title: "home.heroTitleAdmin",
      lead: "home.leadAdmin",
      primary: "home.reviewRequests",
      href: "/admin/",
    },
  };

  const KINDS = {
    note: { key: "announce.kindNote", pill: "pill--info" },
    cancelled: { key: "announce.kindCancelled", pill: "pill--busy" },
    room_changed: { key: "announce.kindRoomChanged", pill: "pill--soon" },
    moved: { key: "announce.kindMoved", pill: "pill--info" },
    exam: { key: "announce.kindExam", pill: "pill--soon" },
  };

  // Each block: { status: "loading" | "ok" | "error" | ..., items, ... }.
  const state = {
    user: null,
    today: { status: "loading", items: [], group: "" },
    mine: { status: "loading", items: [] },
    pending: { status: "loading", items: [] },
    free: { status: "loading", items: [] },
    announcements: { status: "loading", items: [] },
    rooms: null, // the number of bookable rooms (admin), or null when unknown
  };

  function locale() {
    return window.UniSpaceI18n.current();
  }

  function pad(value) {
    return String(value).padStart(2, "0");
  }

  function isoDay(moment) {
    return (
      moment.getFullYear() +
      "-" +
      pad(moment.getMonth() + 1) +
      "-" +
      pad(moment.getDate())
    );
  }

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function parseDay(text) {
    const parts = text.split("-").map(Number);
    return new Date(parts[0], parts[1] - 1, parts[2]);
  }

  function dayText(text) {
    return parseDay(text).toLocaleDateString(locale(), {
      weekday: "short",
      day: "numeric",
      month: "short",
    });
  }

  function message(key, className) {
    return element("p", className || "muted", t(key));
  }

  function show(container, node) {
    container.replaceChildren(node);
  }

  // ---- Hero, numbers and which blocks apply ----

  function renderHero() {
    const words = HERO[state.user.role];
    heroTitle.textContent = t(words.title);
    el["home-lead"].textContent = t(words.lead);
    el["home-primary"].textContent = t(words.primary);
    el["home-primary"].setAttribute("href", words.href);
  }

  function showBlocks() {
    const role = state.user.role;
    const member = role === "STUDENT" || role === "PROFESSOR";
    el["home-today"].hidden = !member;
    el["home-mine"].hidden = role === "ADMIN";
    el["home-pending"].hidden = role !== "ADMIN";
    el["home-stats"].hidden = role !== "ADMIN";
    el["home-ann"].hidden = role === "STUDENT_ORG";
    el["home-how"].hidden = role === "ADMIN";
  }

  function renderStats() {
    const pending = state.pending;
    el["home-stat-pending"].textContent =
      pending.status === "ok" ? String(pending.items.length) : "–";
    el["home-stat-free"].textContent =
      state.free.status === "ok" || state.free.status === "empty"
        ? String(state.free.items.length)
        : "–";
    el["home-stat-rooms"].textContent =
      state.rooms === null ? "–" : String(state.rooms);
  }

  // ---- Today ----

  function classRow(item, withGroups, nextTime) {
    const row = element("li");
    const left = element("span", "", item.start_time + " · " + item.title);
    if (item.start_time === nextTime) {
      left.appendChild(document.createTextNode(" "));
      left.appendChild(element("span", "pill pill--info", t("home.next")));
    }
    row.appendChild(left);
    const where = withGroups
      ? [item.room_name].concat(item.groups).join(" · ")
      : item.room_name;
    row.appendChild(element("span", "tag", where));
    return row;
  }

  function renderToday() {
    const block = state.today;
    const student = state.user.role === "STUDENT";
    el["home-today-title"].textContent =
      student && block.group
        ? t("home.todayGroup", { group: block.group })
        : t("home.today");
    const body = el["home-today-body"];
    if (block.status === "loading") {
      show(body, message("home.loading"));
    } else if (block.status === "error") {
      show(body, message("home.classesError", "notice notice--error"));
    } else if (block.status === "nogroup") {
      const note = element("p", "notice");
      note.appendChild(document.createTextNode(t("home.noGroup") + " "));
      const link = element("a", "", t("home.noGroupLink"));
      link.setAttribute("href", "/profile");
      note.appendChild(link);
      show(body, note);
    } else if (block.status === "unlinked") {
      show(body, message("home.notLinked", "notice"));
    } else if (!block.items.length) {
      show(body, message("home.noClasses"));
    } else {
      const now = new Date();
      const nowTime = pad(now.getHours()) + ":" + pad(now.getMinutes());
      const upcoming = block.items.filter((item) => item.end_time > nowTime)[0];
      const list = element("ul", "list");
      block.items.forEach((item) => {
        list.appendChild(
          classRow(item, !student, upcoming ? upcoming.start_time : ""),
        );
      });
      show(body, list);
    }
  }

  function todaysItems(items) {
    const today = isoDay(new Date());
    return items
      .filter((item) => item.date === today)
      .sort((a, b) => (a.start_time < b.start_time ? -1 : 1));
  }

  function loadToday() {
    if (state.user.role === "PROFESSOR") {
      api
        .professorTimetable(isoDay(new Date()))
        .then((data) => {
          state.today.status = data.linked ? "ok" : "unlinked";
          state.today.items = todaysItems(data.activities);
        })
        .catch(() => {
          state.today.status = "error";
        })
        .then(renderToday);
      return;
    }
    const user = state.user;
    if (!user.study_formation_id) {
      state.today.status = "nogroup";
      renderToday();
      return;
    }
    const params = {
      date: isoDay(new Date()),
      group_id: user.study_formation_id,
    };
    if (user.faculty_id) params.faculty_id = user.faculty_id;
    api
      .schedule(params)
      .then((data) => {
        state.today.status = "ok";
        state.today.group = data.entity_label;
        state.today.items = todaysItems(data.items);
      })
      .catch(() => {
        state.today.status = "error";
      })
      .then(renderToday);
  }

  // ---- Your last booking requests ----

  function bookingWhen(booking) {
    return (
      dayText(booking.specific_date) +
      ", " +
      booking.start_time +
      "–" +
      booking.end_time +
      " · " +
      booking.room_name
    );
  }

  function renderMine() {
    const block = state.mine;
    const body = el["home-mine-body"];
    if (block.status === "loading") {
      show(body, message("home.loading"));
    } else if (block.status === "error") {
      show(body, message("home.mineError", "notice notice--error"));
    } else if (!block.items.length) {
      show(body, message("home.mineEmpty"));
    } else {
      const list = element("ul", "list");
      block.items.forEach((booking) => {
        const row = element("li");
        const left = element("span");
        left.appendChild(element("strong", "", booking.title));
        left.appendChild(document.createTextNode(" · " + bookingWhen(booking)));
        row.appendChild(left);
        const info = bookings.statusInfo(booking.status);
        row.appendChild(
          element(
            "span",
            "pill " + info.pill,
            info.key ? t(info.key) : booking.status,
          ),
        );
        list.appendChild(row);
      });
      show(body, list);
    }
  }

  // A request with no creation time sorts last.
  const created = (booking) => booking.created_at || "";

  function loadMine() {
    api
      .myBookings()
      .then((data) => {
        state.mine.status = "ok";
        state.mine.items = data
          .slice()
          .sort((a, b) => (created(a) < created(b) ? 1 : -1))
          .slice(0, 5);
      })
      .catch(() => {
        state.mine.status = "error";
      })
      .then(renderMine);
  }

  // ---- Pending requests (admin) ----

  function renderPending() {
    const block = state.pending;
    el["home-pending-title"].textContent =
      block.status === "ok" && block.items.length
        ? t("home.pendingTitleCount", { n: block.items.length })
        : t("home.pendingTitle");
    const body = el["home-pending-body"];
    if (block.status === "loading") {
      show(body, message("home.loading"));
    } else if (block.status === "error") {
      show(body, message("home.pendingError", "notice notice--error"));
    } else if (!block.items.length) {
      show(body, message("home.pendingEmpty"));
    } else {
      const list = element("ul", "list");
      block.items.slice(0, 5).forEach((booking) => {
        const row = element("li");
        const left = element("span");
        left.appendChild(element("strong", "", booking.title));
        left.appendChild(document.createTextNode(" · " + bookingWhen(booking)));
        left.appendChild(document.createElement("br"));
        left.appendChild(
          element(
            "span",
            "muted",
            booking.requester.name +
              " (" +
              window.UniSpaceAuth.roleLabel(booking.requester.role) +
              ")",
          ),
        );
        row.appendChild(left);
        const asked = new Date(booking.created_at).toLocaleDateString(
          locale(),
          {
            day: "numeric",
            month: "short",
          },
        );
        row.appendChild(
          element("span", "tag", t("home.asked", { when: asked })),
        );
        list.appendChild(row);
      });
      show(body, list);
    }
    renderStats();
  }

  function loadPending() {
    api
      .pendingBookings()
      .then((data) => {
        state.pending.status = "ok";
        state.pending.items = data;
      })
      .catch(() => {
        state.pending.status = "error";
      })
      .then(renderPending);
  }

  // ---- Free right now ----

  function roomHref(room) {
    const params = new URLSearchParams({
      mode: "room",
      faculty_id: room.faculty_id || "campus",
      id: room.id,
      date: isoDay(new Date()),
    });
    return "/timetable?" + params.toString();
  }

  function roomCard(room) {
    const link = element("a", "card card--link");
    link.setAttribute("href", roomHref(room));
    const meta = element("div", "card__meta");
    const icon = element("span", "room-icon", room.name.slice(0, 2));
    icon.setAttribute("aria-hidden", "true");
    meta.appendChild(icon);
    meta.appendChild(element("span", "pill pill--free", t("status.freeNow")));
    link.appendChild(meta);
    link.appendChild(element("h3", "", room.name));
    link.appendChild(
      element(
        "p",
        "muted",
        room.capacity !== null && room.capacity !== undefined
          ? t("free.seats", { n: room.capacity })
          : t("free.seatsUnknown"),
      ),
    );
    link.appendChild(
      element("span", "tag", t("free.freeUntil", { time: room.free_until })),
    );
    return link;
  }

  function renderFree() {
    const block = state.free;
    const body = el["home-free-body"];
    if (block.status === "loading") {
      show(body, message("home.loading"));
    } else if (block.status === "error") {
      show(body, message("home.freeError", "notice notice--error"));
    } else if (!block.items.length) {
      show(body, message("home.freeEmpty"));
    } else {
      const grid = element("div", "card-grid card-grid--3");
      block.items.slice(0, 3).forEach((room) => {
        grid.appendChild(roomCard(room));
      });
      show(body, grid);
    }
    renderStats();
  }

  // Rooms are bookable from the first module to the end of the last one; outside those hours the
  // backend answers 400, so nothing is asked.
  function inBookingHours() {
    const now = new Date();
    const minutes = now.getHours() * 60 + now.getMinutes();
    return (
      minutes >= modules.list[0].startMin &&
      minutes < modules.list[modules.list.length - 1].endMin
    );
  }

  function loadFree() {
    if (!inBookingHours()) {
      state.free.status = "empty";
      renderFree();
      return;
    }
    api
      .freeClassrooms({})
      .then((data) => {
        state.free.status = data.length ? "ok" : "empty";
        state.free.items = data;
      })
      .catch(() => {
        state.free.status = "error";
      })
      .then(renderFree);
  }

  function loadRooms() {
    api
      .classrooms()
      .then((rooms) => {
        state.rooms = rooms.filter((room) => room.is_bookable).length;
      })
      .catch(() => {
        state.rooms = null;
      })
      .then(renderStats);
  }

  // ---- Announcements ----

  function renderAnnouncements() {
    const block = state.announcements;
    const body = el["home-ann-body"];
    if (block.status === "loading") {
      show(body, message("home.loading"));
    } else if (block.status === "error") {
      show(body, message("home.annError", "notice notice--error"));
    } else if (!block.items.length) {
      show(body, message("home.annEmpty"));
    } else {
      const card = element("div", "card");
      const list = element("ul", "list");
      block.items.forEach((item) => {
        const kind = KINDS[item.kind];
        const row = element("li");
        row.appendChild(element("strong", "", item.title));
        if (kind)
          row.appendChild(element("span", "pill " + kind.pill, t(kind.key)));
        list.appendChild(row);
      });
      card.appendChild(list);
      show(body, card);
    }
  }

  function loadAnnouncements() {
    api
      .announcements({ limit: 3 })
      .then((data) => {
        state.announcements.status = "ok";
        state.announcements.items = data;
      })
      .catch(() => {
        state.announcements.status = "error";
      })
      .then(renderAnnouncements);
  }

  // ---- Start ----

  function renderAll() {
    renderHero();
    renderToday();
    renderMine();
    renderPending();
    renderFree();
    renderAnnouncements();
  }

  window.UniSpaceAuth.ready.then((user) => {
    if (!user || !HERO[user.role]) return;
    state.user = user;
    showBlocks();
    renderAll();
    document.addEventListener("unispace:langchange", renderAll);
    const role = user.role;
    if (role === "STUDENT" || role === "PROFESSOR") loadToday();
    if (role !== "ADMIN") loadMine();
    if (role === "ADMIN") {
      loadPending();
      loadRooms();
    }
    loadFree();
    if (role !== "STUDENT_ORG") loadAnnouncements();
  });
})();
