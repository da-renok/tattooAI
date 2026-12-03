from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from django.core.exceptions import ValidationError as PasswordError

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    artist_profile_id = serializers.IntegerField(source="artist_profile.id", read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "phone", "role", "artist_profile_id"]
        read_only_fields = fields


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, max_length=128)
    password_confirmation = serializers.CharField(write_only=True, max_length=128)

    class Meta:
        model = User
        fields = [
            "id", "username", "email", "password", "password_confirmation",
            "first_name", "last_name", "phone",
        ]

    def _check_password_strength(self, password, user):
        try:
            validate_password(password, user=user)
        except PasswordError as e:
            raise ValidationError({"password": e.messages})

    def validate(self, attrs):
        password = attrs['password']
        if password != attrs['password_confirmation']:
            raise ValidationError({"password_confirmation": ["Passwords don't match."]})
        attrs.pop('password_confirmation')
        user = User(**attrs)
        self._check_password_strength(password, user)
        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(**validated_data)
        return user
