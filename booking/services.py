from django.core.exceptions import ValidationError


def seat_numbers(capacity, columns=10):
    seats = []
    for index in range(max(0, capacity)):
        row_index, seat_index = divmod(index, columns)
        row = ''
        row_number = row_index + 1
        while row_number:
            row_number, remainder = divmod(row_number - 1, 26)
            row = chr(65 + remainder) + row
        seats.append(f'{row}{seat_index + 1}')
    return seats


def parse_seat_selection(value):
    if not value:
        raise ValidationError('Select at least one seat to continue.')
    seats = [seat.strip().upper() for seat in value.split(',') if seat.strip()]
    if len(seats) != len(set(seats)):
        raise ValidationError('A seat can only be selected once.')
    return seats
