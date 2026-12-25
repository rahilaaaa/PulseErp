"""Activity timeline ordering and projection (acceptance L1-L3)."""
from datetime import timedelta

from django.utils import timezone

from ..models import (
    ProjectManagementAuditEvent, TaskAssignmentHistory, TaskComment, TaskCommentAttachment,
    TaskSubmissionAttachment, TaskSubmissionLink,
)
from .support import add_review, grant
from .test_workspace_access import WorkspaceFixture


class ActivityTests(WorkspaceFixture):
    def audit(self, event_type, target=None, before=None, after=None, at=None):
        event = ProjectManagementAuditEvent.objects.create(
            company=self.company, actor=self.manager, actor_membership_id_snapshot=self.manager.pk,
            event_type=event_type, target_type="task_submission" if target else "task",
            target_id=str(target.pk if target else self.task.pk), before_state=before or {}, after_state=after or {},
        )
        if at:
            ProjectManagementAuditEvent.objects.filter(pk=event.pk).update(created_at=at)
        return event

    def walk(self, membership, **params):
        """Page to the end and back; return forward ids and backward ids."""
        forward, pages, cursor = [], [], None
        while True:
            data = self.get(membership, "activity/", **params, **({"cursor": cursor} if cursor else {})).data
            pages.append(data)
            forward += [(row["source"], row["id"]) for row in data["results"]]
            cursor = data["next"]
            if not cursor:
                break
        backward = [(row["source"], row["id"]) for row in pages[-1]["results"]]
        cursor = pages[-1]["previous"]
        while cursor:
            data = self.get(membership, "activity/", **params, cursor=cursor).data
            backward = [(row["source"], row["id"]) for row in data["results"]] + backward
            cursor = data["previous"]
        return forward, backward

    def test_equal_timestamps_across_sources_page_without_gaps(self):
        grant(self.manager, "tasks.view_all", "activity.view", "comments.view")
        moment = timezone.now() - timedelta(days=1)
        for i in range(20):
            self.audit("policy.task_assigned", at=moment)
            comment = TaskComment.objects.create(task=self.task, author=self.employee,
                                                 author_membership_id_snapshot=self.employee.pk, body=str(i))
            assignment = TaskAssignmentHistory.objects.create(
                task=self.task, to_membership=self.employee, to_membership_id_snapshot=self.employee.pk,
                actor=self.manager, actor_membership_id_snapshot=self.manager.pk)
            TaskComment.objects.filter(pk=comment.pk).update(created_at=moment)
            TaskAssignmentHistory.objects.filter(pk=assignment.pk).update(assigned_at=moment)
        for params in ({}, {"oldest": "true"}):
            forward, backward = self.walk(self.manager, **params)
            self.assertEqual(len(forward), 60, params)
            self.assertEqual(len(set(forward)), 60, params)
            self.assertEqual(forward, backward, params)

    def test_details_use_readable_labels_only(self):
        grant(self.manager, "tasks.view_all", "activity.view", "submissions.view_all")
        version = add_review(self.task, "changes_requested", reviewer=self.reviewer)
        decided = self.audit("submission.changes_requested", version,
                             before={"task_status": "in_review", "submission_status": "submitted"},
                             after={"task_status": "in_progress", "version": 1, "review_id": 4, "decision": "changes_requested"})
        changed = self.audit("reviewer.reassigned", before={"reviewer_membership_id": self.manager.pk},
                             after={"reviewer_membership_id": self.reviewer.pk, "submission_id": None})
        policy = self.audit("policy.task_assigned", after={"policy_id": None, "reviewer_id": None, "snapshot": {"x": 1}})
        unknown = self.audit("task.something_new", after={"secret": "value"})
        detail = lambda event: self.get(self.manager, f"activity/audit/{event.pk}/").data
        fields = {row[0]: row[1:] for row in detail(decided)["fields"]}
        self.assertEqual(fields["Task status"], ["In Review", "In Progress"])
        self.assertEqual(fields["Decision"], [None, "Changes requested"])
        self.assertEqual(detail(decided)["version"], 1)
        names = {row[0]: row[1:] for row in detail(changed)["fields"]}
        self.assertEqual(names["Reviewer"], ["Manager", "Reviewer"])
        self.assertNotIn("snapshot", str(detail(policy)))
        self.assertEqual(detail(unknown)["label"], "Updated task")
        self.assertNotIn("value", str(detail(unknown)))

    def test_activity_only_user_sees_no_restricted_records(self):
        grant(self.reviewer, "tasks.view_project", "activity.view")
        version = add_review(self.task, "approved", reviewer=self.manager)
        self.audit("submission.evidence_added", version, after={"evidence_type": "image", "attachment_id": 1})
        self.audit("submission.submitted", version)
        TaskComment.objects.create(task=self.task, author=self.employee,
                                   author_membership_id_snapshot=self.employee.pk, body="private")
        assigned = self.audit("policy.task_assigned")
        rows = self.get(self.reviewer, "activity/").data["results"]
        self.assertEqual([(row["source"], row["id"]) for row in rows], [("audit", assigned.pk)])
        self.assertNotIn("private", str(rows))
        for event in ProjectManagementAuditEvent.objects.exclude(pk=assigned.pk):
            self.assertEqual(self.get(self.reviewer, f"activity/audit/{event.pk}/").status_code, 404)
        comment = TaskComment.objects.get()
        self.assertEqual(self.get(self.reviewer, f"activity/comment/{comment.pk}/").status_code, 404)
        self.assertEqual(self.get(self.reviewer, "activity/", event="comment.added").data["results"], [])

    def test_evidence_details_need_attachment_view(self):
        grant(self.manager, "tasks.view_all", "activity.view", "submissions.view_all")
        version = add_review(self.task, "approved", reviewer=self.reviewer)
        added = self.audit("submission.evidence_added", version, after={"evidence_type": "image", "attachment_id": 1})
        self.assertEqual(self.get(self.manager, f"activity/audit/{added.pk}/").status_code, 404)
        grant(self.manager, "attachments.view")
        fields = self.get(self.manager, f"activity/audit/{added.pk}/").data["fields"]
        self.assertEqual(fields, [["Evidence type", None, "Image"]])

    def detail(self, event, source="audit"):
        return self.get(self.manager, f"activity/{source}/{event.pk}/").data

    def test_comment_details_show_what_was_written(self):
        grant(self.manager, "tasks.view_all", "activity.view", "comments.view")
        comment = TaskComment.objects.create(task=self.task, author=self.employee,
                                             author_membership_id_snapshot=self.employee.pk, body="x" * 400)
        TaskCommentAttachment.objects.create(comment=comment, evidence_type="image", file="c.png",
                                             original_filename="shot.png", validated_content_type="image/png", file_size=10)
        data = self.detail(comment, "comment")
        self.assertEqual(data["note"], ["Comment", "x" * 300 + "…"])
        self.assertEqual([f["original_filename"] for f in data["files"]], ["shot.png"])

    def test_submission_details_show_work_and_feedback(self):
        grant(self.manager, "tasks.view_all", "activity.view", "submissions.view_all", "attachments.view")
        version = add_review(self.task, "changes_requested", reviewer=self.reviewer)
        attachment = TaskSubmissionAttachment.objects.create(
            submission=version, evidence_type="document", file="p.pdf", original_filename="plan.pdf",
            validated_content_type="application/pdf", file_size=10, uploading_membership_id_snapshot=self.employee.pk)
        link = TaskSubmissionLink.objects.create(submission=version, url="https://example.com/demo",
                                                 created_by_membership_id_snapshot=self.employee.pk)
        submitted = self.detail(self.audit("submission.submitted", version))
        self.assertEqual(submitted["note"], ["Work description", "Work done"])
        self.assertEqual([f["original_filename"] for f in submitted["files"]], ["plan.pdf"])
        self.assertEqual(submitted["links"], ["https://example.com/demo"])
        decided = self.detail(self.audit("submission.changes_requested", version))
        self.assertEqual(decided["note"], ["Feedback", "Needs work"])
        added = self.detail(self.audit("submission.evidence_added", version, after={"attachment_id": attachment.pk}))
        self.assertEqual([f["original_filename"] for f in added["files"]], ["plan.pdf"])
        linked = self.detail(self.audit("submission.link_added", version, after={"link_id": link.pk}))
        self.assertEqual(linked["links"], ["https://example.com/demo"])
        removed = self.detail(self.audit("submission.evidence_removed", version,
                                         after={"attachment_id": 999, "filename": "old.pdf"}))
        self.assertEqual(removed["note"], ["Removed file", "old.pdf"])
        removed = self.detail(self.audit("submission.link_removed", version,
                                         after={"link_id": 999, "url": "https://example.com/old"}))
        self.assertEqual(removed["note"], ["Removed link", "https://example.com/old"])

    def test_submission_details_hide_files_without_attachment_view(self):
        grant(self.manager, "tasks.view_all", "activity.view", "submissions.view_all")
        version = add_review(self.task, "approved", reviewer=self.reviewer)
        TaskSubmissionAttachment.objects.create(
            submission=version, evidence_type="document", file="p.pdf", original_filename="plan.pdf",
            validated_content_type="application/pdf", file_size=10, uploading_membership_id_snapshot=self.employee.pk)
        data = self.detail(self.audit("submission.submitted", version))
        self.assertEqual(data["files"], [])
        self.assertNotIn("plan.pdf", str(data))
