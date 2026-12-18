from rest_framework import serializers

from ..models import StaffAction


class StaffActionSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = StaffAction
        fields = [
            "id", "actor", "action", "object_type", "object_id", "object_repr", "reason",
            "changes", "created_at",
        ]

    def get_actor(self, obj):
        return {"id": obj.actor_id, "full_name": obj.actor.full_name or f"User #{obj.actor_id}"}
