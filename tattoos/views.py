from rest_framework import mixins, serializers, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from users.models import User

from .models import (
    ArtistProfile,
    PortfolioWork,
    RequestReference,
    Sketch,
    Style,
    TattooRequest,
)
from .permissions import IsArtist, IsClient, IsPortfolioOwner
from .serializers import (
    ArtistDetailSerializer,
    ArtistRequestUpdateSerializer,
    ArtistSerializer,
    ClientRequestUpdateSerializer,
    PortfolioWorkSerializer,
    SketchSerializer,
    SketchUpdateSerializer,
    StyleSerializer,
    TattooRequestSerializer,
)


class StyleViewSet(viewsets.ReadOnlyModelViewSet):
    """Публічно: GET /api/styles/, /api/styles/{id}/"""

    queryset = Style.objects.all()
    serializer_class = StyleSerializer
    permission_classes = [AllowAny]


class ArtistViewSet(viewsets.ReadOnlyModelViewSet):
    """Публічно: каталог майстрів. Фільтр: ?style=<slug>"""

    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = ArtistProfile.objects.filter(is_active=True).prefetch_related("styles")
        if self.action == "retrieve":
            qs = qs.prefetch_related("works")
        style = self.request.query_params.get("style")
        if style:
            qs = qs.filter(styles__slug=style).distinct()
        return qs

    def get_serializer_class(self):
        return ArtistDetailSerializer if self.action == "retrieve" else ArtistSerializer


class PortfolioWorkViewSet(viewsets.ModelViewSet):
    """
    Читати можуть усі (фільтри: ?artist=<id>, ?style=<slug>).
    Створювати/змінювати/видаляти — тільки майстер і лише власні роботи.
    """

    serializer_class = PortfolioWorkSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = PortfolioWork.objects.select_related("artist", "style")
        artist = self.request.query_params.get("artist")
        style = self.request.query_params.get("style")
        if artist:
            qs = qs.filter(artist_id=artist)
        if style:
            qs = qs.filter(style__slug=style)
        return qs

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action == "create":
            return [IsArtist()]
        return [IsArtist(), IsPortfolioOwner()]

    def perform_create(self, serializer):
        profile = getattr(self.request.user, "artist_profile", None)
        if profile is None:
            raise PermissionDenied("Artist profile is not created yet. Contact the administrator.")
        serializer.save(artist=profile)


class SketchViewSet(viewsets.ModelViewSet):
    """
    Ескізи клієнта (лише власні).
    PATCH дозволяє змінити тільки is_saved.
    """

    permission_classes = [IsClient]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        return Sketch.objects.filter(client=self.request.user).select_related("style")

    def get_serializer_class(self):
        if self.action in ("update", "partial_update"):
            return SketchUpdateSerializer
        return SketchSerializer

    def perform_create(self, serializer):
        serializer.save(client=self.request.user)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(SketchSerializer(instance, context=self.get_serializer_context()).data)


class TattooRequestViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """
    Заявки на татуювання.
    - Клієнт: створює (POST), бачить свої, може скасувати (PATCH status=cancelled).
    - Майстер: бачить заявки, адресовані йому, змінює статус і коментар (PATCH).
    Референси: у multipart-запиті поле reference_images (можна кілька файлів).
    """

    http_method_names = ["get", "post", "patch", "head", "options"]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = TattooRequest.objects.select_related("client", "artist").prefetch_related(
            "sketches", "references"
        )
        if user.role == User.Role.ARTIST:
            return qs.filter(artist__user=user)
        return qs.filter(client=user)

    def get_permissions(self):
        if self.action == "create":
            return [IsClient()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.action in ("update", "partial_update"):
            if self.request.user.role == User.Role.ARTIST:
                return ArtistRequestUpdateSerializer
            return ClientRequestUpdateSerializer
        return TattooRequestSerializer

    def perform_create(self, serializer):
        files = self.request.FILES.getlist("reference_images")
        image_field = serializers.ImageField()
        for f in files:
            image_field.run_validation(f)  # перевіряє, що це справжнє зображення
        tattoo_request = serializer.save(client=self.request.user)
        for f in files:
            RequestReference.objects.create(request=tattoo_request, image=f)

    def partial_update(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            TattooRequestSerializer(instance, context=self.get_serializer_context()).data
        )