const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});
const inrWithPaise = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export function formatConsultationFee(value) {
  if (value == null || value === '') return 'Fee set by clinic';
  const amount = Number(value);
  if (!Number.isFinite(amount)) return 'Fee set by clinic';
  return (Number.isInteger(amount) ? inr : inrWithPaise).format(amount);
}
