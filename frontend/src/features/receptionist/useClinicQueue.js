import { useLiveRevision } from '../../lib/useLiveRevision.js';
import { useCallback, useEffect, useState } from 'react';
import { apiRequest } from '../../lib/apiClient.js';

const statusLabels = {
  booked: 'Booked', confirmed: 'Confirmed', checked_in: 'Checked In', waiting: 'Waiting',
  in_consultation: 'In Consultation', completed: 'Completed', cancelled: 'Cancelled', no_show: 'No Show',
};

function formatTime(value) {
  if (!value) return '—';
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? '—' : new Intl.DateTimeFormat('en-IN', { hour: 'numeric', minute: '2-digit' }).format(date);
}

function mapQueueItem(item) {
  return {
    id: item.appointment_id,
    queue: item.queue_number == null ? item.reference_code : `#Q-${String(item.queue_number).padStart(3, '0')}`,
    name: item.patient_name,
    patientId: item.reference_code,
    doctor: item.doctor_name,
    specialty: item.specialization,
    time: formatTime(item.appointment_at_utc),
    checkIn: formatTime(item.checked_in_at_utc),
    reason: item.reason || '',
    status: statusLabels[item.status] || item.status,
    waiting: item.waiting_minutes == null ? '—' : `${item.waiting_minutes} mins`,
  };
}

export function useClinicQueue({ enabled = true } = {}) {
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);

  const liveRevision = useLiveRevision(enabled);

  const reload = useCallback(() => setRefreshKey((key) => key + 1), []);

  useEffect(() => {
    if (!enabled) {
      setLoading(false);
      return undefined;
    }
    const controller = new AbortController();
    if (liveRevision === 0) setLoading(true);
    setError('');
    apiRequest('/queue', { signal: controller.signal })
      .then((items) => setRows(Array.isArray(items) ? items.map(mapQueueItem) : []))
      .catch((loadError) => {
        if (loadError.name !== 'AbortError') setError(loadError.message || 'We could not load the clinic queue.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [enabled, refreshKey, liveRevision]);

  const updateStatus = useCallback(async (id, status) => {
    setError('');
    setMessage('');
    try {
      await apiRequest(`/queue/${encodeURIComponent(id)}/status`, { method: 'PATCH', body: { status } });
      setMessage('Queue status updated.');
      reload();
    } catch (updateError) {
      setError(updateError.message || 'The queue status could not be updated.');
    }
  }, [reload]);

  return { rows, loading, error, message, setMessage, updateStatus, reload };
}

export { mapQueueItem };
