export function canChangeAppointment(appointment, now = Date.now()) {
  return ['booked', 'confirmed'].includes(appointment?.status) &&
    new Date(appointment.appointment_at_utc).getTime() > now;
}

export function clinicDate(value = new Date(), timeZone) {
  const date = value instanceof Date ? value : new Date(value);
  if (Number.isNaN(date.getTime())) return '';
  try {
    const parts = new Intl.DateTimeFormat('en-CA', {
      ...(timeZone ? { timeZone } : {}), year: 'numeric', month: '2-digit', day: '2-digit',
    }).formatToParts(date);
    const part = (type) => parts.find((item) => item.type === type)?.value;
    return `${part('year')}-${part('month')}-${part('day')}`;
  } catch {
    return '';
  }
}
