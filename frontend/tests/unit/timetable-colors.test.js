// DS-unispace-timetable-colors: one colour for every class of the schedule; exams and bookings
// have their own. jsdom does not apply the stylesheet, so the rules are read from the file.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { FRONTEND, loadI18n, mountPage } from "../helpers.js";

const css = readFileSync(
  resolve(FRONTEND, "styles/components/timetable.css"),
  "utf8",
).replace(/\/\*[\s\S]*?\*\//g, "");

// The declarations of every rule whose selector list names the selector exactly.
function rulesFor(selector) {
  return [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)]
    .filter(([, list]) => list.split(",").some((s) => s.trim() === selector))
    .map(([, , body]) => body.replace(/\s+/g, " ").trim());
}

function legend() {
  return [...document.querySelectorAll(".legend > span")].map((entry) => [
    entry.querySelector(".legend__swatch").classList[1],
    entry.textContent.trim(),
  ]);
}

describe("timetable colours and legend", () => {
  beforeEach(() => {
    vi.resetModules();
    mountPage("pages/student/timetable.html");
  });

  it.each([
    ["en", ["Didactic activity", "Exam", "Booking"]],
    ["ro", ["Activitate didactică", "Examen", "Rezervare"]],
  ])("lists didactic activity, exam and booking (%s)", async (lang, texts) => {
    await loadI18n(lang);
    window.UniSpaceI18n.apply(document);

    expect(legend()).toEqual([
      ["legend__swatch--didactic", texts[0]],
      ["legend__swatch--exam", texts[1]],
      ["legend__swatch--booking", texts[2]],
    ]);
  });

  it("draws courses, seminars and labs alike", () => {
    const course = rulesFor(".tt-block--course");

    expect(course).toHaveLength(1);
    expect(rulesFor(".tt-block--seminar")).toEqual(course);
    expect(rulesFor(".tt-block--lab")).toEqual(course);
  });

  it("gives each legend entry the colour of its blocks, all three different", () => {
    const swatch = (name) => rulesFor(`.legend__swatch--${name}`).join(" ");
    const colour = (text) => /var\((--color-[\w-]+)\)/.exec(text)[1];
    const edge = (name, property) =>
      colour(new RegExp(`${property}: [^;]+`).exec(rulesFor(name)[0])[0]);

    expect(colour(swatch("didactic"))).toBe(
      edge(".tt-block--course", "border-left-color"),
    );
    expect(colour(swatch("exam"))).toBe(
      edge(".tt-block--other", "border-left-color"),
    );
    expect(colour(swatch("booking"))).toBe(
      edge(".tt-block--booking", "border"),
    );
    expect(
      new Set(["didactic", "exam", "booking"].map((n) => colour(swatch(n)))),
    ).toHaveProperty("size", 3);
  });
});
