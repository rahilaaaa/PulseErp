from rest_framework import serializers

from .events import EVENTS
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    module = serializers.CharField(source="module_key")
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id", "event_type", "module", "title", "body", "link",
            "is_read", "read_at", "created_at", "actor_name",
        ]

    def get_actor_name(self, obj):
        if obj.actor is None:
            return ""
        return obj.actor.get_full_name() or obj.actor.email


class PreferenceItemSerializer(serializers.Serializer):
    event_type = serializers.ChoiceField(choices=list(EVENTS))
    in_app = serializers.BooleanField()
    email = serializers.BooleanField()
