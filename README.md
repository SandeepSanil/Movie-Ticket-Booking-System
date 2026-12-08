# Cinewave Movie Ticket Booking

A Django movie discovery and seat-booking site with a staff control room, built around the existing `movie_ticket_booking` MySQL database.

## What is included

- Customer-facing home, movie search and filters, movie details and show schedules.
- Generated, consistent 10-seat theatre rows with live seat selection and a printable booking ticket.
- Transaction-safe reservations and cancellations using the existing seat uniqueness constraint.
- Staff-only dashboard, movie/theatre/show/booking management and reports.
- Movie poster uploads stored under `media/posters/`; no poster column or schema change is needed.
- Django models map to the five existing MySQL tables with `managed = False`.

## Requirements

- Python 3.10+
- MySQL Community Server with the existing `movie_ticket_booking` database
- MySQL account with access to that database

Install dependencies from the project directory:

```powershell
python -m pip install -r requirements.txt
```

Set the connection values in the PowerShell window you will use to run Django. Keep the password in an environment variable; do not put it in source control or paste it into shared logs:

```powershell
$env:DB_NAME = "movie_ticket_booking"
$env:DB_USER = "root"
$env:DB_PASSWORD = "<your local MySQL password>"
$env:DB_HOST = "127.0.0.1"
$env:DB_PORT = "3306"
```

The database settings default to the database name, host, port and `root` username above. `DB_PASSWORD` intentionally has no default.

Apply Django's built-in authentication, admin and session migrations, then create a staff account:

```powershell
python manage.py migrate
python manage.py createsuperuser
```

These migrations add Django's own support tables only. The movie-booking models are unmanaged; Django does not create, drop or alter the existing `movies`, `theatres`, `shows`, `bookings` or `booking_seats` tables.

Start the local development server:

```powershell
python manage.py runserver
```

Open `http://127.0.0.1:8000/`. The public website is at `/`; the staff control room is at `/manage/`. Sign in with the staff account at `/accounts/login/`.

## Configuration and safety

- Set `DJANGO_SECRET_KEY` to a private random value and set `DJANGO_DEBUG=false` before any non-local deployment.
- Configure `DJANGO_ALLOWED_HOSTS` as a comma-separated list when deploying.
- Payments are simulated; no card information is requested or stored.
- Confirmed reservations are cancelled transactionally. Their seats are released once, and paid bookings are marked refunded.
- Existing MySQL tables and their records are preserved. No application migration is provided for those tables.

The existing table definitions were inspected before mapping the Django models. Poster files are associated with their movie ID on disk because the existing schema has no poster field.
