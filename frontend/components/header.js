/*
 * Component: the site header (brand, navigation, user chip, log out, theme and language
 * toggles) and the greeting that fills [data-user-name]. The navigation depends on the
 * session: logged-out visitors only get the brand and the toggles.
 */
(() => {
  window.UniSpaceUI = window.UniSpaceUI || {};
  var UI = window.UniSpaceUI;

  var activeCloseMenu = null;
  var activeKeyDown = null;

  function teardownMenuListeners() {
    if (activeCloseMenu) {
      document.removeEventListener("click", activeCloseMenu);
      activeCloseMenu = null;
    }
    if (activeKeyDown) {
      document.removeEventListener("keydown", activeKeyDown);
      activeKeyDown = null;
    }
  }

  UI.teardownHeader = teardownMenuListeners;

  var NAV = [
    { href: "/timetable", key: "nav.timetable" },
    { href: "/rooms/free", key: "nav.rooms" },
    { href: "/bookings/", key: "nav.bookings" },
    { href: "/announcements", key: "nav.announcements" },
    { href: "/changes", key: "nav.changes" },
    { href: "/calendar", key: "nav.calendar" },
    { href: "/admin/", key: "nav.admin", adminOnly: true },
  ];

  UI.buildHeader = (user) => {
    teardownMenuListeners();
    var t = window.UniSpaceI18n.t;
    var esc = UI.escapeHtml;
    var here = UI.normalisePath(window.location.pathname);
    var links = "";
    var actions = "";

    if (user) {
      links = NAV.filter((item) => !item.adminOnly || user.role === "ADMIN")
        .map((item) => {
          var current =
            UI.normalisePath(item.href) === here ? ' aria-current="page"' : "";
          return (
            '<a href="' +
            item.href +
            '"' +
            current +
            ">" +
            esc(t(item.key)) +
            "</a>"
          );
        })
        .join("");
      actions +=
        '<span class="pill pill--info user-chip">' +
        esc(user.name) +
        " · " +
        esc(window.UniSpaceAuth.roleLabel(user.role)) +
        "</span>";
    } else {
      actions +=
        '<button class="btn btn-ghost btn-small theme-toggle" type="button"></button>';
    }

    var header = document.createElement("header");
    header.className = "site-header";
    header.innerHTML =
      '<a class="skip-link" href="#main">' +
      esc(t("header.skip")) +
      "</a>" +
      '<div class="site-header__inner">' +
      '<a class="brand" href="/"><img class="brand__mark" src="/public/brand-mark.png" alt="" width="28" height="28" />UniSpace</a>' +
      '<div class="header-actions">' +
      actions +
      "</div>" +
      (user
        ? '<nav id="site-nav" class="nav" aria-label="' +
          esc(t("header.navAria")) +
          '">' +
          links +
          "</nav>"
        : "") +
      "</div>";

    var actionsEl = header.querySelector(".header-actions");
    actionsEl.appendChild(UI.languageToggle());

    if (user) {
      let avatarHtml = "";
      if (user.picture) {
        avatarHtml =
          '<img class="user-avatar" src="' +
          esc(user.picture) +
          '" alt="" width="32" height="32" referrerpolicy="no-referrer" />';
      } else {
        avatarHtml =
          '<span class="user-avatar user-avatar--placeholder" aria-hidden="true">' +
          esc(user.name.charAt(0).toUpperCase()) +
          "</span>";
      }

      const menu = document.createElement("div");
      menu.className = "profile-menu";
      menu.innerHTML =
        '<button class="profile-menu__trigger" type="button" aria-expanded="false" aria-haspopup="true" aria-label="' +
        esc(t("header.profileMenu")) +
        '">' +
        avatarHtml +
        "</button>" +
        '<div class="profile-menu__dropdown" hidden>' +
        '<button class="btn btn-ghost btn-small theme-toggle" type="button"></button>' +
        (user.role === "STUDENT"
          ? '<a class="btn btn-ghost btn-small profile-menu__item" href="/profile">' +
            esc(t("header.profile")) +
            "</a>"
          : "") +
        '<button class="btn btn-ghost btn-small logout" type="button">' +
        esc(t("header.logout")) +
        "</button>" +
        "</div>";
      actionsEl.appendChild(menu);

      const trigger = menu.querySelector(".profile-menu__trigger");
      const dropdown = menu.querySelector(".profile-menu__dropdown");

      trigger.addEventListener("click", (event) => {
        event.stopPropagation();
        var open = dropdown.hidden;
        dropdown.hidden = !open;
        trigger.setAttribute("aria-expanded", String(open));
      });

      activeCloseMenu = (event) => {
        if (!menu.contains(event.target)) {
          dropdown.hidden = true;
          trigger.setAttribute("aria-expanded", "false");
        }
      };
      document.addEventListener("click", activeCloseMenu);

      activeKeyDown = (event) => {
        if (event.key === "Escape" && !dropdown.hidden) {
          dropdown.hidden = true;
          trigger.setAttribute("aria-expanded", "false");
          trigger.focus();
        }
      };
      document.addEventListener("keydown", activeKeyDown);
    }

    document.body.prepend(header);

    var logout = header.querySelector(".logout");
    if (logout) {
      logout.addEventListener("click", () => {
        logout.disabled = true;
        window.UniSpaceAuth.logout();
      });
    }
  };

  UI.fillUserName = (user) => {
    document.querySelectorAll("[data-user-name]").forEach((el) => {
      el.textContent = user ? user.name : window.UniSpaceI18n.t("common.guest");
    });
  };
})();
