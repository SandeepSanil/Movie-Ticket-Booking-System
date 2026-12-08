from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CustomerBookingForm
from .models import Booking, BookingSeat, Movie, Show
from .services import parse_seat_selection, seat_numbers


def home(request):
    today = timezone.localdate()
    now = timezone.localtime()
    movies = Movie.objects.filter(movie_status='Active')[:6]
    upcoming_shows = (
        Show.objects.filter(
            show_status='Scheduled',
            movie__movie_status='Active',
            theatre__theatre_status='Active',
        )
        .filter(Q(show_date__gt=today) | Q(show_date=today, show_time__gt=now.time()))
        .select_related('movie', 'theatre')
        .order_by('show_date', 'show_time')[:4]
    )
    return render(request, 'booking/home.html', {
        'movies': movies,
        'upcoming_shows': upcoming_shows,
        'featured_movie': movies[0] if movies else None,
    })


def movie_list(request):
    movies = Movie.objects.filter(movie_status='Active')
    search = request.GET.get('q', '').strip()
    genre = request.GET.get('genre', '').strip()
    language = request.GET.get('language', '').strip()
    if search:
        movies = movies.filter(movie_title__icontains=search)
    if genre:
        movies = movies.filter(genre__iexact=genre)
    if language:
        movies = movies.filter(language__iexact=language)

    active_movies = Movie.objects.filter(movie_status='Active')
    genres = active_movies.exclude(genre__isnull=True).exclude(genre='').values_list(
        'genre', flat=True
    ).distinct().order_by('genre')
    languages = active_movies.exclude(language__isnull=True).exclude(language='').values_list(
        'language', flat=True
    ).distinct().order_by('language')
    return render(request, 'booking/movie_list.html', {
        'movies': movies,
        'search': search,
        'selected_genre': genre,
        'selected_language': language,
        'genres': genres,
        'languages': languages,
    })


def movie_detail(request, movie_id):
    movie = get_object_or_404(Movie, pk=movie_id, movie_status='Active')
    now = timezone.localtime()
    shows = (
        Show.objects.filter(
            movie=movie,
            show_status='Scheduled',
            theatre__theatre_status='Active',
        )
        .filter(
            Q(show_date__gt=now.date())
            | Q(show_date=now.date(), show_time__gt=now.time())
        )
        .select_related('theatre')
        .annotate(active_reserved=Count(
            'seat_reservations',
            filter=Q(seat_reservations__booking__booking_status='Confirmed'),
        ))
        .order_by('show_date', 'show_time')
    )
    return render(request, 'booking/movie_detail.html', {'movie': movie, 'shows': shows})


def _show_or_404(show_id):
    now = timezone.localtime()
    show = get_object_or_404(
        Show.objects.select_related('movie', 'theatre')
        .annotate(
            active_reserved=Count(
                'seat_reservations',
                filter=Q(seat_reservations__booking__booking_status='Confirmed'),
            )
        )
        .filter(
            Q(show_date__gt=now.date())
            | Q(show_date=now.date(), show_time__gt=now.time())
        ),
        pk=show_id,
        show_status='Scheduled',
        movie__movie_status='Active',
        theatre__theatre_status='Active',
    )
    return show


def seat_selection(request, show_id):
    show = _show_or_404(show_id)
    booked_seats = set(
        BookingSeat.objects.filter(
            show=show,
            booking__booking_status='Confirmed',
        ).values_list('seat_number', flat=True)
    )
    seats = seat_numbers(show.theatre.total_seats)
    return render(request, 'booking/seat_selection.html', {
        'show': show,
        'seats': seats,
        'booked_seats': booked_seats,
        'rows': [seats[start:start + 10] for start in range(0, len(seats), 10)],
        'booking_form': CustomerBookingForm(),
    })


def create_booking(request, show_id):
    if request.method != 'POST':
        return redirect('seat_selection', show_id=show_id)
    form = CustomerBookingForm(request.POST)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect('seat_selection', show_id=show_id)

    try:
        selected_seats = parse_seat_selection(','.join(form.cleaned_data['selected_seats']))
        with transaction.atomic():
            now = timezone.localtime()
            show = get_object_or_404(
                Show.objects.select_for_update()
                .select_related('movie', 'theatre')
                .filter(
                    Q(show_date__gt=now.date())
                    | Q(show_date=now.date(), show_time__gt=now.time())
                ),
                pk=show_id,
                show_status='Scheduled',
                movie__movie_status='Active',
                theatre__theatre_status='Active',
            )

            valid_seats = set(seat_numbers(show.theatre.total_seats))
            if not set(selected_seats).issubset(valid_seats):
                raise ValidationError('One or more selected seats are not part of this theatre.')
            occupied = set(
                BookingSeat.objects.filter(
                    show=show,
                    booking__booking_status='Confirmed',
                ).values_list('seat_number', flat=True)
            )
            available = max(
                0,
                min(show.available_seats, show.theatre.total_seats - len(occupied)),
            )
            if len(selected_seats) > available:
                raise ValidationError('There are not enough seats remaining for this show.')
            unavailable = occupied.intersection(selected_seats)
            if unavailable:
                raise ValidationError(
                    f'Seat(s) {", ".join(sorted(unavailable))} were just booked. Please choose again.'
                )

            BookingSeat.objects.filter(
                show=show,
                seat_number__in=selected_seats,
                booking__booking_status='Cancelled',
            ).delete()

            booking = Booking.objects.create(
                customer_name=form.cleaned_data['customer_name'],
                customer_email=form.cleaned_data['customer_email'],
                customer_phone=form.cleaned_data['customer_phone'],
                show=show,
                number_of_tickets=len(selected_seats),
                total_amount=show.ticket_price * len(selected_seats),
                booking_status='Confirmed',
                payment_status='Pending',
            )
            BookingSeat.objects.bulk_create([
                BookingSeat(booking=booking, show=show, seat_number=seat)
                for seat in selected_seats
            ])
            show.available_seats = available - len(selected_seats)
            show.save(update_fields=['available_seats'])

        access_ids = request.session.get('booking_access', [])
        access_ids.append(booking.booking_id)
        request.session['booking_access'] = access_ids[-20:]
        return redirect('booking_confirmation', booking_id=booking.booking_id)
    except (ValidationError, IntegrityError) as error:
        message = error.message if isinstance(error, ValidationError) else (
            'A selected seat was booked moments ago. Please refresh and choose again.'
        )
        messages.error(request, message)
        return redirect('seat_selection', show_id=show_id)
    except Http404:
        messages.error(request, 'This show is no longer available for booking.')
        return redirect('movie_list')


def booking_confirmation(request, booking_id):
    if not request.user.is_staff and booking_id not in request.session.get('booking_access', []):
        raise Http404
    booking = get_object_or_404(
        Booking.objects.select_related('show__movie', 'show__theatre'),
        pk=booking_id,
    )
    seats = booking.seats.values_list('seat_number', flat=True)
    return render(request, 'booking/booking_confirmation.html', {
        'booking': booking,
        'seats': seats,
    })
