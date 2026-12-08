from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('movies/', views.movie_list, name='movie_list'),
    path('movies/<int:movie_id>/', views.movie_detail, name='movie_detail'),
    path('shows/<int:show_id>/seats/', views.seat_selection, name='seat_selection'),
    path('shows/<int:show_id>/book/', views.create_booking, name='create_booking'),
    path('bookings/<int:booking_id>/', views.booking_confirmation, name='booking_confirmation'),
]
