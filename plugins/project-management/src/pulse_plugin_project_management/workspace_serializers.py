from rest_framework import serializers

from .serializers import TaskWriteSerializer


class WorkspaceEditSerializer(TaskWriteSerializer):
    revision = serializers.CharField(max_length=128)
    title = serializers.CharField(max_length=200, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=TaskWriteSerializer().fields["priority"].choices, required=False)
    reviewer_membership_id = serializers.IntegerField(min_value=1, required=False)
    project_id = None
    submission_policy_id = None

    def validate(self, attrs):
        if set(self.initial_data) - self.fields.keys():
            raise serializers.ValidationError("Unknown or protected task field.")
        if len(attrs) < 2:
            raise serializers.ValidationError("Choose at least one change.")
        return attrs


class HistoryParams(serializers.Serializer):
    search = serializers.CharField(required=False, max_length=100, allow_blank=True)
    person = serializers.CharField(required=False, max_length=100, allow_blank=True)
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    oldest = serializers.BooleanField(required=False)
    version = serializers.IntegerField(required=False, min_value=1, max_value=2147483647)
    page = serializers.IntegerField(required=False, min_value=1, max_value=1000000)
    cursor = serializers.CharField(required=False, max_length=2048)
    status = serializers.ChoiceField(choices=["draft", "submitted"], required=False)
    decision = serializers.ChoiceField(choices=["approved", "changes_requested"], required=False)
    files = serializers.BooleanField(required=False)
    event = serializers.CharField(required=False, max_length=80)
    field = serializers.ChoiceField(choices=["reviewer", "assignee", "policy"], required=False)
    subject = serializers.IntegerField(required=False, min_value=1)
    after = serializers.IntegerField(required=False, min_value=1, max_value=9223372036854775807)

    def validate(self, attrs):
        if attrs.get("start") and attrs.get("end") and attrs["start"] > attrs["end"]:
            raise serializers.ValidationError({"end": "Choose an end date on or after the start."})
        return attrs
