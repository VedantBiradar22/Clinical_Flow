import { useEffect, useState } from 'react';
import AuthLayout from './AuthLayout.jsx';
import HumanVerification, { verificationHeaders } from './HumanVerification.jsx';
import Button from '../../components/ui/Button.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import { apiRequest, saveAuthSession } from '../../lib/apiClient.js';
import { normalizePhoneNumber } from '../../lib/phone.js';
import { openDemoDashboard } from '../../app/demoNavigation.js';

const emptyForm = {
  name: '', email: '', phone: '', password: '', confirmPassword: '',
  clinicSlug: '', channel: 'email', terms: false,
};

export default function RegisterPage() {
  const [form, setForm] = useState(emptyForm);
  const [clinics, setClinics] = useState([]);
  const [clinicError, setClinicError] = useState('');
  const [clinicLoading, setClinicLoading] = useState(true);
  const [stage, setStage] = useState('register');
  const [code, setCode] = useState('');
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [verificationToken, setVerificationToken] = useState(null);
  const [verificationAttempt, setVerificationAttempt] = useState(0);
  function resetVerification() {
    setVerificationToken(null);
    setVerificationAttempt((value) => value + 1);
  }

  useEffect(() => {
    const controller = new AbortController();
    apiRequest('/auth/clinics', { signal: controller.signal })
      .then((items) => {
        setClinics(items);
        if (items.length === 1) setForm((current) => ({ ...current, clinicSlug: items[0].slug }));
      })
      .catch((error) => {
        if (error.name !== 'AbortError') setClinicError(error.message);
      })
      .finally(() => setClinicLoading(false));
    return () => controller.abort();
  }, []);

  function setValue(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    const nextErrors = {};
    if (!form.name.trim()) nextErrors.name = 'Enter your full name.';
    if (!/^\S+@\S+\.\S+$/.test(form.email.trim())) nextErrors.email = 'Enter a valid email address.';
    const normalizedPhone = normalizePhoneNumber(form.phone);
    if (!normalizedPhone) nextErrors.phone = 'Enter a valid phone number, for example +919876543210 or a 10-digit Indian mobile.';
    if (!form.clinicSlug) nextErrors.clinicSlug = 'Choose your clinic.';
    if (form.password.length < 8) nextErrors.password = 'Use at least 8 characters.';
    if (form.password !== form.confirmPassword) nextErrors.confirmPassword = 'The passwords do not match.';
    if (!form.terms) nextErrors.terms = 'Accept the terms and privacy policy to continue.';
    setErrors(nextErrors);
    setMessage('');
    if (Object.keys(nextErrors).some((key) => nextErrors[key])) return;
    if (verificationToken === null) {
      setErrors({ form: 'Complete human verification first.' });
      return;
    }

    setIsSubmitting(true);
    try {
      const result = await apiRequest('/auth/register', {
        method: 'POST',
        headers: verificationHeaders(verificationToken),
        body: {
          full_name: form.name.trim(),
          email: form.email.trim().toLowerCase(),
          phone_number: normalizedPhone,
          password: form.password,
          role: 'patient',
          clinic_slug: form.clinicSlug,
          verification_channel: form.channel,
        },
      });
      setStage('verify');
      setMessage(result?.message || 'Verification started. Check your selected inbox or phone for a code.');
    } catch (error) {
      setErrors({ form: error.message || 'We could not start registration. Check your details and try again.' });
    } finally {
      setIsSubmitting(false);
      resetVerification();
    }
  }

  async function verifyCode(event) {
    event.preventDefault();
    if (!/^\d{6}$/.test(code)) {
      setErrors({ code: 'Enter the six-digit verification code.' });
      return;
    }
    setIsSubmitting(true);
    setErrors({});
    try {
      const contact = form.channel === 'email' ? form.email.trim().toLowerCase() : normalizePhoneNumber(form.phone);
      const session = await apiRequest('/auth/registration/verify', {
        method: 'POST',
        body: { channel: form.channel, contact, clinic_slug: form.clinicSlug, code },
      });
      saveAuthSession(session);
      openDemoDashboard('patient');
    } catch (error) {
      setErrors({ code: error.message });
    } finally {
      setIsSubmitting(false);
    }
  }

  async function resendCode() {
    if (verificationToken === null) {
      setErrors({ code: 'Complete human verification before requesting another code.' });
      return;
    }
    setIsSubmitting(true);
    setErrors({});
    try {
      const contact = form.channel === 'email' ? form.email.trim().toLowerCase() : normalizePhoneNumber(form.phone);
      const result = await apiRequest('/auth/registration/resend', {
        method: 'POST',
        headers: verificationHeaders(verificationToken),
        body: { channel: form.channel, contact, clinic_slug: form.clinicSlug },
      });
      setMessage(result?.message || 'A new code was sent. Only the newest code works.');
    } catch (error) {
      setErrors({ code: error.message || 'We could not resend the code. Please try again shortly.' });
    } finally {
      setIsSubmitting(false);
      resetVerification();
    }
  }

  return (
    <AuthLayout
      title={stage === 'verify' ? 'Verify your account' : 'Create your account'}
      description={stage === 'verify' ? 'Enter the one-time code sent to your selected contact method.' : 'Join your clinic securely to book and track appointments.'}
      footerNote="Clinic-scoped patient onboarding"
    >
      {stage === 'register' ? (
        <form className="auth-form register-form" onSubmit={handleSubmit} noValidate>
          <p className="inline-notice">Patient accounts can self-register. Doctors and receptionists are invited by a clinic administrator.</p>
          {clinicError && <p className="form-alert" role="alert">Clinic list could not load: {clinicError}</p>}
          <Field id="register-name" label="Full name" autoComplete="name" placeholder="Jordan Alvarez" value={form.name} onChange={(event) => setValue('name', event.target.value)} error={errors.name} />
          <label className="field">
            <span className="field__label">Clinic</span>
            <select className="field__input" value={form.clinicSlug} onChange={(event) => setValue('clinicSlug', event.target.value)} disabled={clinicLoading || clinics.length === 0} aria-invalid={Boolean(errors.clinicSlug)}>
              <option value="">{clinicLoading ? 'Loading clinics…' : 'Choose your clinic'}</option>
              {clinics.map((clinic) => <option value={clinic.slug} key={clinic.slug}>{clinic.name}</option>)}
            </select>
            {errors.clinicSlug && <span className="field__error">{errors.clinicSlug}</span>}
          </label>
          <div className="form-grid form-grid--two">
            <Field id="register-email" label="Email address" type="email" autoComplete="email" placeholder="jordan@example.com" value={form.email} onChange={(event) => setValue('email', event.target.value)} error={errors.email} />
            <Field id="register-phone" label="Phone number" type="tel" autoComplete="tel" placeholder="+919876543210" value={form.phone} onChange={(event) => setValue('phone', event.target.value)} error={errors.phone} />
          </div>
          <p className="inline-notice">We’ll send your verification code by email. SMS verification is temporarily disabled; your phone number is kept as contact information.</p>
          <div className="form-grid form-grid--two">
            <div className="field">
              <label className="field__label" htmlFor="register-password">Password</label>
              <div className="password-field"><Icon name="lock" size={17} /><input id="register-password" className="field__input" name="password" type={showPassword ? 'text' : 'password'} autoComplete="new-password" placeholder="At least 8 characters" value={form.password} onChange={(event) => setValue('password', event.target.value)} aria-invalid={Boolean(errors.password)} /><button type="button" aria-label={showPassword ? 'Hide password' : 'Show password'} onClick={() => setShowPassword((visible) => !visible)}><Icon name="eye" size={17} /></button></div>
              {errors.password && <p className="field__error" role="alert">{errors.password}</p>}
            </div>
            <Field id="register-confirm" label="Confirm password" type="password" autoComplete="new-password" placeholder="Re-enter password" value={form.confirmPassword} onChange={(event) => setValue('confirmPassword', event.target.value)} error={errors.confirmPassword} />
          </div>
          <div>
            <label className="checkbox-line terms-line"><input type="checkbox" checked={form.terms} onChange={(event) => setValue('terms', event.target.checked)} /><span>I agree to the <a href="?screen=landing#terms">Terms of Service</a> and <a href="?screen=landing#privacy">Privacy Policy</a>.</span></label>
            {errors.terms && <p className="field__error" role="alert">{errors.terms}</p>}
          </div>
          <HumanVerification key={`register-${verificationAttempt}`} onToken={setVerificationToken} />
          {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}
          <Button type="submit" className="auth-submit" disabled={isSubmitting || clinicLoading || clinics.length === 0}>{isSubmitting ? 'Sending…' : 'Create Account'}</Button>
          <p className="auth-switch">Already have an account? <a href={`?screen=login${new URLSearchParams(window.location.search).get('next') === 'booking' ? '&next=booking' : ''}`}>Login</a></p>
        </form>
      ) : (
        <form className="auth-form" onSubmit={verifyCode} noValidate>
          <p className="inline-notice">A code was requested for {form.channel === 'email' ? form.email : form.phone}. It expires in 10 minutes.</p>
          {message && <p className="inline-notice" role="status">{message}</p>}
          <Field id="registration-code" label="Six-digit verification code" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code} onChange={(event) => setCode(event.target.value.replace(/\D/g, '').slice(0, 6))} error={errors.code} />
          <Button type="submit" className="auth-submit" disabled={isSubmitting}>{isSubmitting ? 'Verifying…' : 'Verify and Create Account'}</Button>
          <HumanVerification key={`resend-${verificationAttempt}`} onToken={setVerificationToken} />
          <div className="auth-switch"><button className="text-button" type="button" onClick={resendCode} disabled={isSubmitting}>Resend code</button> · <button className="text-button" type="button" onClick={() => { setStage('register'); setMessage(''); setErrors({}); }}>Edit details</button></div>
        </form>
      )}
    </AuthLayout>
  );
}
