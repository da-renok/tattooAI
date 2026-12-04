from uuid import uuid4
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from .image_generator import generate_sketch
from .models import Sketch, ArtistProfile, Style, TattooRequest
from .permissions import IsArtist
from .serializers import SketchSerializer, SketchDetailSerializer, ArtistSerializer, ArtistDetailSerializer, \
    SketchUpdateSerializer, StyleSerializer, TattooRequestSerializer, TattooRequestCancelSerializer, \
    TattooRequestCreateSerializer, ArtistRequestUpdateSerializer
from .throttles import SketchCreateThrottle
from rest_framework.exceptions import ValidationError


class SketchListView(APIView):
    permission_classes = [IsAuthenticated]

    def get_throttles(self):
        if self.request.method == "POST":
            return [SketchCreateThrottle()]
        return []

    def get(self, request):
        sketches = Sketch.objects.filter(client=request.user, is_saved=True)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(sketches, request, view=self)
        serializer = SketchSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = SketchSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        style = serializer.validated_data.get("style")
        prompt = serializer.validated_data["prompt"]
        image_raw = generate_sketch(prompt, style)
        for sketch in Sketch.objects.filter(client=request.user, is_saved=False):
            sketch.image.delete(save=False)
            sketch.delete()
        image = ContentFile(image_raw, name=f"{uuid4()}.jpg")
        serializer.save(client=request.user, image=image)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SketchDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, sketch_id):
        sketch = get_object_or_404(Sketch, id=sketch_id, client=request.user, is_saved=True)
        serializer = SketchDetailSerializer(sketch, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, sketch_id):
        sketch = get_object_or_404(Sketch, id=sketch_id, client=request.user)
        if sketch.tattoo_requests.exists():
            raise ValidationError({"sketch": ["Sketch is attached to a request and cannot be deleted."]})
        sketch.image.delete(save=False)
        sketch.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def patch(self, request, sketch_id):
        sketch = get_object_or_404(Sketch, id=sketch_id, client=request.user, is_saved=False)
        serializer = SketchUpdateSerializer(sketch, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        sketch_serializer = SketchDetailSerializer(sketch, context={"request": request})
        return Response(sketch_serializer.data, status=status.HTTP_200_OK)


class ArtistProfileListView(APIView):
    def get(self, request):
        artists = ArtistProfile.objects.filter(is_active=True).prefetch_related("styles")
        style = request.query_params.get("style")
        if style:
            artists = artists.filter(styles__slug=style)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(artists, request, view=self)
        serializer = ArtistSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)


class ArtistProfileDetailView(APIView):
    def get(self, request, artist_id):
        artist = get_object_or_404(ArtistProfile.objects.prefetch_related("styles", "works"),
                                   id=artist_id, is_active=True)
        serializer = ArtistDetailSerializer(artist, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)


class StyleListView(APIView):
    def get(self, request):
        styles = Style.objects.all()
        serializer = StyleSerializer(styles, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class TattooRequestListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        tattoo_requests = (
            TattooRequest.objects.filter(client=request.user)
            .select_related("client", "artist", "appointment")
            .prefetch_related("sketches", "references")
        )
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(tattoo_requests, request, view=self)
        serializer = TattooRequestSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = TattooRequestCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        tattoo_request = serializer.save(client=request.user)
        response_serializer = TattooRequestSerializer(tattoo_request, context={"request": request})
        return Response(response_serializer.data, status=status.HTTP_201_CREATED)

class TattooRequestDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, request_id):
        tattoo_request = get_object_or_404(
            TattooRequest.objects.select_related("client", "artist", "appointment")
            .prefetch_related("sketches", "references"),
            id=request_id, client=request.user)
        serializer = TattooRequestSerializer(tattoo_request, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, request_id):
        tattoo_request = get_object_or_404(TattooRequest, id=request_id, client=request.user)
        serializer = TattooRequestCancelSerializer(tattoo_request, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        response_serializer = TattooRequestSerializer(tattoo_request, context={"request": request})
        return Response(response_serializer.data, status=status.HTTP_200_OK)


class ArtistRequestListView(APIView):
    permission_classes = [IsArtist]

    def get(self, request):
        tattoo_requests = (
            TattooRequest.objects.filter(artist=request.user.artist_profile)
            .select_related("client", "artist", "appointment")
            .prefetch_related("sketches", "references")
        )
        request_status = request.query_params.get("status")
        if request_status:
            tattoo_requests = tattoo_requests.filter(status=request_status)
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(tattoo_requests, request, view=self)
        serializer = TattooRequestSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)


class ArtistRequestDetailView(APIView):
    permission_classes = [IsArtist]

    def get(self, request, request_id):
        tattoo_request = get_object_or_404(
            TattooRequest.objects.select_related("client", "artist", "appointment")
            .prefetch_related("sketches", "references"),
            id=request_id, artist=request.user.artist_profile)
        serializer = TattooRequestSerializer(tattoo_request, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def patch(self, request, request_id):
        tattoo_request = get_object_or_404(TattooRequest, id=request_id, artist=request.user.artist_profile)
        serializer = ArtistRequestUpdateSerializer(tattoo_request, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        response_serializer = TattooRequestSerializer(tattoo_request, context={"request": request})
        return Response(response_serializer.data, status=status.HTTP_200_OK)