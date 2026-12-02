from rest_framework import serializers

from .models import Sketch


class SketchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sketch
        fields = ["id", "prompt", "style", "image", "is_saved", "created_at"]
        read_only_fields = ["id", "image", "is_saved", "created_at"]


class SketchDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sketch
        fields = ["id", "prompt", "style", "image", "is_saved", "created_at"]
        read_only_fields = fields
