from rest_framework.permissions import BasePermission

from users.models import User


class IsClient(BasePermission):
    message = "Only clients can do this."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == User.Role.CLIENT)


class IsArtist(BasePermission):
    message = "Only artists can do this."

    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.role == User.Role.ARTIST)


class IsPortfolioOwner(BasePermission):
    """Майстер може змінювати лише власні роботи."""

    def has_object_permission(self, request, view, obj):
        return obj.artist.user_id == request.user.id