from django.urls import path

from .views import SketchListView, SketchDetailView, ArtistProfileListView, ArtistProfileDetailView, StyleListView


urlpatterns = [
    path("sketches/", SketchListView.as_view()),
    path("sketches/<int:sketch_id>/", SketchDetailView.as_view()),
    path("artists/", ArtistProfileListView.as_view()),
    path("artists/<int:artist_id>/", ArtistProfileDetailView.as_view()),
    path("styles/", StyleListView.as_view()),
]
