import re

from django import forms
from django.core.validators import FileExtensionValidator
from django.db.models import Q
from django.utils import timezone

from .models import Movie, Show, Theatre


class StyledModelForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')


class MovieForm(StyledModelForm):
    movie_status = forms.ChoiceField(
        choices=(('Active', 'Active'), ('Inactive', 'Inactive'))
    )

    class Meta:
        model = Movie
        fields = [
            'movie_title', 'genre', 'language', 'duration_minutes',
            'release_date', 'description', 'rating', 'movie_status',
        ]
        widgets = {
            'release_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 4}),
        }

    def clean_movie_title(self):
        title = self.cleaned_data['movie_title'].strip()
        if not title:
            raise forms.ValidationError('Movie title is required.')
        return title

    def clean_duration_minutes(self):
        duration = self.cleaned_data['duration_minutes']
        if duration <= 0:
            raise forms.ValidationError('Duration must be greater than zero.')
        return duration

    def clean_rating(self):
        rating = self.cleaned_data.get('rating')
        if rating is not None and not 0 <= rating <= 10:
            raise forms.ValidationError('Rating must be between 0 and 10.')
        return rating


class TheatreForm(StyledModelForm):
    theatre_status = forms.ChoiceField(
        choices=(('Active', 'Active'), ('Inactive', 'Inactive'))
    )

    class Meta:
        model = Theatre
        fields = [
            'theatre_name', 'location', 'city', 'total_seats',
            'contact_number', 'theatre_status',
        ]

    def clean_theatre_name(self):
        name = self.cleaned_data['theatre_name'].strip()
        if not name:
            raise forms.ValidationError('Theatre name is required.')
        return name

    def clean_total_seats(self):
        total_seats = self.cleaned_data['total_seats']
        if total_seats < 1:
            raise forms.ValidationError('A theatre must have at least one seat.')
        return total_seats


class ShowForm(StyledModelForm):
    show_status = forms.ChoiceField(
        choices=(('Scheduled', 'Scheduled'), ('Cancelled', 'Cancelled'))
    )

    class Meta:
        model = Show
        fields = [
            'movie', 'theatre', 'show_date', 'show_time',
            'ticket_price', 'available_seats', 'show_status',
        ]
        widgets = {
            'show_date': forms.DateInput(attrs={'type': 'date'}),
            'show_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['movie'].queryset = Movie.objects.filter(movie_status='Active')
        self.fields['theatre'].queryset = Theatre.objects.filter(theatre_status='Active')
        if self.instance.pk:
            self.fields['movie'].queryset = Movie.objects.filter(
                Q(movie_status='Active') | Q(pk=self.instance.movie_id)
            )
            self.fields['theatre'].queryset = Theatre.objects.filter(
                Q(theatre_status='Active') | Q(pk=self.instance.theatre_id)
            )
            reserved = self.instance.seat_reservations.filter(
                booking__booking_status='Confirmed'
            ).count()
            self.initial['available_seats'] = max(
                0,
                min(
                    self.instance.available_seats,
                    self.instance.theatre.total_seats - reserved,
                ),
            )

    def clean(self):
        cleaned = super().clean()
        movie = cleaned.get('movie')
        theatre = cleaned.get('theatre')
        date = cleaned.get('show_date')
        time = cleaned.get('show_time')
        price = cleaned.get('ticket_price')
        seats = cleaned.get('available_seats')

        if price is not None and price <= 0:
            self.add_error('ticket_price', 'Ticket price must be greater than zero.')
        if theatre and seats is not None and not 1 <= seats <= theatre.total_seats:
            self.add_error('available_seats', 'Available seats must fit the theatre capacity.')
        if theatre and seats is not None and self.instance.pk:
            reserved = self.instance.seat_reservations.filter(
                booking__booking_status='Confirmed'
            ).count()
            if seats + reserved > theatre.total_seats:
                self.add_error(
                    'available_seats',
                    'Available seats plus confirmed reservations cannot exceed theatre capacity.',
                )
        if date and date < timezone.localdate():
            self.add_error('show_date', 'Shows cannot be scheduled in the past.')
        if movie and movie.movie_status != 'Active' and (
            not self.instance.pk or self.has_changed('movie') or cleaned.get('show_status') == 'Scheduled'
        ):
            self.add_error('movie', 'Only active movies can be scheduled.')
        if theatre and theatre.theatre_status != 'Active' and (
            not self.instance.pk or self.has_changed('theatre') or cleaned.get('show_status') == 'Scheduled'
        ):
            self.add_error('theatre', 'Only active theatres can be scheduled.')

        if theatre and date and time:
            duplicate = Show.objects.filter(
                theatre=theatre,
                show_date=date,
                show_time=time,
                show_status='Scheduled',
            ).exclude(pk=self.instance.pk)
            if duplicate.exists():
                self.add_error('show_time', 'This theatre already has a show at that time.')

        if (
            self.instance.pk
            and cleaned.get('show_status') == 'Cancelled'
            and self.instance.show_status != 'Cancelled'
            and self.instance.bookings.filter(booking_status='Confirmed').exists()
        ):
            raise forms.ValidationError(
                'Cancel or resolve confirmed bookings before cancelling this show.'
            )

        if self.instance.pk and any(
            self.has_changed(field)
            for field in ('movie', 'theatre', 'show_date', 'show_time')
        ) and self.instance.bookings.filter(booking_status='Confirmed').exists():
            raise forms.ValidationError(
                'A show with confirmed bookings cannot change its movie, theatre or schedule.'
            )
        return cleaned


class CustomerBookingForm(forms.Form):
    customer_name = forms.CharField(
        max_length=150, strip=True, widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    customer_email = forms.EmailField(
        max_length=100, widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    customer_phone = forms.CharField(
        max_length=15,
        required=False,
        strip=True,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    selected_seats = forms.CharField(max_length=3000, widget=forms.HiddenInput)

    def clean_customer_phone(self):
        phone = self.cleaned_data.get('customer_phone', '')
        if phone and not re.fullmatch(r'\+?[0-9][0-9 -]{5,13}[0-9]', phone):
            raise forms.ValidationError('Enter a valid phone number.')
        return phone

    def clean_selected_seats(self):
        value = self.cleaned_data['selected_seats']
        seats = [seat.strip().upper() for seat in value.split(',') if seat.strip()]
        if not seats:
            raise forms.ValidationError('Select at least one seat.')
        if len(seats) != len(set(seats)):
            raise forms.ValidationError('A seat can only be selected once.')
        return seats


class PosterUploadForm(forms.Form):
    poster = forms.FileField(
        required=False,
        validators=[FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp'])],
    )

    def clean_poster(self):
        poster = self.cleaned_data.get('poster')
        if poster and poster.size > 5 * 1024 * 1024:
            raise forms.ValidationError('Poster images must be 5 MB or smaller.')
        if poster:
            extension = poster.name.rsplit('.', 1)[-1].lower()
            signature = poster.read(12)
            poster.seek(0)
            valid = (
                extension in ('jpg', 'jpeg') and signature.startswith(b'\xff\xd8\xff')
            ) or (
                extension == 'png' and signature.startswith(b'\x89PNG\r\n\x1a\n')
            ) or (
                extension == 'webp' and signature[:4] == b'RIFF' and signature[8:12] == b'WEBP'
            )
            if not valid:
                raise forms.ValidationError('The file content does not match a supported image format.')
        return poster
