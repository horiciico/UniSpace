"""The report of a run, in the one shape that is stored and shown (C-012). Ids, reasons and, for
people to check, names; never an email or the text of a database error."""

from etl.professors.extract import ExtractResult
from etl.professors.load import LoadReport as ProfessorsReport
from etl.schedule.download import DownloadResult
from etl.schedule.loader import LoadReport
from etl.schedule.sync import SyncResult


def problems_of(
    synced: list[SyncResult],
    downloads: list[DownloadResult],
    report: LoadReport | None,
    extracted: list[ExtractResult],
    professors: ProfessorsReport | None,
) -> list[dict]:
    """What did not go through, per faculty."""
    found: list[dict] = [
        *({"faculty": r.code, "kind": "planning"} for r in synced if r.status == "error"),
        *({"faculty": r.code, "kind": "no_unit"} for r in synced if r.status == "skipped"),
        *({"faculty": r.code, "kind": "download"} for r in downloads if r.status != "ok"),
    ]
    if report is not None:
        found += [{"faculty": code, "kind": "empty"} for code in report.empty]
        found += [{"faculty": code, "kind": "load"} for code in report.failed]
        found += [{"faculty": item["faculty"], "kind": "held"} for item in report.held]
    found += [{"faculty": r.code, "kind": "professors"} for r in extracted if r.status != "ok"]
    if professors is not None and (
        professors.errors or professors.email_conflicts or professors.failed
    ):
        found.append({"faculty": None, "kind": "professors_save"})
    return found


def summarize(
    synced: list[SyncResult] | None = None,
    downloads: list[DownloadResult] | None = None,
    report: LoadReport | None = None,
    extracted: list[ExtractResult] | None = None,
    professors: ProfessorsReport | None = None,
    conflicts: int | None = None,
) -> dict:
    """`None` for a part that this run did not do."""
    synced, downloads, extracted = synced or [], downloads or [], extracted or []
    schedule = None
    items: list[dict] = []
    if report is not None:
        schedule = {
            "inserted": report.inserted,
            "updated": report.updated,
            "unchanged": report.unchanged,
            "restored": report.restored,
            "cancelled": report.cancelled,
            "replaced": report.replaced,
            "kept_edited": report.skipped_manual,
            "unread_entries": len(report.unparsed),
            "not_stored": len(report.skipped),
        }
        items = [
            {"source": source, "id": item_id, "subject": subject, "reason": reason}
            for source, item_id, subject, reason in (
                *report.unparsed,
                *report.warnings,
                *report.skipped,
            )
        ]
    refused: list[dict] = []
    if professors is not None:
        refused = [{"id": pid, "reason": reason} for pid, reason in professors.failed]
        refused += [
            {"id": pid, "reason": "email held by another id"} for pid in professors.email_conflicts
        ]
    return {
        "schedule": schedule,
        "professors": None
        if professors is None
        else {
            "stored": professors.stored,
            "created": professors.created,
            "updated": professors.updated,
            "unchanged": professors.unchanged,
        },
        "problems": problems_of(synced, downloads, report, extracted, professors),
        "held": report.held if report else [],
        "items": items,
        "errors": report.errors if report else [],  # file names and error classes only
        "review": report.review if report else [],
        "missing_groups": report.missing_groups if report else [],
        "skipped_professors": [
            {"faculty": r.code, **record} for r in extracted for record in r.skipped_records
        ],
        "failed_professors": refused,
        "professor_warnings": professors.warnings if professors else [],  # ids only
        "email_changes": professors.email_changes if professors else [],
        "missing_professors": professors.missing if professors else [],
        "conflicts": conflicts,  # how many wait; null when not checked
    }
