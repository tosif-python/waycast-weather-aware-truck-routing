from django.conf import settings
from django.http import FileResponse
from django.urls import include, path
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe


@require_safe
@never_cache
def dashboard(request):
    return FileResponse((settings.FRONTEND_DIST / "index.html").open("rb"), content_type="text/html")


urlpatterns = [path("", dashboard), path("", include("config.urls"))]
