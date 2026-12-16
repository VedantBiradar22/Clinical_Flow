import '../../styles/doctor.css';
import { useEffect, useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Icon from '../../components/ui/Icon.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import TextArea from '../../components/ui/TextArea.jsx';
import {
  apiRequest,
  getAccessToken,
  getAuthUser,
} from '../../lib/apiClient.js';

const emptyNotes = {
  complaint: '',
  symptoms: '',
  findings: '',
  assessment: '',
  plan: '',
  followUp: '',
};

const emptySummary = {
  complaint: '',
  findings: '',
  assessment: '',
  treatment: '',
  followUp: '',
};

const summaryFields = [
  ['complaint', 'Chief Complaint'],
  ['findings', 'Clinical Findings'],
  ['assessment', 'Assessment'],
  ['treatment', 'Treatment Plan'],
  ['followUp', 'Follow-up Recommendations'],
];

const summaryHeadingToField = {
  'chief complaint': 'complaint',
  'clinical findings': 'findings',
  assessment: 'assessment',
  'treatment plan': 'treatment',
  'follow-up recommendations': 'followUp',
};

const statusLabels = {
  booked: 'Booked',
  confirmed: 'Confirmed',
  checked_in: 'Checked In',
  waiting: 'Waiting',
  in_consultation: 'In Consultation',
  completed: 'Completed',
  cancelled: 'Cancelled',
  no_show: 'No Show',
  draft: 'Draft',
  pending_review: 'Pending Doctor Review',
  approved: 'Approved',
};

function displayStatus(status) {
  return statusLabels[status] || 'Unknown';
}

function formatDateTime(value) {
  if (!value) return 'Not scheduled';

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return 'Not scheduled';

  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date);
}

function notesFromResponse(note) {
  if (!note) return emptyNotes;

  return {
    complaint: note.chief_complaint || '',
    symptoms: note.patient_symptoms || '',
    findings: note.examination_findings || '',
    assessment: note.assessment || '',
    plan: note.treatment_plan || '',
    followUp: note.follow_up_recommendations || '',
  };
}

