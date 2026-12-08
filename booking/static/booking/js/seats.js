document.addEventListener('DOMContentLoaded', function () {
  const form = document.getElementById('booking-form');
  if (!form) return;

  const hidden = document.getElementById('id_selected_seats');
  const count = document.getElementById('ticket-count');
  const label = document.getElementById('seat-label');
  const total = document.getElementById('booking-total');
  const submit = form.querySelector('.booking-submit');
  const selected = new Set();
  const price = Number(window.cinewaveTicketPrice || 0);

  document.querySelectorAll('.seat[data-seat]').forEach(function (seat) {
    seat.addEventListener('click', function () {
      const number = seat.dataset.seat;
      if (selected.has(number)) {
        selected.delete(number);
        seat.classList.remove('seat-selected');
        seat.setAttribute('aria-pressed', 'false');
      } else {
        selected.add(number);
        seat.classList.add('seat-selected');
        seat.setAttribute('aria-pressed', 'true');
      }

      const seats = Array.from(selected).sort();
      hidden.value = seats.join(',');
      count.textContent = String(seats.length);
      label.textContent = seats.length ? seats.join(', ') : '—';
      total.textContent = (seats.length * price).toFixed(2);
      submit.disabled = seats.length === 0;
    });
  });

  form.addEventListener('submit', function (event) {
    if (selected.size === 0) {
      event.preventDefault();
      return;
    }
    submit.disabled = true;
    submit.textContent = 'Confirming…';
  });
});
