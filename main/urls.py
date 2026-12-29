from django.urls import path, include

from rest_framework.routers import DefaultRouter

from .views import DocumentViewSet, api_quiz_generate


router = DefaultRouter()
router.register(r'documents', DocumentViewSet, basename='document')

urlpatterns = [
    path('', include(router.urls)),
    path("quiz/generate/", api_quiz_generate, name="api_quiz_generate"),
]