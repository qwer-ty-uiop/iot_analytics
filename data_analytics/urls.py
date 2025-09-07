from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('upload/', views.upload_file, name='upload_file'),
    path('file/<uuid:file_id>/', views.file_detail, name='file_detail'),
    path('file/<uuid:file_id>/import/', views.import_to_iotdb, name='import_to_iotdb'),
    path('attribute-curves/', views.plot_attribute_curves, name='attribute_curves'),
    path('histogram-analysis/', views.histogram_analysis, name='histogram_analysis'),
    path('correlation-analysis/', views.correlation_analysis, name='correlation_analysis'),
    path('engine-condition-analysis/', views.engine_condition_analysis, name='engine_condition_analysis'),
]
    