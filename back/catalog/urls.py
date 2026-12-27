from django.urls import path

from .views import AttractionDetailView, CabinDetailView, HomeView

app_name = "catalog"

urlpatterns = [
    path("", HomeView.as_view(), name="home"),
    path("domki/<slug:slug>/", CabinDetailView.as_view(), name="cabin_detail"),
    path("atrakcje/<slug:slug>/", AttractionDetailView.as_view(), name="attraction_detail"),
]
