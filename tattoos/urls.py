from django.urls import path

from .views import SketchListView


urlpatterns = [
    path("sketches/", SketchListView.as_view()),
]
