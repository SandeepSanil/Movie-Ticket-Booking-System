from django.db import models


class Movie(models.Model):
    movie_id = models.AutoField(primary_key=True)
    movie_title = models.CharField(max_length=150)
    genre = models.CharField(max_length=100, blank=True, null=True)
    language = models.CharField(max_length=50, blank=True, null=True)
    duration_minutes = models.IntegerField()
    release_date = models.DateField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    rating = models.DecimalField(max_digits=3, decimal_places=1, blank=True, null=True)
    movie_status = models.CharField(max_length=20, blank=True, null=True, default='Active')
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'movies'
        ordering = ['movie_title']

    def __str__(self):
        return self.movie_title

    @property
    def poster_url(self):
        from django.core.files.storage import default_storage

        for extension in ('webp', 'jpg', 'jpeg', 'png'):
            name = f'posters/movie_{self.pk}.{extension}'
            if default_storage.exists(name):
                return default_storage.url(name)
        return ''


class Theatre(models.Model):
    theatre_id = models.AutoField(primary_key=True)
    theatre_name = models.CharField(max_length=150)
    location = models.CharField(max_length=150, blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    total_seats = models.IntegerField()
    contact_number = models.CharField(max_length=15, blank=True, null=True)
    theatre_status = models.CharField(max_length=20, blank=True, null=True, default='Active')
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'theatres'
        ordering = ['theatre_name']

    def __str__(self):
        return self.theatre_name


class Show(models.Model):
    show_id = models.AutoField(primary_key=True)
    movie = models.ForeignKey(Movie, models.PROTECT, db_column='movie_id', related_name='shows')
    theatre = models.ForeignKey(Theatre, models.PROTECT, db_column='theatre_id', related_name='shows')
    show_date = models.DateField()
    show_time = models.TimeField()
    ticket_price = models.DecimalField(max_digits=10, decimal_places=2)
    available_seats = models.IntegerField()
    show_status = models.CharField(max_length=20, blank=True, null=True, default='Scheduled')

    class Meta:
        managed = False
        db_table = 'shows'
        ordering = ['show_date', 'show_time']

    def __str__(self):
        return f'{self.movie} - {self.show_date} {self.show_time}'

    @property
    def remaining_seats(self):
        reserved = getattr(self, 'active_reserved', None)
        if reserved is None:
            reserved = self.seat_reservations.filter(
                booking__booking_status='Confirmed'
            ).count()
        return max(0, min(self.available_seats, self.theatre.total_seats - reserved))


class Booking(models.Model):
    booking_id = models.AutoField(primary_key=True)
    customer_name = models.CharField(max_length=150)
    customer_email = models.CharField(max_length=100)
    customer_phone = models.CharField(max_length=15, blank=True, null=True)
    show = models.ForeignKey(Show, models.PROTECT, db_column='show_id', related_name='bookings')
    booking_date = models.DateTimeField(blank=True, null=True)
    number_of_tickets = models.IntegerField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    booking_status = models.CharField(max_length=30, blank=True, null=True, default='Confirmed')
    payment_status = models.CharField(max_length=30, blank=True, null=True, default='Pending')

    class Meta:
        managed = False
        db_table = 'bookings'
        ordering = ['-booking_date', '-booking_id']

    def __str__(self):
        return f'Booking #{self.booking_id}'


class BookingSeat(models.Model):
    booking_seat_id = models.AutoField(primary_key=True)
    booking = models.ForeignKey(Booking, models.CASCADE, db_column='booking_id', related_name='seats')
    show = models.ForeignKey(Show, models.PROTECT, db_column='show_id', related_name='seat_reservations')
    seat_number = models.CharField(max_length=10)

    class Meta:
        managed = False
        db_table = 'booking_seats'
        ordering = ['seat_number']

    def __str__(self):
        return self.seat_number
