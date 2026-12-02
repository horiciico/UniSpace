# Stakeholder Interview — Student Organization (BIT Association)

## Metadata

- **Project:** UniSpace
- **Date:** 2026-11-25
- **Interviewee:** Nelutu Ban, volunteer at BiT Student Association
- **Topic:** Current room-booking workflow, constraints, and edge cases for student organizations

---

## Interview Questions & Answers

### 1. How do you currently check if a room is available when planning an activity?

We manually cross-reference the published timetables for the target day and time period, then pick the room that best matches the needs of our activity.

### 2. What is the actual process for booking a room?

We send a formal request via email to the Dean's Office (*Decanat*) and wait for their reply. Once the request is approved, the room is considered reserved.

### 3. What happens if a professor shows up expecting to use a room you booked?

If the booking request submitted to the Dean's Office has already been officially approved, the reservation stands and the professor must respect it.

### 4. Can rooms be booked during academic holidays or weekends?

Bookings are allowed as long as the faculty is opened, and sometimes that is the case during the holydays. On weekend, the faculty is usualy open, so bookings can be made.

### 5. What is the allowed time window for room bookings?

Rooms can be booked from the first timetable module starting at **08:00** until the last module ending at **21:10**, assuming there are no scheduling conflicts.

### 6. Can all rooms listed in the timetable be booked, or only faculty-owned rooms?

We have never tried booking rooms hosted by partner companies, so we treat only faculty-owned rooms as bookable.\*

> \* *Note: This reflects the interviewee's practical experience rather than a formally verified university policy.*

### 7. Have you ever tried booking rooms belonging to other faculties?

No, we have never attempted cross-faculty bookings, so it is currently unknown whether that is possible or what approval flow it would require.

---

## Key Takeaways & Implications for UniSpace

1. **Pain Point Validated:** Manual timetable cross-referencing is slow and error-prone — directly validating the value of **Free Now** and the unified **Timetable** view.
2. **Approval Workflow Confirmed:** The real-world process requires Dean's Office (Admin) sign-off before a room is locked, aligning directly with UniSpace's `pending` → `approved` workflow (`D-023`).
3. **Authority of Approved Bookings:** An officially approved booking protects the slot against informal walk-ins, reinforcing why only `approved` bookings block rooms and why changes require an explicit administrative override.
4. **Operating Hours & Calendar Rules:** The `08:00–21:10` ULBS module window is confirmed. Weekend bookings are valid during teaching weeks, while holiday-period restrictions are an open candidate for future calendar/academic-structure enforcement.
