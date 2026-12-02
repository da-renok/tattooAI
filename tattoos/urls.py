from django.urls import path

from .views import SketchListView, SketchDetailView


urlpatterns = [
    path("sketches/", SketchListView.as_view()),
    path("sketches/<int:sketch_id>/", SketchDetailView.as_view()),
]
