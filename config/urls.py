from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

urlpatterns = [
    path('', RedirectView.as_view(pattern_name='acesso:home')),
    path('admin/', admin.site.urls),
    path('', include('cadastros.urls')),
    path('', include('cronograma.urls')),
    path('', include('presenca.urls')),
    path('', include('relatorios.urls')),
    path('', include('responsabilidades.urls')),
    path('auth/', include('acesso.urls')),
]
