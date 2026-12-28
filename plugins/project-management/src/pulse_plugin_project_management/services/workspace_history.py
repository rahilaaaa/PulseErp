"""History reads. Every query starts from the visible task."""
from django.db.models import Count, F, Q
from django.db.models.functions import Coalesce, Substr
from rest_framework.exceptions import NotFound

from .. import repositories as repo
from ..models import Task, TaskSubmission, TaskSubmissionAttachment, TaskSubmissionReview
from ..submission_serializers import (
    TaskCommentAttachmentReadSerializer, TaskSubmissionAttachmentReadSerializer,
)
from .collaboration import _display_name

EVENTS = {
    "policy.task_assigned": "Assigned submission policy",
    "reviewer.reassigned": "Changed reviewer",
    "submission.draft_created": "Opened a draft",
    "submission.evidence_added": "Added evidence",
    "submission.evidence_removed": "Removed evidence",
    "submission.link_added": "Added a link",
    "submission.link_removed": "Removed a link",
    "submission.submitted": "Submitted work",
    "submission.approved": "Approved work",
    "submission.changes_requested": "Requested changes",
    "task.assigned": "Assigned task",
    "task.reassigned": "Reassigned task",
    "comment.added": "Added a comment",
}
CHOICES = {
    "task_status": ("Task status", dict(Task.Status.choices)),
    "submission_status": ("Submission status", dict(TaskSubmission.Status.choices)),
    "decision": ("Decision", dict(TaskSubmissionReview.Decision.choices)),
}


def event_fields(scope, row):
    """Allowlisted, human-readable changes recorded on one audit event."""
    before, after = row.before_state or {}, row.after_state or {}
    company = scope.context["company"]
    fields = []

    def pair(key):
        return before.get(key), after.get(key)

    for key, (label, names) in CHOICES.items():
        if key in before or key in after:
            fields.append([label, *(names.get(value) for value in pair(key))])
    for key in ("reviewer_membership_id", "reviewer_id"):
        ids = [value for value in pair(key) if value]
        if ids:
            people = {m.pk: _display_name(m) for m in repo.memberships_in_company(company=company, ids=ids)}
            fields.append(["Reviewer", *(people.get(value) for value in pair(key))])
    ids = [value for value in pair("policy_id") if value]
    if ids and scope.has("policies.view"):
        names = dict(repo.policies_for_company(company=company).filter(pk__in=ids).values_list("pk", "name"))
        fields.append(["Submission policy", *(names.get(value) for value in pair("policy_id"))])
    if scope.has("attachments.view") and "evidence_type" in after:
        types = dict(TaskSubmissionAttachment.EvidenceType.choices)
        fields.append(["Evidence type", None, types.get(after["evidence_type"])])
    return fields


def _short(text):
    return text if len(text) <= 300 else text[:300] + "…"


def event_evidence(scope, kind, row, context):
    """What was actually written or attached, limited to what the caller may already open."""
    note, files, links = None, [], []
    if kind == "comment":
        if row.body:
            note = ["Comment", _short(row.body)]
        files = TaskCommentAttachmentReadSerializer(row.attachments.all(), many=True, context=context).data
    elif getattr(row, "target_type", "") == "task_submission":
        event, after = row.event_type, row.after_state or {}
        version = scope.versions.select_related("review").filter(pk=row.target_id).first()
        attachments = []
        if event == "submission.evidence_removed" and after.get("filename"):
            note = ["Removed file", after["filename"]]
        elif event == "submission.link_removed" and after.get("url"):
            note = ["Removed link", after["url"]]
        elif version and event == "submission.evidence_added":
            attachments = version.attachments.filter(pk=after.get("attachment_id"))
        elif version and event == "submission.link_added":
            links = list(version.links.filter(pk=after.get("link_id")).values_list("url", flat=True))
        elif version and event == "submission.submitted":
            if version.description:
                note = ["Work description", _short(version.description)]
            attachments = version.attachments.all()
            links = list(version.links.values_list("url", flat=True))
        elif version and event in ("submission.approved", "submission.changes_requested"):
            review = getattr(version, "review", None)
            if review and review.feedback:
                note = ["Feedback", _short(review.feedback)]
            attachments = version.attachments.all()
        if scope.has("attachments.view"):
            files = TaskSubmissionAttachmentReadSerializer(attachments, many=True, context=context).data
    return dict(note=note, files=files, links=links)


