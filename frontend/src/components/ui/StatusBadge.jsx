import Badge from './Badge.jsx';
import { statusTone } from '../../data/statusTone.js';

export default function StatusBadge({ status }) {
  return <Badge tone={statusTone[status] || 'neutral'} dot={['Checked In', 'Waiting', 'In Consultation'].includes(status)}>{status}</Badge>;
}
