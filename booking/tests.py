from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from .models import Show, Theatre
from .services import parse_seat_selection, seat_numbers


class SeatLayoutTests(SimpleTestCase):
    def test_layout_is_stable_and_uses_ten_seats_per_row(self):
        self.assertEqual(seat_numbers(12), [
            'A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8', 'A9', 'A10',
            'B1', 'B2',
        ])
        self.assertEqual(seat_numbers(12), seat_numbers(12))

    def test_layout_supports_rows_after_z(self):
        self.assertEqual(seat_numbers(271)[260], 'AA1')

    def test_selection_rejects_empty_or_duplicate_seats(self):
        with self.assertRaises(ValidationError):
            parse_seat_selection('')
        with self.assertRaises(ValidationError):
            parse_seat_selection('A1,a1')

    def test_selection_normalizes_seat_labels(self):
        self.assertEqual(parse_seat_selection(' a1, B2 '), ['A1', 'B2'])

    def test_remaining_seats_respects_existing_reservations_and_capacity(self):
        theatre = Theatre(theatre_id=1, total_seats=100)
        show = Show(theatre=theatre, available_seats=100)
        show.active_reserved = 2
        self.assertEqual(show.remaining_seats, 98)

        show.available_seats = 40
        self.assertEqual(show.remaining_seats, 40)