function parseSummary(text) {
  const result = { ...emptySummary };
  let currentField = '';

  for (const originalLine of (text || '').split(/\r?\n/)) {
    const line = originalLine
      .replace(/\*\*/g, '')
      .replace(/^#+\s*/, '')
      .trim();

    const headingMatch = line.match(
      /^(Chief Complaint|Clinical Findings|Assessment|Treatment Plan|Follow-up Recommendations)\s*:?\s*(.*)$/i,
    );

    if (headingMatch) {
      const heading = headingMatch[1].toLowerCase();
      currentField = summaryHeadingToField[heading] || '';
      const remainder = headingMatch[2].trim();

      if (currentField && remainder) {
        result[currentField] = remainder;
      }
      continue;
    }

    if (currentField && line) {
      result[currentField] = result[currentField]
        ? `${result[currentField]} ${line}`
        : line;
    }
  }

  if (!Object.values(result).some(Boolean) && text?.trim()) {
    result.findings = text.trim();
  }

  return result;
}

function summaryToText(summary) {
  return summaryFields
    .map(([field, label]) => `${label}:\n${summary[field]?.trim() || 'Not documented'}`)
    .join('\n\n');
}

function isNoteNotFound(error) {
  return error.message?.toLowerCase().includes('clinical note was not found');
}

export default function ClinicalNotesPage() {
  const appointmentId = new URLSearchParams(window.location.search).get(
    'appointmentId',
  );

  const [context, setContext] = useState({
    doctorName: getAuthUser()?.full_name || 'Doctor',
    specialization: '',
    appointment: null,
  });
  const [noteId, setNoteId] = useState('');
  const [notes, setNotes] = useState(emptyNotes);
  const [summary, setSummary] = useState(emptySummary);
  const [status, setStatus] = useState('draft');
  const [isEditingSummary, setIsEditingSummary] = useState(false);
  const [isSummaryDirty, setIsSummaryDirty] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isApproving, setIsApproving] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    let active = true;

    async function loadPage() {
      setIsLoading(true);
      setError('');
      setNotice('');

      if (!appointmentId) {
        setIsLoading(false);
        return;
      }

      if (!getAccessToken()) {
        setError('Sign in with your doctor account to view this clinical note.');
        setIsLoading(false);
        return;
      }

      try {
        const dashboard = await apiRequest('/doctor/dashboard');
        const appointment =
          dashboard.queue?.find(
            (row) => row.appointment_id === appointmentId,
          ) || null;

        let note = null;
        try {
          note = await apiRequest(
            `/appointments/${appointmentId}/clinical-note`,
          );
        } catch (requestError) {
          if (!isNoteNotFound(requestError)) throw requestError;
        }

        if (!active) return;

        setContext({
          doctorName:
            dashboard.doctor_name ||
            getAuthUser()?.full_name ||
            'Doctor',
          specialization: dashboard.specialization || '',
          appointment,
        });

        setNoteId(note?.id || '');
        setNotes(notesFromResponse(note));
        setSummary(parseSummary(note?.ai_summary || ''));
        setStatus(note?.status || 'draft');
        setIsSummaryDirty(false);
      } catch (requestError) {
        if (active) {
          setError(
            requestError.message || 'Could not load this clinical note.',
          );
        }
      } finally {
        if (active) setIsLoading(false);
      }
    }

    loadPage();

    return () => {
      active = false;
    };
  }, [appointmentId]);

  function updateNote(field, value) {
    setNotes((current) => ({ ...current, [field]: value }));
    setSummary(emptySummary);
    setStatus('draft');
    setIsSummaryDirty(false);
    setIsEditingSummary(false);
    setNotice('Note changed. Generate a new summary before review.');
    setError('');
  }

  function updateSummary(field, value) {
    setSummary((current) => ({ ...current, [field]: value }));
    setIsSummaryDirty(true);
    setNotice('');
  }

  async function generateSummary() {
    if (!appointmentId) return;

    setIsGenerating(true);
    setError('');
    setNotice('');

    try {
      const result = await apiRequest(
        `/appointments/${appointmentId}/clinical-note/generate-summary`,
        {
          method: 'POST',
          body: {
            chief_complaint: notes.complaint,
            patient_symptoms: notes.symptoms,
            examination_findings: notes.findings,
            assessment: notes.assessment,
            treatment_plan: notes.plan,
            follow_up_recommendations: notes.followUp,
          },
        },
      );

      setNoteId(result.id);
      setNotes(notesFromResponse(result));
      setSummary(parseSummary(result.ai_summary || ''));
      setStatus(result.status);
      setIsSummaryDirty(false);
      setIsEditingSummary(false);
      setNotice('Draft generated. Review it before approval.');
    } catch (requestError) {
      setError(requestError.message || 'Could not generate the summary.');
    } finally {
      setIsGenerating(false);
    }
  }

  async function saveNotes() {
    if (!noteId || status !== 'pending_review') return;

    setIsSaving(true);
    setError('');
    setNotice('');

    try {
      const result = await apiRequest(
        `/clinical-notes/${noteId}/summary`,
        {
          method: 'PUT',
          body: { summary: summaryToText(summary) },
        },
      );

      setNoteId(result.id);
      setSummary(parseSummary(result.ai_summary || ''));
      setStatus(result.status);
      setIsSummaryDirty(false);
      setIsEditingSummary(false);
      setNotice('Your edited draft is saved and still needs doctor approval.');
    } catch (requestError) {
      setError(requestError.message || 'Could not save the edited summary.');
    } finally {
      setIsSaving(false);
    }
  }

  async function approveSummary() {
    if (!noteId || status !== 'pending_review' || isSummaryDirty) return;

    setIsApproving(true);
    setError('');
    setNotice('');

    try {
      const result = await apiRequest(
        `/clinical-notes/${noteId}/approve`,
        { method: 'POST' },
      );

      setNoteId(result.id);
      setSummary(parseSummary(result.ai_summary || ''));
      setStatus(result.status);
      setNotice('Summary approved and saved to the clinical record.');
    } catch (requestError) {
      setError(requestError.message || 'Could not approve the summary.');
    } finally {
      setIsApproving(false);
    }
  }

  const patientName =
    context.appointment?.patient_name || 'Appointment patient';
  const doctorName = context.doctorName;
  const appointmentDate = formatDateTime(
    context.appointment?.appointment_at_utc,
  );
  const patientId = noteId ? 'Record loaded' : 'New clinical note';
  const isApproved = status === 'approved';

  if (!getAccessToken() || getAuthUser()?.role !== 'doctor') {
    return (
      <DashboardLayout
        role="doctor"
        active="clinical-notes"
        userName={doctorName}
        subtitle={context.specialization}
      >
        <Card className="panel">
          <div className="panel__heading">
            <div>
              <h2>Doctor sign-in required</h2>
              <p>
                Sign in with a doctor account before opening or generating a
                clinical note.
              </p>
            </div>
          </div>
          {error && <p className="form-alert" role="alert">{error}</p>}
          <Button href="?screen=login">Return to sign in</Button>
        </Card>
      </DashboardLayout>
    );
  }

  if (!appointmentId) {
    return (
      <DashboardLayout
        role="doctor"
        active="clinical-notes"
        userName={doctorName}
        subtitle={context.specialization}
      >
        <Card className="panel">
          <div className="panel__heading">
            <div>
              <h2>Select an appointment</h2>
              <p>
                Clinical notes are linked to a patient appointment. Open the
                doctor queue and choose a patient to start or continue a note.
              </p>
            </div>
          </div>
          <Button href="?screen=doctor-dashboard#appointments">
            Open today's patient queue
          </Button>
        </Card>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout
      role="doctor"
      active="clinical-notes"
      userName={doctorName}
      subtitle={context.specialization}
    >
      <Card className="clinical-patient-bar">
        <div>
          <small>Patient Name</small>
          <strong>{patientName}</strong>
        </div>
        <div>
          <small>Patient Record</small>
          <strong className="text-primary">{patientId}</strong>
        </div>
        <div>
          <small>Treating Doctor</small>
          <strong>{doctorName}</strong>
        </div>
        <div>
          <small>Appointment Date</small>
          <strong>{appointmentDate}</strong>
        </div>
        <StatusBadge
          status={displayStatus(context.appointment?.status)}
        />
      </Card>

      {isLoading && (
        <p className="inline-notice" role="status">
          Loading clinical note...
        </p>
      )}

      {error && (
        <p className="form-alert" role="alert">
          {error}
        </p>
      )}

      <div className="clinical-workspace">
        <Card className="panel clinical-input-panel">
          <div className="panel__heading">
            <div>
              <h2>Clinical Notes</h2>
              <p>Enter consultation observations to prepare a structured draft.</p>
            </div>
          </div>

          <TextArea
            id="note-complaint"
            label="Chief Complaint"
            rows={2}
            value={notes.complaint}
            onChange={(event) => updateNote('complaint', event.target.value)}
          />

          <TextArea
            id="note-symptoms"
            label="Patient Symptoms"
            rows={3}
            value={notes.symptoms}
            onChange={(event) => updateNote('symptoms', event.target.value)}
          />

          <TextArea
            id="note-findings"
            label="Examination Findings"
            rows={3}
            value={notes.findings}
            onChange={(event) => updateNote('findings', event.target.value)}
          />

          <TextArea
            id="note-assessment"
            label="Doctor's Assessment"
            rows={2}
            value={notes.assessment}
            onChange={(event) => updateNote('assessment', event.target.value)}
          />

          <TextArea
            id="note-plan"
            label="Treatment Plan"
            rows={3}
            value={notes.plan}
            onChange={(event) => updateNote('plan', event.target.value)}
          />

          <TextArea
            id="note-follow-up"
            label="Follow-up Recommendations"
            rows={2}
            value={notes.followUp}
            onChange={(event) => updateNote('followUp', event.target.value)}
          />

          <Button
            onClick={generateSummary}
            disabled={isLoading || isGenerating || !appointmentId}
            icon={<Icon name="sparkle" size={16} />}
          >
            {isGenerating ? 'Generating...' : 'Generate AI Summary'}
          </Button>
        </Card>

        <Card className="panel clinical-summary-panel">
          <div className="panel__heading">
            <div className="clinical-summary-title">
              <span className="feature-card__icon">
                <Icon name="sparkle" size={18} />
              </span>
              <h2>AI Summary</h2>
            </div>

            <Badge
              tone={isApproved ? 'success' : status === 'pending_review' ? 'warning' : 'neutral'}
              dot
            >
              {displayStatus(status)}
            </Badge>
          </div>

          <div className="review-alert" role="note">
            <Icon name="shield" size={18} />
            <span>
              AI-generated content must be reviewed and approved by the treating
              doctor before it is finalized.
            </span>
          </div>

          <div className="summary-sections">
            {summaryFields.map(([field, label]) => (
              <section className="summary-section" key={field}>
                <h3>{label}</h3>

                {isEditingSummary ? (
                  <textarea
                    className="field__input field__textarea"
                    rows={3}
                    aria-label={`Edit ${label}`}
                    value={summary[field]}
                    onChange={(event) =>
                      updateSummary(field, event.target.value)
                    }
                  />
                ) : (
                  <p>{summary[field] || 'Generate a draft to populate this section.'}</p>
                )}
              </section>
            ))}
          </div>

          <div className="summary-actions">
            <Button
              variant="secondary"
              size="small"
              onClick={generateSummary}
              disabled={isLoading || isGenerating || !appointmentId}
              icon={<Icon name="history" size={14} />}
            >
              {isGenerating ? 'Generating...' : 'Regenerate Summary'}
            </Button>

            <Button
              variant="secondary"
              size="small"
              onClick={() => setIsEditingSummary((current) => !current)}
              disabled={status !== 'pending_review' || isSaving || isApproving}
              icon={<Icon name="note" size={14} />}
            >
              {isEditingSummary ? 'Done Editing' : 'Edit Summary'}
            </Button>

            <Button
              variant="secondary"
              size="small"
              onClick={saveNotes}
              disabled={status !== 'pending_review' || isSaving || isApproving}
              icon={<Icon name="clipboard" size={14} />}
            >
              {isSaving
                ? 'Saving...'
                : isApproved
                  ? 'Approved & Saved'
                  : 'Save Notes'}
            </Button>

            <Button
              size="small"
              onClick={approveSummary}
              disabled={
                status !== 'pending_review' ||
                isSummaryDirty ||
                isSaving ||
                isApproving
              }
              icon={<Icon name="check" size={14} />}
            >
              {isApproving ? 'Approving...' : 'Approve Summary'}
            </Button>
          </div>

          {isSummaryDirty && (
            <p className="field__hint">
              Save your edited summary before approving it.
            </p>
          )}

          {notice && (
            <p className="form-alert" role="status" aria-live="polite">
              {notice}
            </p>
          )}
        </Card>
      </div>
    </DashboardLayout>
  );
}
