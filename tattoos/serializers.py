from rest_framework import serializers

from users.models import User

from .models import Sketch, ArtistProfile, PortfolioWork, Style, TattooRequest, RequestReference, Appointment

from django.db import transaction
from rest_framework import serializers

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers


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


class TattooRequestCreateSerializer(serializers.ModelSerializer):
    artist = serializers.PrimaryKeyRelatedField(queryset=ArtistProfile.objects.filter(is_active=True))
    sketches = serializers.PrimaryKeyRelatedField(many=True, required=False, queryset=Sketch.objects.none())
    references = serializers.ListField(child=serializers.ImageField(), required=False, max_length=5)

    class Meta:
        model = TattooRequest
        fields = ["artist", "description", "placement", "size", "sketches", "references"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        user = self.context["request"].user
        self.fields["sketches"].child_relation.queryset = Sketch.objects.filter(client=user, is_saved=True)

    def validate_artist(self, value):
        if value.user == self.context["request"].user:
            raise serializers.ValidationError("You cannot send a request to yourself.")
        return value

    def create(self, validated_data):
        sketches = validated_data.pop("sketches", [])
        references = validated_data.pop("references", [])
        with transaction.atomic():
            tattoo_request = TattooRequest.objects.create(**validated_data)
            tattoo_request.sketches.set(sketches)
            for image in references:
                RequestReference.objects.create(request=tattoo_request, image=image)
        return tattoo_request


class ArtistRequestUpdateSerializer(serializers.ModelSerializer):
    starts_at = serializers.DateTimeField(required=False)
    ends_at = serializers.DateTimeField(required=False)

    class Meta:
        model = TattooRequest
        fields = ["status", "artist_comment", "starts_at", "ends_at"]
        extra_kwargs = {"status": {"required": True}}

    def validate_status(self, value):
        transitions = {
            TattooRequest.Status.NEW: [TattooRequest.Status.ACCEPTED, TattooRequest.Status.DECLINED],
            TattooRequest.Status.ACCEPTED: [TattooRequest.Status.COMPLETED],
        }
        if value not in transitions.get(self.instance.status, []):
            raise serializers.ValidationError("This status change is not allowed.")
        return value

    def validate(self, attrs):
        if attrs["status"] == TattooRequest.Status.ACCEPTED:
            starts_at = attrs.get("starts_at")
            ends_at = attrs.get("ends_at")
            if not starts_at:
                raise serializers.ValidationError({"starts_at": ["This field is required."]})
            if not ends_at:
                raise serializers.ValidationError({"ends_at": ["This field is required."]})
            if ends_at <= starts_at:
                raise serializers.ValidationError({"ends_at": ["End time must be after start time."]})
            if starts_at <= timezone.now():
                raise serializers.ValidationError({"starts_at": ["Start time cannot be in the past."]})
            overlaps = Appointment.objects.filter(
                request__artist=self.instance.artist, starts_at__lt=ends_at, ends_at__gt=starts_at
            ).exists()
            if overlaps:
                raise serializers.ValidationError({"starts_at": ["This time overlaps with another appointment."]})
        return attrs

    def update(self, instance, validated_data):
        starts_at = validated_data.pop("starts_at", None)
        ends_at = validated_data.pop("ends_at", None)
        with transaction.atomic():
            instance = super().update(instance, validated_data)
            if instance.status == TattooRequest.Status.ACCEPTED:
                Appointment.objects.create(request=instance, starts_at=starts_at, ends_at=ends_at)
        return instance