def version_row(row):
    decision = getattr(row, "review", None)
    result = {
        "id": row.pk, "version": row.version, "status": row.status,
        "submitter": _display_name(row.submitter), "submitted_at": row.submitted_at,
        "created_at": row.created_at, "links": row.link_total,
        "reviewer": _display_name(decision.reviewer if decision else row.reviewer),
        "decision": decision.decision if decision else None,
        "decided_at": decision.decided_at if decision else None,
        "excerpt": row.excerpt or "",
    }
    if hasattr(row, "file_total"):
        result["files"] = row.file_total
    return result


def version_rows(scope, reviews=False):
    scope.require(scope.list_allowed)
    rows = scope.versions.defer("description", "policy_snapshot", "review__feedback").annotate(
        link_total=Count("links", distinct=True),
        excerpt=Substr("review__feedback" if reviews else "description", 1, 160),
        stamp=F("review__decided_at") if reviews else Coalesce("submitted_at", "created_at"),
    )
    if scope.has("attachments.view"):
        rows = rows.annotate(file_total=Count("attachments", distinct=True))
    if reviews:
        rows = rows.filter(review__isnull=False)
    return rows


def previews(scope):
    data = {}
    if scope.list_allowed:
        latest = version_rows(scope).filter(status="submitted").order_by("-version").first()
        review = version_rows(scope, True).order_by("-stamp", "-pk").first()
        data["latest"] = version_row(latest) if latest else None
        data["decision"] = version_row(review) if review else None
    if scope.has("comments.view"):
        rows = repo.comments_for_task(task=scope.task).order_by("-created_at", "-pk")[:3]
        data["recent"] = [dict(id=c.pk, author_name=_display_name(c.author),
                               created_at=c.created_at, body=c.body[:180]) for c in rows]
    return data


def by_person(rows, prefix, text):
    for term in text.split()[:6]:
        rows = rows.filter(Q(**{prefix + "first_name__icontains": term}) |
                           Q(**{prefix + "last_name__icontains": term}) |
                           Q(**{prefix + "email__icontains": term,
                                prefix + "first_name": "", prefix + "last_name": ""}))
    return rows


def filtered(rows, params, person):
    if params.get("start"):
        rows = rows.filter(stamp__date__gte=params["start"])
    if params.get("end"):
        rows = rows.filter(stamp__date__lte=params["end"])
    return by_person(rows, person + "__user__", params.get("person", ""))


def versions(scope, params, reviews):
    rows = filtered(version_rows(scope, reviews), params, "review__reviewer" if reviews else "submitter")
    if params.get("search"):
        key = "review__feedback" if reviews else "description"
        rows = rows.filter(**{key + "__icontains": params["search"]})
    if params.get("status"):
        rows = rows.filter(status=params["status"])
    if params.get("decision"):
        rows = rows.filter(review__decision=params["decision"])
    if params.get("version"):
        rows = rows.filter(version=params["version"])
    prefix = "" if params.get("oldest") else "-"
    rows = rows.order_by(prefix + ("stamp" if reviews else "version"), prefix + "pk")
    results = [version_row(r) for r in rows]
    return dict(count=len(results), results=results)


