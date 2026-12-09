export const patient = {
  name: 'Rahul Sharma',
  id: 'CF-4821',
  age: 34,
  gender: 'Male',
  phone: '(555) 892-3410',
  email: 'rahul.sharma@email.example',
  bloodType: 'O+',
  allergies: 'Penicillin',
};

export const doctors = [
  { name: 'Dr. Maya Patel', specialty: 'General Physician', experience: '12 years', fee: '$85', days: 'Mon, Wed, Fri', initials: 'MP' },
  { name: 'Dr. Sarah Chen', specialty: 'Cardiology', experience: '10 years', fee: '$110', days: 'Tue, Thu, Sat', initials: 'SC' },
  { name: 'Dr. David Kim', specialty: 'Dermatology', experience: '8 years', fee: '$95', days: 'Mon, Tue, Thu', initials: 'DK' },
];

export const queuePatients = [
  { id: 'q105', queue: '#Q-105', name: 'Daniela Morales', patientId: 'CF-3910', doctor: 'Dr. Maya Patel', specialty: 'General Physician', time: '11:30 AM', checkIn: '—', reason: 'Persistent cough & mild fever', status: 'Booked', waiting: '—' },
  { id: 'q104', queue: '#Q-104', name: 'Elena Rostova', patientId: 'CF-2841', doctor: 'Dr. Ananya Rao', specialty: 'Cardiologist', time: '11:00 AM', checkIn: '10:48 AM', reason: 'Blood pressure medication review', status: 'Checked In', waiting: '4 mins' },
  { id: 'q103', queue: '#Q-103', name: 'Rahul Sharma', patientId: 'CF-4821', doctor: 'Dr. Sarah Chen', specialty: 'General Medicine', time: '10:45 AM', checkIn: '10:34 AM', reason: 'Cardiology follow-up', status: 'Waiting', waiting: '14 mins' },
  { id: 'q102', queue: '#Q-102', name: 'Marcus Vance', patientId: 'CF-1904', doctor: 'Dr. David Kim', specialty: 'Dermatologist', time: '10:15 AM', checkIn: '10:02 AM', reason: 'Annual physical & lab results', status: 'In Consultation', waiting: '6 mins' },
  { id: 'q101', queue: '#Q-101', name: 'Priya Nair', patientId: 'CF-1120', doctor: 'Dr. Maya Patel', specialty: 'General Physician', time: '09:45 AM', checkIn: '09:32 AM', reason: 'Seasonal sinus congestion', status: 'Completed', waiting: '8 mins' },
];

export const appointments = [
  { id: '#APT-4821', patient: 'Priya Nair', doctor: 'Dr. Vikram Sharma', department: 'Primary Care', datetime: 'Dec 6 · 10:00 AM', status: 'In Consultation' },
  { id: '#APT-4820', patient: 'Rahul Menon', doctor: 'Dr. Meera Iyer', department: 'Cardiology', datetime: 'Dec 6 · 10:15 AM', status: 'Waiting' },
  { id: '#APT-4819', patient: 'Aarav Kulkarni', doctor: 'Dr. Rohan Verma', department: 'Orthopedics', datetime: 'Dec 6 · 09:30 AM', status: 'Completed' },
  { id: '#APT-4818', patient: 'Sneha Deshmukh', doctor: 'Dr. Kavita Rao', department: 'Dermatology', datetime: 'Dec 6 · 11:00 AM', status: 'Confirmed' },
  { id: '#APT-4817', patient: 'Neha Joshi', doctor: 'Dr. Vikram Sharma', department: 'General Medicine', datetime: 'Dec 6 · 09:00 AM', status: 'Cancelled' },
];

