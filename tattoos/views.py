from uuid import uuid4
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from rest_framework.views import APIView
from .image_generator import generate_sketch
from .models import Sketch
from .serializers import SketchSerializer,SketchDetailSerializer


class SketchListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        sketches = Sketch.objects.filter(client=request.user)
        serializer = SketchSerializer(sketches, many=True, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def post(self, request):
        serializer = SketchSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        style = serializer.validated_data.get("style")
        prompt = serializer.validated_data["prompt"]
        image_raw = generate_sketch(prompt, style)
        image = ContentFile(image_raw, name=f"{uuid4()}.jpg")
        serializer.save(client=request.user, image=image)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class SketchDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, sketch_id):
        sketch = get_object_or_404(Sketch, id=sketch_id, client=request.user)
        serializer = SketchDetailSerializer(sketch, context={"request": request})
        return Response(serializer.data, status=status.HTTP_200_OK)

    def delete(self, request, sketch_id):
        sketch = get_object_or_404(Sketch, id=sketch_id, client=request.user)
        sketch.image.delete(save=False)
        sketch.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)