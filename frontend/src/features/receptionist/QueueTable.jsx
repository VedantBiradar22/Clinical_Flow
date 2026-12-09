import StatusBadge from '../../components/ui/StatusBadge.jsx';
import Button from '../../components/ui/Button.jsx';

function actionLabel(status) {
  if (status === 'Booked') return 'Check In';
  if (status === 'Checked In' || status === 'Waiting') return 'Start Consultation';
  if (status === 'In Consultation') return 'Mark Completed';
  return null;
}

export function nextStatus(status) {
  if (status === 'Booked') return 'Checked In';
  if (status === 'Checked In' || status === 'Waiting') return 'In Consultation';
  if (status === 'In Consultation') return 'Completed';
  return status;
}

export default function QueueTable({
  rows,
  onAction,
  doctorColumn = 'Doctor',
  showCheckIn = true,
  showWaiting = false,
}) {
  const columnCount = 6 + Number(showCheckIn) + Number(showWaiting);

  return (
    <div className="table-wrap">
      <table className="data-table">
        <caption className="sr-only">Daily patient queue</caption>
        <thead>
          <tr>
            <th>Queue Number</th>
            <th>Patient Name</th>
            <th>{doctorColumn}</th>
            <th>Appointment Time</th>
            {showCheckIn && <th>Check-in Time</th>}
            <th>Queue Status</th>
            {showWaiting && <th>Waiting Duration</th>}
            <th>Action</th>
          </tr>
        </thead>

        <tbody>
          {rows.length > 0 ? (
            rows.map((row) => {
              const label = actionLabel(row.status);

              return (
                <tr key={row.id}>
                  <td className="table-id">{row.queue}</td>
                  <td>
                    <span className="table-name">
                      <strong>{row.name}</strong>
                      <small>MRN {row.patientId}</small>
                    </span>
                  </td>
                  <td>
                    <span className="table-name">
                      <strong>{row.doctor}</strong>
                      <small>{row.specialty}</small>
                    </span>
                  </td>
                  <td>{row.time}</td>
                  {showCheckIn && <td>{row.checkIn}</td>}
                  <td><StatusBadge status={row.status} /></td>
                  {showWaiting && <td>{row.waiting}</td>}
                  <td>
                    <div className="table-action">
                      {label ? (
                        <Button
                          size="small"
                          variant={row.status === 'Booked' ? 'primary' : 'secondary'}
                          onClick={() => onAction(row.id)}
                        >
                          {label}
                        </Button>
                      ) : (
                        <span className="muted">Visit closed</span>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })
          ) : (
            <tr>
              <td colSpan={columnCount}>
                <div className="empty-state">
                  <strong>No patients match these filters</strong>
                  Adjust your search or status filter.
                </div>
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}