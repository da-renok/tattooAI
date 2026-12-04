from rest_framework import serializers

from users.models import User

from .models import Sketch, ArtistProfile, PortfolioWork, Style, TattooRequest, RequestReference, Appointment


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


class RequestClientSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "email", "phone"]
        read_only_fields = fields


class RequestArtistSerializer(serializers.ModelSerializer):
    class Meta:
        model = ArtistProfile
        fields = ["id", "display_name", "photo"]
        read_only_fields = fields


class RequestReferenceSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestReference
        fields = ["id", "image"]
        read_only_fields = fields


class AppointmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Appointment
        fields = ["starts_at", "ends_at"]
        read_only_fields = fields


class TattooRequestSerializer(serializers.ModelSerializer):
    client = RequestClientSerializer(read_only=True)
    artist = RequestArtistSerializer(read_only=True)
    sketches = SketchDetailSerializer(many=True, read_only=True)
    references = RequestReferenceSerializer(many=True, read_only=True)
    appointment = AppointmentSerializer(read_only=True)

    class Meta:
        model = TattooRequest
        fields = [
            "id", "client", "artist", "sketches", "references", "description",
            "placement", "size", "status", "artist_comment", "appointment",
            "created_at", "updated_at",
        ]
        read_only_fields = fields


class TattooRequestCancelSerializer(serializers.ModelSerializer):
    class Meta:
        model = TattooRequest
        fields = ["status"]
        extra_kwargs = {"status": {"required": True}}

    def validate_status(self, value):
        if value != TattooRequest.Status.CANCELLED:
            raise serializers.ValidationError("You can only set status to 'cancelled'.")
        if self.instance and self.instance.status != TattooRequest.Status.NEW:
            raise serializers.ValidationError("Only new requests can be cancelled.")
        return value
