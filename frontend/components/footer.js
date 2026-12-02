/*
 * Component: the site footer, appended to the end of every page. A signed-in user also gets
 * the links to the pages their role can open; a visitor only gets the brand and the university.
 */
(() => {
  window.UniSpaceUI = window.UniSpaceUI || {};
  var UI = window.UniSpaceUI;

  var UNIVERSITY_URL = "https://www.ulbsibiu.ro/ro/";

  var COLUMNS = [
    {
      heading: "footer.timetableHeading",
      links: [
        { href: "/timetable", key: "nav.timetable" },
        { href: "/announcements", key: "nav.announcements" },
        { href: "/changes", key: "nav.changes" },
        { href: "/calendar", key: "footer.subscribe" },
      ],
    },
    {
      heading: "footer.roomsHeading",
      links: [
        { href: "/rooms/free", key: "nav.rooms" },
        { href: "/bookings/", key: "nav.bookings" },
        { href: "/admin/", key: "nav.admin", adminOnly: true },
      ],
    },
  ];

  function column(item, user, t, esc) {
    var links = item.links
      .filter((link) => !link.adminOnly || user.role === "ADMIN")
      .map(
        (link) =>
          '<li><a href="' + link.href + '">' + esc(t(link.key)) + "</a></li>",
      )
      .join("");
    return (
      '<nav aria-label="' +
      esc(t(item.heading)) +
      '"><h2>' +
      esc(t(item.heading)) +
      "</h2><ul>" +
      links +
      "</ul></nav>"
    );
  }

  UI.buildFooter = (user) => {
    var t = window.UniSpaceI18n.t;
    var esc = UI.escapeHtml;
    var footer = document.createElement("footer");
    footer.className = "site-footer";
    footer.innerHTML =
      '<div class="site-footer__inner">' +
      "<div>" +
      '<a class="site-footer__brand" href="/"><img src="/public/brand-mark.png" alt="" width="28" height="28" />UniSpace</a>' +
      "<p>" +
      esc(t("footer.tagline")) +
      "</p>" +
      '<p><a class="site-footer__university" href="' +
      UNIVERSITY_URL +
      '" target="_blank" rel="noopener">' +
      esc(t("footer.university")) +
      "</a></p>" +
      "</div>" +
      (user ? COLUMNS.map((item) => column(item, user, t, esc)).join("") : "") +
      "</div>" +
      '<div class="site-footer__bottom"><span>© ' +
      new Date().getFullYear() +
      " UniSpace</span>" +
      (user
        ? '<a href="' +
          UNIVERSITY_URL +
          '" target="_blank" rel="noopener">ulbsibiu.ro</a>'
        : "") +
      "</div>";
    document.body.appendChild(footer);
  };
})();
