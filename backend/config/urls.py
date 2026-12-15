from django.urls import path
from rest_framework.decorators import api_view
from rest_framework.response import Response
from planning import route_plan


@api_view(["GET"])
def health(request):
    return Response({"status": "ok"})


urlpatterns = [
    path("api/health/", health, name="health"),
    path("api/routes/plan/", route_plan, name="route-plan"),
]
