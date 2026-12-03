from rest_framework import serializers

from .models import Sketch, ArtistProfile, PortfolioWork, Style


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


class SketchUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sketch
        fields = ["is_saved"]
        extra_kwargs = {"is_saved": {"required": True}}


class ArtistSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistProfile
        fields = ["id", "display_name", "bio", "photo", "experience_years", "styles"]
        read_only_fields = fields


class PortfolioWorkSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioWork
        fields = ["id", "style", "title", "description", "image", "created_at"]
        read_only_fields = fields


class ArtistDetailSerializer(ArtistSerializer):
    works = PortfolioWorkSerializer(many=True, read_only=True)

    class Meta(ArtistSerializer.Meta):
        fields = ArtistSerializer.Meta.fields + ["works"]
        read_only_fields = fields

class StyleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Style
        fields = ["id", "name", "slug", "description"]
        read_only_fields = fields

