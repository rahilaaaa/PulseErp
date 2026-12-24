from urllib.parse import urlsplit

from rest_framework import serializers

from .models import TaskComment, TaskCommentAttachment, TaskSubmission, TaskSubmissionAttachment, TaskSubmissionLink, TaskSubmissionPolicy
from .services.policies import validate_configuration


class SubmissionPolicyReadSerializer(serializers.ModelSerializer):
    created_by_name = serializers.SerializerMethodField()

    class Meta:
        model = TaskSubmissionPolicy
        fields = [
            "id", "name", "description", "version", "is_active", "is_company_default",
            "allowed_evidence_types", "required_evidence_types", "requirement_groups",
            "minimum_description_length", "maximum_attachment_count",
            "maximum_image_size_bytes", "maximum_document_size_bytes",
            "maximum_video_size_bytes", "review_required", "reviewer_rule",
            "created_by_name", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "version", "created_by_name", "created_at", "updated_at"]

    def get_created_by_name(self, obj):
        if not obj.created_by_id:
            return None
        return obj.created_by.get_full_name().strip() or obj.created_by.email


class SubmissionPolicyWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=160, required=True)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    is_active = serializers.BooleanField(required=False, default=True)
    is_company_default = serializers.BooleanField(required=False, default=False)
    allowed_evidence_types = serializers.ListField(child=serializers.ChoiceField(choices=("description", "image", "document", "video", "external_link")), required=True, allow_empty=False)
    required_evidence_types = serializers.ListField(child=serializers.ChoiceField(choices=("description", "image", "document", "video", "external_link")), required=True, allow_empty=True)
    requirement_groups = serializers.JSONField(required=False, default=list)
    minimum_description_length = serializers.IntegerField(min_value=0, max_value=10000, required=False, default=20)
    maximum_attachment_count = serializers.IntegerField(min_value=0, required=False, default=10)
    maximum_image_size_bytes = serializers.IntegerField(min_value=1, required=False, default=25 * 1024 * 1024)
    maximum_document_size_bytes = serializers.IntegerField(min_value=1, required=False, default=25 * 1024 * 1024)
    maximum_video_size_bytes = serializers.IntegerField(min_value=1, required=False, default=100 * 1024 * 1024)
    review_required = serializers.BooleanField(required=False, default=True)
    reviewer_rule = serializers.ChoiceField(choices=TaskSubmissionPolicy.ReviewerRule.choices, required=False, default=TaskSubmissionPolicy.ReviewerRule.PROJECT_MANAGER)

    def validate(self, attrs):
        company = self.context["company"]
        existing = self.instance
        try:
            validate_configuration(company=company, data=attrs, existing=existing)
        except Exception as exc:
            from django.core.exceptions import ValidationError as DjangoValidationError

            if isinstance(exc, DjangoValidationError):
                raise serializers.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages) from exc
            raise
        return attrs


class TaskPolicyAssignmentSerializer(serializers.Serializer):
    policy_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    reviewer_membership_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class SubmissionDraftWriteSerializer(serializers.Serializer):
    description = serializers.CharField(required=False, allow_blank=True, max_length=50000)


class TaskSubmissionAttachmentReadSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TaskSubmissionAttachment
        fields = ["id", "evidence_type", "original_filename", "validated_content_type", "file_size", "validation_status", "created_at", "download_url"]

    def get_download_url(self, obj):
        request = self.context.get("request")
        if not request:
            return None
        from apps.authorization.access import has_company_permission

        if not has_company_permission(user=request.user, company=request.company, permission="project_management.attachments.download"):
            return None
        return f"/api/plugins/project-management/attachments/{obj.pk}/download/"


class TaskSubmissionLinkReadSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskSubmissionLink
        fields = ["id", "url", "created_at"]


