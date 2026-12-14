"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.urls import include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),

    path('api/accounts/', include('accounts.urls')),

    path('api/riders/', include('riders.urls')),
    path('api/admin/riders/', include('riders.admin_urls')),
    path('api/admin/rider-documents/', include('riders.admin_document_urls')),
    path('api/passengers/', include('passengers.urls')),
    path('api/passengers/admin/', include('passengers.admin_urls')),
    path('api/trips/', include('trips.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/notifications/admin/', include('notifications.admin_urls')),
    path('api/incidents/', include('incidents.urls')),
    path('api/identification/', include('identification.urls')),
    path('api/emergency/', include('emergency.urls')),
    path('api/dashboard/', include('dashboard.urls')),
]
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
