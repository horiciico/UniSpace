import { beforeEach, describe, expect, it, vi } from "vitest";
import { loadI18n, loadScript } from "../helpers.js";

describe("ui.js and footer.js: shared helpers and the footer", () => {
  beforeEach(async () => {
    vi.resetModules();
    await loadI18n("en");
    await loadScript("components/ui.js");
  });

  describe("escapeHtml", () => {
    it("escapes the characters that are special in HTML", () => {
      expect(
        window.UniSpaceUI.escapeHtml(`<a href="x">Tom & 'Jerry'</a>`),
      ).toBe("&lt;a href=&quot;x&quot;&gt;Tom &amp; &#39;Jerry&#39;&lt;/a&gt;");
    });

    it("leaves plain text alone, and turns numbers into text", () => {
      expect(window.UniSpaceUI.escapeHtml("Sala 101")).toBe("Sala 101");
      expect(window.UniSpaceUI.escapeHtml(42)).toBe("42");
    });
  });

  describe("normalisePath", () => {
    it("drops trailing slashes", () => {
      expect(window.UniSpaceUI.normalisePath("/rooms/")).toBe("/rooms");
      expect(window.UniSpaceUI.normalisePath("/rooms//")).toBe("/rooms");
    });

    it("keeps the root path and paths without a trailing slash", () => {
      expect(window.UniSpaceUI.normalisePath("/")).toBe("/");
      expect(window.UniSpaceUI.normalisePath("/timetable")).toBe("/timetable");
    });
  });

  describe("footer", () => {
    beforeEach(() => {
      document.body.innerHTML = "";
    });

    const build = async (user) => {
      await loadScript("components/footer.js");
      window.UniSpaceUI.buildFooter(user);
      return document.querySelector("footer.site-footer");
    };
    const hrefs = (footer) =>
      [...footer.querySelectorAll("nav a")].map((a) => a.getAttribute("href"));

    it("shows the brand, what UniSpace is and the university, linked to its site", async () => {
      const footer = await build(null);
      const t = window.UniSpaceI18n.t;

      expect(footer.querySelector(".site-footer__brand").textContent).toBe(
        "UniSpace",
      );
      expect(footer.textContent).toContain(t("footer.tagline"));
      const university = footer.querySelector(".site-footer__university");
      expect(university.textContent).toBe(t("footer.university"));
      expect(university.getAttribute("href")).toBe(
        "https://www.ulbsibiu.ro/ro/",
      );
      expect(university.getAttribute("target")).toBe("_blank");
      expect(university.getAttribute("rel")).toContain("noopener");
      expect(footer.textContent).not.toContain("placeholder");
    });

    it("gives a signed-out visitor no link columns and no site link in the bottom bar", async () => {
      const footer = await build(null);

      expect(footer.querySelectorAll("nav")).toHaveLength(0);
      expect(footer.querySelector(".site-footer__bottom a")).toBeNull();
      expect(
        footer.querySelector(".site-footer__bottom").textContent,
      ).toContain(`© ${new Date().getFullYear()} UniSpace`);
    });

    it("gives a signed-in user the two link columns, named as in the header", async () => {
      const footer = await build({ role: "STUDENT" });
      const t = window.UniSpaceI18n.t;

      expect(hrefs(footer)).toEqual([
        "/timetable",
        "/announcements",
        "/changes",
        "/calendar",
        "/rooms/free",
        "/bookings/",
      ]);
      expect(
        [...footer.querySelectorAll("nav h2")].map((h) => h.textContent),
      ).toEqual([t("footer.timetableHeading"), t("footer.roomsHeading")]);
      expect(footer.querySelector("nav a[href='/calendar']").textContent).toBe(
        t("footer.subscribe"),
      );
      expect(footer.querySelector(".site-footer__bottom a").href).toBe(
        "https://www.ulbsibiu.ro/ro/",
      );
    });

    it("adds the Admin link for an admin only", async () => {
      const admin = await build({ role: "ADMIN" });
      expect(hrefs(admin).at(-1)).toBe("/admin/");
      admin.remove();

      const professor = await build({ role: "PROFESSOR" });
      expect(hrefs(professor)).not.toContain("/admin/");
    });

    it("is written in Romanian when the language is Romanian", async () => {
      vi.resetModules();
      await loadI18n("ro");
      await loadScript("components/ui.js");
      const footer = await build({ role: "STUDENT" });

      expect(footer.querySelector(".site-footer__university").textContent).toBe(
        window.UniSpaceI18n.t("footer.university"),
      );
      expect(footer.textContent).toContain("Orar");
      expect(footer.textContent).toContain("Săli");
    });
  });

  // Each component adds itself to window.UniSpaceUI, creating it when it is loaded first.
  describe("components create the shared namespace when they are loaded first", () => {
    it.each([
      "components/footer.js",
      "components/header.js",
      "components/language-toggle.js",
      "components/theme-toggle.js",
      "components/toast.js",
    ])("%s", async (file) => {
      delete window.UniSpaceUI;
      await loadScript(file);
      expect(window.UniSpaceUI).toBeDefined();
    });
  });
});
