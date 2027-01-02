from rest_framework import serializers

from .models import Project, ProjectMember, Task


class ProjectReadSerializer(serializers.ModelSerializer):
    manager_membership_id = serializers.IntegerField(source="manager_id", read_only=True)
    manager_name = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    created_by_name = serializers.SerializerMethodField()
    default_submission_policy_name = serializers.CharField(source="default_submission_policy.name", read_only=True, allow_null=True)

    class Meta:
        model = Project
        fields = [
            "id", "code", "name", "description", "project_type", "client_reference",
            "manager_membership_id", "manager_name", "start_date", "due_date",
            "default_submission_policy_id", "default_submission_policy_name",
            "completed_at", "priority", "status", "member_count", "created_by_name",
            "created_at", "updated_at",
        ]

    def get_manager_name(self, obj):
        if not obj.manager_id or not obj.manager.user_id:
            return None
        user = obj.manager.user
        return user.get_full_name().strip() or user.email

    def get_member_count(self, obj):
        return sum(1 for member in obj.members.all() if member.removed_at is None and member.membership_id)

    def get_created_by_name(self, obj):
        return obj.created_by.get_full_name().strip() or obj.created_by.email if obj.created_by_id else None




class ProjectWriteSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    project_type = serializers.ChoiceField(choices=Project.Type.choices, required=False)
    client_reference = serializers.CharField(max_length=200, required=False, allow_blank=True, default="")
    manager_membership_id = serializers.IntegerField(required=False, allow_null=True, source="manager_id")
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    priority = serializers.ChoiceField(choices=Project.Priority.choices, required=False)
    default_submission_policy_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class ProjectMemberReadSerializer(serializers.ModelSerializer):
    membership_id = serializers.IntegerField(source="membership_id_snapshot", read_only=True)
    name = serializers.SerializerMethodField()
    email = serializers.SerializerMethodField()

    class Meta:
        model = ProjectMember
        fields = ["membership_id", "name", "email", "joined_at", "added_by_id"]

    def get_name(self, obj):
        if not obj.membership_id or not obj.membership.user_id:
            return "Former member"
        user = obj.membership.user
        return user.get_full_name().strip() or user.email

    def get_email(self, obj):
        return obj.membership.user.email if obj.membership_id and obj.membership.user_id else None


class ProjectMemberWriteSerializer(serializers.Serializer):
    membership_id = serializers.IntegerField(min_value=1)


class TaskReadSerializer(serializers.ModelSerializer):
    project_name = serializers.CharField(source="project.name", read_only=True)
    assignee_membership_id = serializers.IntegerField(source="assignee_membership_id_snapshot", read_only=True)
    assignee_name = serializers.SerializerMethodField()
    assigned_by_name = serializers.SerializerMethodField()
    submission_policy_snapshot = serializers.JSONField(read_only=True)
    reviewer_membership_id = serializers.IntegerField(source="reviewer_membership_id_snapshot", read_only=True, allow_null=True)
    reviewer_name = serializers.SerializerMethodField()

    class Meta:
        model = Task
        fields = [
            "id", "code", "project_id", "project_name", "title", "description",
            "assignee_membership_id", "assignee_name", "assigned_by_name", "priority",
            "status", "start_date", "due_date", "completed_at", "created_at", "updated_at",
            "submission_policy_id", "submission_policy_snapshot", "reviewer_membership_id", "reviewer_name",
        ]

    def get_reviewer_name(self, obj):
        if not obj.reviewer_membership_id_snapshot:
            return None
        if obj.reviewer_id and obj.reviewer.user_id:
            return obj.reviewer.user.get_full_name().strip() or obj.reviewer.user.email
        return "Former member"

    def get_assignee_name(self, obj):
        if obj.assignee_id and obj.assignee.user_id:
            return obj.assignee.user.get_full_name().strip() or obj.assignee.user.email
        return "Former member"

    def get_assigned_by_name(self, obj):
        if obj.assigned_by_id and obj.assigned_by.user_id:
            return obj.assigned_by.user.get_full_name().strip() or obj.assigned_by.user.email
        return "Former member" if obj.assigned_by_membership_id_snapshot else None


class TaskWriteSerializer(serializers.Serializer):
    project_id = serializers.UUIDField(required=False)
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    assignee_membership_id = serializers.IntegerField(min_value=1, required=False)
    priority = serializers.ChoiceField(choices=Project.Priority.choices, required=False, default=Project.Priority.MEDIUM)
    start_date = serializers.DateField(required=False, allow_null=True)
    due_date = serializers.DateField(required=False, allow_null=True)
    submission_policy_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)
    reviewer_membership_id = serializers.IntegerField(required=False, allow_null=True, min_value=1)


class TaskReassignSerializer(serializers.Serializer):
    assignee_membership_id = serializers.IntegerField(min_value=1)


class TaskStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=[(Project.Status.ACTIVE, "Active"), (Project.Status.ON_HOLD, "On hold")])