class TaskSubmissionReadSerializer(serializers.ModelSerializer):
    attachments = serializers.SerializerMethodField()
    links = TaskSubmissionLinkReadSerializer(many=True, read_only=True)
    subject_membership_id = serializers.IntegerField(source="subject_membership_id_snapshot", read_only=True)
    submitter_membership_id = serializers.IntegerField(source="submitter_membership_id_snapshot", read_only=True)
    reviewer_membership_id = serializers.IntegerField(source="reviewer_membership_id_snapshot", read_only=True, allow_null=True)
    review = serializers.SerializerMethodField()

    class Meta:
        model = TaskSubmission
        fields = [
            "id", "task_id", "version", "submitter_membership_id", "subject_membership_id",
            "reviewer_membership_id", "description", "status", "policy_id", "policy_snapshot",
            "attachments", "links", "review", "created_at", "updated_at", "submitted_at",
        ]
        read_only_fields = fields

    def get_review(self, obj):
        # The reverse one-to-one raises an AttributeError subclass when no review exists.
        review = getattr(obj, "review", None)
        if review is None:
            return None
        return {
            "decision": review.decision,
            "feedback": review.feedback,
            "reviewer_membership_id": review.reviewer_membership_id_snapshot,
            "decided_at": review.decided_at,
        }

    def get_attachments(self, obj):
        request = self.context.get("request")
        if not request:
            return []
        from apps.authorization.access import has_company_permission

        if not has_company_permission(user=request.user, company=request.company, permission="project_management.attachments.view"):
            return []
        return TaskSubmissionAttachmentReadSerializer(obj.attachments.all(), many=True, context=self.context).data


class SubmissionLinkWriteSerializer(serializers.Serializer):
    url = serializers.URLField(max_length=2048)

    def validate_url(self, value):
        parsed = urlsplit(value)
        if parsed.scheme.lower() != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise serializers.ValidationError("Use a valid HTTPS URL without embedded credentials.")
        return value


class SubmissionAttachmentWriteSerializer(serializers.Serializer):
    evidence_type = serializers.ChoiceField(choices=TaskSubmissionAttachment.EvidenceType.choices)
    file = serializers.FileField()


class ReviewDecisionSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["approved", "changes_requested"])
    feedback = serializers.CharField(required=False, allow_blank=True, default="", max_length=5000)
    version = serializers.IntegerField(min_value=1)


class ReviewerAssignmentSerializer(serializers.Serializer):
    reviewer_membership_id = serializers.IntegerField(min_value=1)


class TaskCommentWriteSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000, allow_blank=True, required=False)


class TaskCommentAttachmentReadSerializer(serializers.ModelSerializer):
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = TaskCommentAttachment
        fields = ["id", "evidence_type", "original_filename", "validated_content_type", "file_size", "created_at", "download_url"]
        read_only_fields = fields

    def get_download_url(self, obj):
        request = self.context.get("request")
        if request is None:
            return None
        return f"/api/plugins/project-management/comment-attachments/{obj.pk}/download/"


class TaskCommentReadSerializer(serializers.ModelSerializer):
    author_membership_id = serializers.IntegerField(source="author_membership_id_snapshot", read_only=True)
    author_name = serializers.SerializerMethodField()
    attachments = TaskCommentAttachmentReadSerializer(many=True, read_only=True)

    class Meta:
        model = TaskComment
        fields = ["id", "task_id", "author_membership_id", "author_name", "body", "attachments", "created_at", "updated_at"]
        read_only_fields = fields

    def get_author_name(self, obj):
        if obj.author is None:
            return "Former member"
        user = obj.author.user
        return user.get_full_name().strip() or user.email


class TaskReviewQueueSerializer(serializers.Serializer):
    submission_id = serializers.IntegerField(source="pk", read_only=True)
    task_id = serializers.UUIDField(source="task.pk", read_only=True)
    task_code = serializers.CharField(source="task.code", read_only=True)
    task_title = serializers.CharField(source="task.title", read_only=True)
    project_id = serializers.UUIDField(source="task.project.pk", read_only=True)
    project_name = serializers.CharField(source="task.project.name", read_only=True)
    employee_name = serializers.SerializerMethodField()
    version = serializers.IntegerField(read_only=True)
    submitted_at = serializers.DateTimeField(read_only=True)
    reviewer_membership_id = serializers.IntegerField(source="reviewer_membership_id_snapshot", read_only=True, allow_null=True)
    can_decide = serializers.SerializerMethodField()

    def get_employee_name(self, obj):
        if obj.subject is None:
            return "Former member"
        user = obj.subject.user
        return user.get_full_name().strip() or user.email

    def get_can_decide(self, obj):
        request = self.context.get("request")
        membership = getattr(request, "company_membership", None)
        if membership is None:
            return False
        from apps.authorization.access import has_company_permission

        return (
            obj.reviewer_membership_id_snapshot == membership.pk
            and has_company_permission(
                user=request.user, company=request.company,
                permission="project_management.submissions.review",
            )
        )
