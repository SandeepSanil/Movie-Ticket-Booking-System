from collections import Counter
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date

from .forms import MovieForm, PosterUploadForm, ShowForm, TheatreForm
from .models import Booking, BookingSeat, Movie, Show, Theatre


@staff_member_required(login_url='login')
def dashboard(request):
    today = timezone.localdate()
    bookings = Booking.objects.all()
    revenue = bookings.filter(
        booking_status='Confirmed',
        payment_status='Paid',
    ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00')
    context = {
        'movie_count': Movie.objects.count(),
        'theatre_count': Theatre.objects.count(),
        'show_count': Show.objects.count(),
        'booking_count': bookings.count(),
        'tickets_sold': bookings.filter(booking_status='Confirmed').aggregate(
            total=Sum('number_of_tickets')
        )['total'] or 0,
        'revenue': revenue,
        'upcoming_shows': Show.objects.filter(
            show_status='Scheduled', show_date__gte=today
        ).select_related('movie', 'theatre').order_by('show_date', 'show_time')[:5],
        'today_shows': Show.objects.filter(
            show_status='Scheduled', show_date=today
        ).count(),
        'cancelled_bookings': bookings.filter(booking_status='Cancelled').count(),
        'recent_bookings': bookings.select_related('show__movie', 'show__theatre')[:8],
    }
    return render(request, 'booking/admin_dashboard.html', context)


@staff_member_required(login_url='login')
def movie_list(request):
    movies = Movie.objects.all()
    search = request.GET.get('q', '').strip()
    genre = request.GET.get('genre', '').strip()
    language = request.GET.get('language', '').strip()
    status = request.GET.get('status', '').strip()
    if search:
        movies = movies.filter(movie_title__icontains=search)
    if genre:
        movies = movies.filter(genre__iexact=genre)
    if language:
        movies = movies.filter(language__iexact=language)
    if status in ('Active', 'Inactive'):
        movies = movies.filter(movie_status=status)
    return render(request, 'booking/admin_movies.html', {
        'movies': movies,
        'search': search,
        'selected_genre': genre,
        'selected_language': language,
        'selected_status': status,
        'genres': Movie.objects.exclude(genre__isnull=True).exclude(genre='').values_list(
            'genre', flat=True
        ).distinct().order_by('genre'),
        'languages': Movie.objects.exclude(language__isnull=True).exclude(language='').values_list(
            'language', flat=True
        ).distinct().order_by('language'),
    })


@staff_member_required(login_url='login')
def movie_edit(request, movie_id=None):
    movie = get_object_or_404(Movie, pk=movie_id) if movie_id else None
    form = MovieForm(request.POST or None, instance=movie)
    poster_form = PosterUploadForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid() and poster_form.is_valid():
        movie = form.save()
        poster = poster_form.cleaned_data.get('poster')
        if poster:
            for extension in ('webp', 'jpg', 'jpeg', 'png'):
                old_name = f'posters/movie_{movie.pk}.{extension}'
                if default_storage.exists(old_name):
                    default_storage.delete(old_name)
            extension = poster.name.rsplit('.', 1)[-1].lower()
            default_storage.save(f'posters/movie_{movie.pk}.{extension}', poster)
        messages.success(request, 'Movie details saved.')
        return redirect('manage_movies')
    return render(request, 'booking/admin_form.html', {
        'form': form,
        'poster_form': poster_form,
        'title': 'Edit movie' if movie else 'Add a movie',
        'cancel_url': 'manage_movies',
        'submit_label': 'Save movie',
        'movie': movie,
    })


@staff_member_required(login_url='login')
def movie_delete(request, movie_id):
    movie = get_object_or_404(Movie, pk=movie_id)
    if request.method == 'POST':
        if movie.shows.exists():
            messages.error(request, 'This movie has shows and cannot be deleted. Mark it inactive instead.')
        else:
            movie.delete()
            messages.success(request, 'Movie deleted.')
        return redirect('manage_movies')
    return render(request, 'booking/confirm_delete.html', {
        'object': movie,
        'object_type': 'movie',
        'cancel_url': 'manage_movies',
    })


@staff_member_required(login_url='login')
def theatre_list(request):
    theatres = Theatre.objects.annotate(show_count=Count('shows'))
    search = request.GET.get('q', '').strip()
    city = request.GET.get('city', '').strip()
    if search:
        theatres = theatres.filter(theatre_name__icontains=search)
    if city:
        theatres = theatres.filter(city__iexact=city)
    cities = Theatre.objects.exclude(city__isnull=True).exclude(city='').values_list(
        'city', flat=True
    ).distinct().order_by('city')
    return render(request, 'booking/admin_theatres.html', {
        'theatres': theatres,
        'search': search,
        'selected_city': city,
        'cities': cities,
    })


@staff_member_required(login_url='login')
def theatre_edit(request, theatre_id=None):
    theatre = get_object_or_404(Theatre, pk=theatre_id) if theatre_id else None
    form = TheatreForm(request.POST or None, instance=theatre)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Theatre details saved.')
        return redirect('manage_theatres')
    return render(request, 'booking/admin_form.html', {
        'form': form,
        'title': 'Edit theatre' if theatre else 'Add a theatre',
        'cancel_url': 'manage_theatres',
        'submit_label': 'Save theatre',
    })


@staff_member_required(login_url='login')
def theatre_delete(request, theatre_id):
    theatre = get_object_or_404(Theatre, pk=theatre_id)
    if request.method == 'POST':
        if theatre.shows.exists():
            messages.error(request, 'This theatre has scheduled shows and cannot be deleted.')
        else:
            theatre.delete()
            messages.success(request, 'Theatre deleted.')
        return redirect('manage_theatres')
    return render(request, 'booking/confirm_delete.html', {
        'object': theatre,
        'object_type': 'theatre',
        'cancel_url': 'manage_theatres',
    })


@staff_member_required(login_url='login')
def show_list(request):
    shows = Show.objects.select_related('movie', 'theatre').annotate(
        active_reserved=Count(
            'seat_reservations',
            filter=Q(seat_reservations__booking__booking_status='Confirmed'),
        )
    )
    search = request.GET.get('q', '').strip()
    date_filter = request.GET.get('date', '').strip()
    selected_date = parse_date(date_filter) if date_filter else None
    theatre_id = request.GET.get('theatre', '').strip()
    if search:
        shows = shows.filter(
            Q(movie__movie_title__icontains=search)
            | Q(theatre__theatre_name__icontains=search)
        )
    if selected_date:
        shows = shows.filter(show_date=selected_date)
    if theatre_id.isdecimal() and len(theatre_id) <= 9:
        shows = shows.filter(theatre_id=int(theatre_id))
    return render(request, 'booking/admin_shows.html', {
        'shows': shows,
        'search': search,
        'selected_date': date_filter if selected_date else '',
        'selected_theatre': theatre_id,
        'theatres': Theatre.objects.all(),
    })


@staff_member_required(login_url='login')
def show_edit(request, show_id=None):
    show = get_object_or_404(Show, pk=show_id) if show_id else None
    form = ShowForm(request.POST or None, instance=show)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            theatre = Theatre.objects.select_for_update().get(
                pk=form.cleaned_data['theatre'].pk
            )
            duplicate = Show.objects.filter(
                theatre=theatre,
                show_date=form.cleaned_data['show_date'],
                show_time=form.cleaned_data['show_time'],
                show_status='Scheduled',
            )
            if show:
                duplicate = duplicate.exclude(pk=show.pk)
            if duplicate.exists():
                form.add_error('show_time', 'This theatre already has a show at that time.')
                return render(request, 'booking/admin_form.html', {
                    'form': form,
                    'title': 'Edit show' if show else 'Schedule a show',
                    'cancel_url': 'manage_shows',
                    'submit_label': 'Save show',
                })
            form.save()
        messages.success(request, 'Show schedule saved.')
        return redirect('manage_shows')
    return render(request, 'booking/admin_form.html', {
        'form': form,
        'title': 'Edit show' if show else 'Schedule a show',
        'cancel_url': 'manage_shows',
        'submit_label': 'Save show',
    })


@staff_member_required(login_url='login')
def show_cancel(request, show_id):
    if request.method != 'POST':
        raise Http404
    show = get_object_or_404(Show, pk=show_id)
    if show.bookings.filter(booking_status='Confirmed').exists():
        messages.error(request, 'Cancel or resolve confirmed bookings before cancelling this show.')
    else:
        show.show_status = 'Cancelled'
        show.save(update_fields=['show_status'])
        messages.success(request, 'Show cancelled.')
    return redirect('manage_shows')


@staff_member_required(login_url='login')
def booking_list(request):
    bookings = Booking.objects.select_related('show__movie', 'show__theatre')
    search = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    movie_id = request.GET.get('movie', '').strip()
    theatre_id = request.GET.get('theatre', '').strip()
    date_filter = request.GET.get('date', '').strip()
    show_date = parse_date(date_filter) if date_filter else None
    if search:
        search_filter = Q(customer_name__icontains=search) | Q(customer_email__icontains=search)
        if search.isdecimal() and len(search) <= 9:
            search_filter |= Q(booking_id=int(search))
        bookings = bookings.filter(search_filter)
    if status in ('Confirmed', 'Cancelled'):
        bookings = bookings.filter(booking_status=status)
    if movie_id.isdecimal() and len(movie_id) <= 9:
        bookings = bookings.filter(show__movie_id=int(movie_id))
    if theatre_id.isdecimal() and len(theatre_id) <= 9:
        bookings = bookings.filter(show__theatre_id=int(theatre_id))
    if show_date:
        bookings = bookings.filter(show__show_date=show_date)
    return render(request, 'booking/admin_bookings.html', {
        'bookings': bookings,
        'search': search,
        'selected_status': status,
        'selected_movie': movie_id,
        'selected_theatre': theatre_id,
        'selected_date': date_filter if show_date else '',
        'movies': Movie.objects.all(),
        'theatres': Theatre.objects.all(),
    })


@staff_member_required(login_url='login')
def booking_detail(request, booking_id):
    booking = get_object_or_404(
        Booking.objects.select_related('show__movie', 'show__theatre'),
        pk=booking_id,
    )
    return render(request, 'booking/admin_booking_detail.html', {
        'booking': booking,
        'seats': booking.seats.values_list('seat_number', flat=True),
    })


@staff_member_required(login_url='login')
def booking_cancel(request, booking_id):
    if request.method != 'POST':
        raise Http404
    with transaction.atomic():
        booking = get_object_or_404(Booking.objects.select_for_update(), pk=booking_id)
        if booking.booking_status == 'Confirmed':
            show = Show.objects.select_for_update().select_related('theatre').get(pk=booking.show_id)
            count = booking.seats.count()
            booking.seats.all().delete()
            booking.booking_status = 'Cancelled'
            if booking.payment_status == 'Paid':
                booking.payment_status = 'Refunded'
            booking.save(update_fields=['booking_status', 'payment_status'])
            still_reserved = BookingSeat.objects.filter(
                show=show,
                booking__booking_status='Confirmed',
            ).count()
            show.available_seats = min(
                show.available_seats + count,
                max(0, show.theatre.total_seats - still_reserved),
            )
            show.save(update_fields=['available_seats'])
            messages.success(request, f'Booking #{booking.pk} cancelled and its seats released.')
        else:
            messages.info(request, 'This booking was already cancelled; no seats were released.')
    return redirect('manage_booking_detail', booking_id=booking_id)


@staff_member_required(login_url='login')
def booking_mark_paid(request, booking_id):
    if request.method != 'POST':
        raise Http404
    booking = get_object_or_404(Booking, pk=booking_id)
    if booking.booking_status != 'Confirmed':
        messages.error(request, 'Only confirmed bookings can be marked paid.')
    else:
        booking.payment_status = 'Paid'
        booking.save(update_fields=['payment_status'])
        messages.success(request, f'Booking #{booking.pk} marked paid.')
    return redirect('manage_booking_detail', booking_id=booking_id)


@staff_member_required(login_url='login')
def reports(request):
    today = timezone.localdate()
    confirmed = Booking.objects.filter(booking_status='Confirmed')
    month_starts = [today.replace(day=1)]
    for _ in range(5):
        month_starts.append((month_starts[-1] - timedelta(days=1)).replace(day=1))
    month_starts.reverse()
    report_start = timezone.make_aware(
        datetime.combine(month_starts[0], time.min)
    )
    daily_bookings = Counter()
    daily_tickets = Counter()
    monthly_bookings = Counter()
    monthly_tickets = Counter()
    for booking_date, tickets in confirmed.filter(
        booking_date__gte=report_start
    ).values_list('booking_date', 'number_of_tickets').iterator(chunk_size=1000):
        local_date = timezone.localtime(booking_date).date()
        if local_date >= today - timedelta(days=6):
            daily_bookings[local_date] += 1
            daily_tickets[local_date] += tickets
        month = local_date.replace(day=1)
        monthly_bookings[month] += 1
        monthly_tickets[month] += tickets

    popular_movies = Movie.objects.annotate(
        booking_total=Count(
            'shows__bookings',
            filter=Q(shows__bookings__booking_status='Confirmed'),
        )
    ).order_by('-booking_total', 'movie_title')[:5]
    theatre_shows = Theatre.objects.annotate(show_total=Count('shows')).order_by(
        '-show_total', 'theatre_name'
    )
    daily = [
        {
            'day': today - timedelta(days=offset),
            'bookings': daily_bookings[today - timedelta(days=offset)],
            'tickets': daily_tickets[today - timedelta(days=offset)],
        }
        for offset in range(6, -1, -1)
    ]
    monthly = [
        {
            'month': month,
            'bookings': monthly_bookings[month],
            'tickets': monthly_tickets[month],
        }
        for month in reversed(month_starts)
    ]
    return render(request, 'booking/admin_reports.html', {
        'popular_movies': popular_movies,
        'theatre_shows': theatre_shows,
        'daily': daily,
        'monthly': monthly,
        'cancelled_count': Booking.objects.filter(booking_status='Cancelled').count(),
        'paid_revenue': Booking.objects.filter(
            booking_status='Confirmed', payment_status='Paid'
        ).aggregate(total=Sum('total_amount'))['total'] or Decimal('0.00'),
    })