def people(scope, params):
    field = params.get("field")
    actions = scope.actions()
    if field == "policy":
        scope.require(actions["policy"] and scope.directory)
    else:
        scope.require(field in ("assignee", "reviewer") and actions[field])
    rows = repo.workspace_candidates(scope.task, reviewer=field != "assignee")
    if field != "assignee":
        subject = scope.task.assignee_membership_id_snapshot
        if actions["assignee"]:
            subject = params.get("subject", subject)
        rows = rows.exclude(pk=subject)
    rows = by_person(rows, "user__", params.get("search", "")).order_by("pk")
    return dict(results=[dict(id=m.pk, name=_display_name(m)) for m in rows])


def comments(scope, params):
    scope.require(scope.has("comments.view"))
    rows = repo.comments_for_task(task=scope.task).annotate(stamp=F("created_at"))
    rows = filtered(rows, params, "author")
    if params.get("search"):
        rows = rows.filter(body__icontains=params["search"])
    if "files" in params:
        rows = repo.comments_with_files(rows, params["files"])
    prefix = "" if params.get("oldest") else "-"
    results = list(rows.prefetch_related("attachments").order_by(prefix + "stamp", prefix + "pk"))
    return dict(count=len(results), results=results)


def event_sources(scope, params):
    scope.require(scope.has("activity.view"))
    task = scope.task
    versions = scope.versions
    version = params.get("version")
    if version:
        versions = versions.filter(version=version)
    audit = repo.workspace_audit(task, versions, include_task=not version)
    if not scope.has("attachments.view"):
        audit = audit.exclude(event_type__startswith="submission.evidence_")
    if params.get("event"):
        audit = audit.filter(event_type=params["event"])
    search = params.get("search", "").casefold()
    if search:
        audit = audit.filter(event_type__in=[key for key, label in EVENTS.items() if search in label.casefold()])
    yield "audit", filtered(audit.annotate(stamp=F("created_at")), params, "actor")
    if version:
        return
    if scope.has("comments.view") and params.get("event", "comment.added") == "comment.added" and search in "added a comment":
        rows = repo.comments_for_task(task=task).annotate(stamp=F("created_at"))
        yield "comment", filtered(rows, params, "author")
    rows = repo.assignments_for_task(task=task).select_related("from_membership__user").annotate(stamp=F("assigned_at"))
    for key in ("task.assigned", "task.reassigned"):
        if params.get("event", key) == key and search in EVENTS[key].casefold():
            selected = rows.filter(from_membership_id_snapshot__isnull=key == "task.assigned")
            yield key, filtered(selected, params, "actor")


def activity(scope, params, source=None, pk=None, context=None):
    sources = dict(event_sources(scope, params))
    if source:
        row = sources[source].filter(pk=pk).first() if source in sources else None
        if row is None:
            raise NotFound("Event not found.")
        rows = [row]
    else:
        items = [(r.stamp, key, r.pk, r) for key, found in sources.items() for r in found]
        items.sort(key=lambda i: i[:3], reverse=not params.get("oldest"))
        rows = [i[3] for i in items]
    targets = {r.target_id for r in rows if getattr(r, "target_type", "") == "task_submission"}
    numbers = dict(scope.versions.filter(pk__in=targets).values_list("id", "version")) if targets else {}
    results = []
    for row in rows:
        fields = []
        if hasattr(row, "event_type"):
            kind, key, actor = "audit", row.event_type, row.actor
            if source:
                fields = event_fields(scope, row)
        elif hasattr(row, "assigned_at"):
            key = kind = "task.reassigned" if row.from_membership_id_snapshot else "task.assigned"
            actor = row.actor
            fields.append(["Assignee", _display_name(row.from_membership), _display_name(row.to_membership)])
        else:
            kind, key, actor = "comment", "comment.added", row.author
        event = dict(id=row.pk, source=kind, label=EVENTS.get(key, "Updated task"),
                     actor=_display_name(actor), timestamp=row.stamp)
        if getattr(row, "target_type", "") == "task_submission":
            event.update(submission=int(row.target_id), version=numbers.get(int(row.target_id)))
        if source:
            event["fields"] = fields
            event.update(event_evidence(scope, kind, row, context or {}))
        results.append(event)
    return results[0] if source else dict(results=results)
