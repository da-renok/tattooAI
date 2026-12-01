from rest_framework.routers import SimpleRouter

from .views import (
    ArtistViewSet,
    PortfolioWorkViewSet,
    SketchViewSet,
    StyleViewSet,
    TattooRequestViewSet,
)

router = SimpleRouter()
router.register("styles", StyleViewSet, basename="style")
router.register("artists", ArtistViewSet, basename="artist")
router.register("portfolio", PortfolioWorkViewSet, basename="portfolio")
router.register("sketches", SketchViewSet, basename="sketch")
router.register("requests", TattooRequestViewSet, basename="request")

urlpatterns = router.urls