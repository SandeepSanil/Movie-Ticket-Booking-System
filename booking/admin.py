from django.contrib import admin

from .models import Booking, BookingSeat, Movie, Show, Theatre


class ReadOnlyManagedAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Movie)
class MovieAdmin(ReadOnlyManagedAdmin):
    list_display = ('movie_title', 'genre', 'language', 'rating', 'movie_status')
    list_filter = ('movie_status', 'genre', 'language')
    search_fields = ('movie_title',)


@admin.register(Theatre)
class TheatreAdmin(ReadOnlyManagedAdmin):
    list_display = ('theatre_name', 'city', 'total_seats', 'theatre_status')
    list_filter = ('theatre_status', 'city')
    search_fields = ('theatre_name', 'city')


@admin.register(Show)
class ShowAdmin(ReadOnlyManagedAdmin):
    list_display = ('movie', 'theatre', 'show_date', 'show_time', 'ticket_price', 'show_status')
    list_filter = ('show_status', 'show_date')


@admin.register(Booking)
class BookingAdmin(ReadOnlyManagedAdmin):
    list_display = (
        'booking_id', 'customer_name', 'show', 'number_of_tickets',
        'booking_status', 'payment_status',
    )
    list_filter = ('booking_status', 'payment_status')
    search_fields = ('customer_name', 'customer_email')
    readonly_fields = ('booking_date',)


@admin.register(BookingSeat)
class BookingSeatAdmin(ReadOnlyManagedAdmin):
    list_display = ('booking', 'show', 'seat_number')
