from rest_framework import serializers

from .models import (
    ArtistProfile,
    PortfolioWork,
    RequestReference,
    Sketch,
    Style,
    TattooRequest,
)


class StyleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Style
        fields = ("id", "name", "slug", "description")


class PortfolioWorkSerializer(serializers.ModelSerializer):
    class Meta:
        model = PortfolioWork
        fields = ("id", "artist", "style", "title", "description", "image", "created_at")
        read_only_fields = ("id", "artist", "created_at")


class ArtistSerializer(serializers.ModelSerializer):
    styles = StyleSerializer(many=True, read_only=True)

    class Meta:
        model = ArtistProfile
        fields = ("id", "display_name", "bio", "photo", "experience_years", "styles")


class ArtistDetailSerializer(ArtistSerializer):
    works = PortfolioWorkSerializer(many=True, read_only=True)

    class Meta(ArtistSerializer.Meta):
        fields = ArtistSerializer.Meta.fields + ("works",)


class SketchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sketch
        fields = ("id", "style", "prompt", "image", "is_saved", "created_at")
        read_only_fields = ("id", "created_at")


class SketchUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sketch
        fields = ("is_saved",)


class RequestReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestReference
        fields = ("id", "image")


class TattooRequestSerializer(serializers.ModelSerializer):
    references = RequestReferenceSerializer(many=True, read_only=True)
    client_username = serializers.CharField(source="client.username", read_only=True)

    class Meta:
        model = TattooRequest
        fields = (
            "id", "client", "client_username", "artist", "sketches",
            "description", "placement", "size", "status", "artist_comment",
            "references", "created_at", "updated_at",
        )
        read_only_fields = (
            "id", "client", "status", "artist_comment", "created_at", "updated_at",
        )

    def validate_artist(self, value):
        if not value.is_active:
            raise serializers.ValidationError("This artist is not available.")
        return value

    def validate_sketches(self, value):
        user = self.context["request"].user
        if any(s.client_id != user.id for s in value):
            raise serializers.ValidationError("You can attach only your own sketches.")
        return value


class ArtistRequestUpdateSerializer(serializers.ModelSerializer):
    """Майстер: змінює статус і лишає коментар."""

    ALLOWED = {
        TattooRequest.Status.NEW: {TattooRequest.Status.ACCEPTED, TattooRequest.Status.DECLINED},
        TattooRequest.Status.ACCEPTED: {TattooRequest.Status.COMPLETED, TattooRequest.Status.DECLINED},
    }

    class Meta:
        model = TattooRequest
        fields = ("status", "artist_comment")

    def validate_status(self, value):
        allowed = self.ALLOWED.get(self.instance.status, set())
        if value not in allowed:
            raise serializers.ValidationError(
                f"Cannot change status from '{self.instance.status}' to '{value}'."
            )
        return value


class ClientRequestUpdateSerializer(serializers.ModelSerializer):
    """Клієнт: може лише скасувати заявку."""

    class Meta:
        model = TattooRequest
        fields = ("status",)

    def validate_status(self, value):
        if value != TattooRequest.Status.CANCELLED:
            raise serializers.ValidationError("Client can only cancel a request.")
        if self.instance.status not in (TattooRequest.Status.NEW, TattooRequest.Status.ACCEPTED):
            raise serializers.ValidationError("This request can no longer be cancelled.")
        return value