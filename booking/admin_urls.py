from django.urls import path

from . import admin_views as views

urlpatterns = [
    path('', views.dashboard, name='admin_dashboard'),
    path('movies/', views.movie_list, name='manage_movies'),
    path('movies/new/', views.movie_edit, name='movie_create'),
    path('movies/<int:movie_id>/edit/', views.movie_edit, name='movie_edit'),
    path('movies/<int:movie_id>/delete/', views.movie_delete, name='movie_delete'),
    path('theatres/', views.theatre_list, name='manage_theatres'),
    path('theatres/new/', views.theatre_edit, name='theatre_create'),
    path('theatres/<int:theatre_id>/edit/', views.theatre_edit, name='theatre_edit'),
    path('theatres/<int:theatre_id>/delete/', views.theatre_delete, name='theatre_delete'),
    path('shows/', views.show_list, name='manage_shows'),
    path('shows/new/', views.show_edit, name='show_create'),
    path('shows/<int:show_id>/edit/', views.show_edit, name='show_edit'),
    path('shows/<int:show_id>/cancel/', views.show_cancel, name='show_cancel'),
    path('bookings/', views.booking_list, name='manage_bookings'),
    path('bookings/<int:booking_id>/', views.booking_detail, name='manage_booking_detail'),
    path('bookings/<int:booking_id>/cancel/', views.booking_cancel, name='booking_cancel'),
    path('bookings/<int:booking_id>/mark-paid/', views.booking_mark_paid, name='booking_mark_paid'),
    path('reports/', views.reports, name='reports'),
]
