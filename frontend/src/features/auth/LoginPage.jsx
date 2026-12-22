import { useState } from 'react';
import AuthLayout from './AuthLayout.jsx';
import HumanVerification, { verificationHeaders } from './HumanVerification.jsx';
import Button from '../../components/ui/Button.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import { openDemoDashboard } from '../../app/demoNavigation.js';
import { apiRequest, saveAuthSession } from '../../lib/apiClient.js';
import { normalizePhoneNumber } from '../../lib/phone.js';


function isValidPhone(value) {
  return Boolean(normalizePhoneNumber(value));
}

function isValidEmail(value) {
  return /^\S+@\S+\.\S+$/.test(value.trim());
}

function maskPhone(value) {
  const digits = value.replace(/\D/g, '');
  return `${'•'.repeat(Math.max(0, digits.length - 4))}${digits.slice(-4)}`;
}

function maskEmail(value) {
  const [name, domain] = value.split('@');
  if (!name || !domain) return value;

  return `${name.slice(0, 1)}${'•'.repeat(
    Math.max(2, name.length - 1)
  )}@${domain}`;
}

function MethodSwitcher({ value, onChange, label, phoneDisabled = false }) {
  return (
    <div className="auth-method-switch" role="group" aria-label={label}>
      <button
        type="button"
        className={
          value === 'phone'
            ? 'auth-method-switch__option is-active'
            : 'auth-method-switch__option'
        }
        aria-pressed={value === 'phone'}
        disabled={phoneDisabled}
        onClick={() => onChange('phone')}
      >
        <Icon name="phone" size={16} />
        Phone
      </button>

      <button
        type="button"
        className={
          value === 'email'
            ? 'auth-method-switch__option is-active'
            : 'auth-method-switch__option'
        }
        aria-pressed={value === 'email'}
        onClick={() => onChange('email')}
      >
        <Icon name="mail" size={16} />
        Email
      </button>
    </div>
  );
}

function IdentifierField({ method, idPrefix, value, error, onChange }) {
  const isPhone = method === 'phone';

  return (
    <Field
      id={`${idPrefix}-${method}`}
      label={isPhone ? 'Phone number' : 'Email address'}
      type={isPhone ? 'tel' : 'email'}
      inputMode={isPhone ? 'tel' : 'email'}
      autoComplete={isPhone ? 'tel' : 'email'}
      maxLength={isPhone ? 20 : undefined}
      placeholder={isPhone ? '+91 98204 51290' : 'name@example.com'}
      value={value}
      error={error}
      onChange={onChange}
    />
  );
}

function PasswordField({
  id,
  label,
  value,
  onChange,
  error,
  visible,
  onToggle,
  autoComplete,
  placeholder,
}) {
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>
        {label}
      </label>

      <div className="password-field">
        <Icon name="lock" size={17} />
        <input
          id={id}
          type={visible ? 'text' : 'password'}
          autoComplete={autoComplete}
          placeholder={placeholder}
          value={value}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={onChange}
        />
        <button
          type="button"
          aria-label={
            visible
              ? `Hide ${label.toLowerCase()}`
              : `Show ${label.toLowerCase()}`
          }
          aria-pressed={visible}
          onClick={onToggle}
        >
          <Icon name="eye" size={17} />
        </button>
      </div>

      {error && (
        <p className="field__error" id={`${id}-error`} role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

export default function LoginPage() {
  const [mode, setMode] = useState('login');

  const [loginMethod, setLoginMethod] = useState('phone');
  const [loginAuthMode, setLoginAuthMode] = useState('password');
  const [recoveryMethod, setRecoveryMethod] = useState('phone');
  const [loginOtpContact, setLoginOtpContact] = useState('');
  const [loginOtpMessage, setLoginOtpMessage] = useState('');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');

  const [password, setPassword] = useState('');
  const [otp, setOtp] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');

  const [showPassword, setShowPassword] = useState(false);
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [remember, setRemember] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [recoveryMessage, setRecoveryMessage] = useState('');
  const [errors, setErrors] = useState({});
  const [verificationToken, setVerificationToken] = useState(null);
  const [verificationAttempt, setVerificationAttempt] = useState(0);
  function resetVerification() {
    setVerificationToken(null);
    setVerificationAttempt((value) => value + 1);
  }

  const headings = {
    login: 'Welcome back',
    'login-otp': 'Sign in with a code',
    request: 'Reset your password',
    verify: 'Verify your contact',
    reset: 'Choose a new password',
    success: 'Password reset complete',
  };

  const descriptions = {
    login:
      'Sign in to manage clinic appointments, live patient queues, and clinical note summaries.',
    'login-otp': 'Enter the six-digit code sent to your verified email address.',
    request:
      'Request a password reset code at your verified email address.',
    verify:
      'Enter the verification code to continue resetting your password.',
    reset: 'Choose a new password for your account.',
    success: 'Your password has been changed. You can now sign in with it.',
  };

  const recoveryStep = {
    request: 1,
    verify: 2,
    reset: 3,
  }[mode];

  function getIdentifier(method) {
    return method === 'phone' ? phone : email;
  }

  function updateIdentifier(method, value) {
    if (method === 'phone') {
      setPhone(value);
    } else {
      setEmail(value);
    }
  }

  function validateIdentifier(method, value) {
    if (method === 'phone') {
      return isValidPhone(value)
        ? ''
        : 'Enter a phone number in international format, such as +919515336075.';
    }

    return isValidEmail(value) ? '' : 'Enter a valid email address.';
  }

  function startRecovery() {
    setRecoveryMethod('email');
    setMode('request');
    setErrors({});
    setOtp('');
    setRecoveryMessage('');
  }

  async function handleSendLoginCode(event) {
    event.preventDefault();
    if (verificationToken === null) {
      setErrors({ form: 'Complete human verification first.' });
      return;
    }
    const identifier = getIdentifier(loginMethod).trim();
    const identifierError = validateIdentifier(loginMethod, identifier);
    if (identifierError) {
      setErrors({ loginIdentifier: identifierError });
      return;
    }

    const contact = loginMethod === 'phone'
      ? normalizePhoneNumber(identifier)
      : identifier.toLowerCase();
    setErrors({});
    setIsSubmitting(true);
    try {
      const result = await apiRequest('/auth/login/otp/request', {
        method: 'POST',
        headers: verificationHeaders(verificationToken),
        body: { channel: loginMethod, contact },
      });
      setLoginOtpContact(contact);
      setLoginOtpMessage(result?.message || 'If a verified account matches, a code will be sent.');
      setMode('login-otp');
    } catch (error) {
      setErrors({ form: error.message || 'Could not request a sign-in code. Try again shortly.' });
    } finally {
      setIsSubmitting(false);
      resetVerification();
    }
  }

  async function handleVerifyLoginCode(event) {
    event.preventDefault();
    if (!/^\d{6}$/.test(otp)) {
      setErrors({ otp: 'Enter the six-digit code you received.' });
      return;
    }
    setErrors({});
    setIsSubmitting(true);
    try {
      const result = await apiRequest('/auth/login/otp/verify', {
        method: 'POST',
        body: { channel: loginMethod, contact: loginOtpContact, code: otp },
      });
      saveAuthSession(result);
      openDemoDashboard(result.user.role);
    } catch (error) {
      setErrors({ otp: error.message || 'The code could not be verified. Request a new one and retry.' });
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleLogin(event) {
    event.preventDefault();

    const nextErrors = {};
    const identifier = getIdentifier(loginMethod).trim();
    const identifierError = validateIdentifier(loginMethod, identifier);

    if (identifierError) {
      nextErrors.loginIdentifier = identifierError;
    }

    if (!password) {
      nextErrors.password = 'Enter your password.';
    }

    setErrors(nextErrors);

    if (Object.keys(nextErrors).length > 0) return;

    setIsSubmitting(true);

    try {
      const normalizedIdentifier =
        loginMethod === 'phone'
          ? normalizePhoneNumber(identifier)
          : identifier.toLowerCase();

      const loginResponse = await apiRequest('/auth/login', {
        method: 'POST',
        body: {
          identifier: normalizedIdentifier,
          password,
        },
      });

      saveAuthSession(loginResponse);
      openDemoDashboard(loginResponse.user.role);
    } catch (error) {
      setErrors((current) => ({
        ...current,
        form: error.message || 'Unable to sign in. Please try again.',
      }));
    } finally {
      setIsSubmitting(false);
    }
  }

  async function handleSendCode(event) {
    event.preventDefault();
    if (verificationToken === null) {
      setErrors({ form: 'Complete human verification first.' });
      return;
    }

    const identifier = getIdentifier(recoveryMethod).trim();
    const identifierError = validateIdentifier(recoveryMethod, identifier);

    if (identifierError) {
      setErrors({ recoveryIdentifier: identifierError });
      return;
    }

    const contact = recoveryMethod === 'phone'
      ? identifier.replace(/[\s().-]/g, '')
      : identifier.toLowerCase();

    setErrors({});
    setIsSubmitting(true);

    try {
      await apiRequest('/auth/password-reset/request', {
        method: 'POST',
        headers: verificationHeaders(verificationToken),
        body: { channel: recoveryMethod, contact },
      });
      setRecoveryMessage(
        'If a verified account matches those details, a code will be sent. Check your inbox or messages, including spam.',
      );
      setMode('verify');
    } catch (error) {
      setErrors({ form: error.message || 'Could not request a reset code. Please try again.' });
    } finally {
      setIsSubmitting(false);
      resetVerification();
    }
  }

  function handleVerifyCode(event) {
    event.preventDefault();

    if (!/^\d{6}$/.test(otp)) {
      setErrors({ otp: 'Enter the 6-digit code you received.' });
      return;
    }

    // The API validates the OTP and changes the password in one atomic request.
    // This step only confirms the code is present; it never trusts it locally.
    setErrors({});
    setMode('reset');
  }

  async function handleResetPassword(event) {
    event.preventDefault();

    const nextErrors = {};

    if (newPassword.length < 8) {
      nextErrors.newPassword = 'Use at least 8 characters.';
    }

    if (confirmPassword !== newPassword) {
      nextErrors.confirmPassword = 'The passwords do not match.';
    }

    setErrors(nextErrors);

    if (Object.keys(nextErrors).length > 0) return;

    const identifier = getIdentifier(recoveryMethod).trim();
    const contact = recoveryMethod === 'phone'
      ? identifier.replace(/[\s().-]/g, '')
      : identifier.toLowerCase();

    setIsSubmitting(true);
    try {
      const result = await apiRequest('/auth/password-reset/complete', {
        method: 'POST',
        body: {
          channel: recoveryMethod,
          contact,
          code: otp,
          new_password: newPassword,
        },
      });
      setRecoveryMessage(result.message || 'Your password has been reset. You can now sign in.');
      setMode('success');
      setOtp('');
      setNewPassword('');
      setConfirmPassword('');
    } catch (error) {
      setErrors({ form: error.message || 'Could not reset the password. Request a new code and try again.' });
    } finally {
      setIsSubmitting(false);
    }
  }

  function returnToLogin() {
    setMode('login');
    setErrors({});
    setOtp('');
    setPassword('');
    setNewPassword('');
    setConfirmPassword('');
    setRecoveryMessage('');
  }

  const recoveryDestination =
    recoveryMethod === 'phone'
      ? maskPhone(getIdentifier(recoveryMethod))
      : maskEmail(getIdentifier(recoveryMethod));

  return (
    <AuthLayout
      title={headings[mode]}
      description={descriptions[mode]}
      footerNote="Secure clinic access"
    >
      {mode === 'login' && (
        <form className="auth-form" onSubmit={loginAuthMode === 'password' ? handleLogin : handleSendLoginCode} noValidate>
          <MethodSwitcher
            value={loginMethod}
            label="Choose phone or email sign-in"
            onChange={(method) => {
              setLoginMethod(method);
              setErrors({});
            }}
          phoneDisabled={loginAuthMode === 'otp'}
          />

          <IdentifierField
            method={loginMethod}
            idPrefix="login"
            value={getIdentifier(loginMethod)}
            error={errors.loginIdentifier}
            onChange={(event) => {
              updateIdentifier(loginMethod, event.target.value);
              setErrors((current) => ({
                ...current,
                loginIdentifier: '',
              }));
            }}
          />

          <div className="auth-method-switch" role="group" aria-label="Choose sign-in method">
            <button type="button" className={loginAuthMode === 'password' ? 'auth-method-switch__option is-active' : 'auth-method-switch__option'} aria-pressed={loginAuthMode === 'password'} onClick={() => { setLoginAuthMode('password'); setErrors({}); }}>Password</button>
            <button type="button" className={loginAuthMode === 'otp' ? 'auth-method-switch__option is-active' : 'auth-method-switch__option'} aria-pressed={loginAuthMode === 'otp'} onClick={() => { setLoginAuthMode('otp'); setLoginMethod('email'); setErrors({}); }}>One-time code</button>
          </div>

          {loginAuthMode === 'password' ? <>
          <PasswordField
            id="login-password"
            label="Password"
            autoComplete="current-password"
            placeholder="Enter your password"
            value={password}
            error={errors.password}
            visible={showPassword}
            onToggle={() => setShowPassword((current) => !current)}
            onChange={(event) => {
              setPassword(event.target.value);
              setErrors((current) => ({
                ...current,
                password: '',
              }));
            }}
          />

          <div className="auth-options">
            <label className="checkbox-line">
              <input
                type="checkbox"
                checked={remember}
                onChange={(event) => setRemember(event.target.checked)}
              />
              Remember me
            </label>

            <button
              type="button"
              className="text-button"
              onClick={startRecovery}
            >
              Forgot password?
            </button>
          </div>
          </> : (
            <p className="inline-notice">A code can be sent to a verified {loginMethod === 'phone' ? 'phone number' : 'email address'}. If you have not verified it, sign in with your password first.</p>
          )}

          {loginAuthMode === 'otp' && <HumanVerification key={`login-${verificationAttempt}`} onToken={setVerificationToken} />}
          {new URLSearchParams(window.location.search).get('passwordChanged') === '1' && (
            <p className="auth-recovery-note" role="status">Password updated. Sign in again to continue.</p>
          )}
          {errors.form && (
            <p className="form-alert" role="alert">
              {errors.form}
            </p>
          )}

          {loginAuthMode === 'password' ? (
            <Button type="submit" className="auth-submit" disabled={isSubmitting}>
              {isSubmitting ? 'Signing in…' : 'Login'}
            </Button>
          ) : (
            <Button type="submit" className="auth-submit" disabled={isSubmitting}>
              {isSubmitting ? 'Sending code…' : 'Send sign-in code'}
            </Button>
          )}

          <p className="auth-switch">
            New to ClinicFlow?{' '}
            <a href={`?screen=register${new URLSearchParams(window.location.search).get('next') === 'booking' ? '&next=booking' : ''}`}>Register account</a>
          </p>
        </form>
      )}

      {mode === 'login-otp' && (
        <form className="auth-form" onSubmit={handleVerifyLoginCode} noValidate>
          <div className="auth-recovery-note" role="status">
            <strong>Check your {loginMethod === 'phone' ? 'text messages' : 'email'}.</strong>
            <span>{loginOtpMessage}</span>
          </div>
          <p className="auth-recovery-destination">
            Code destination: {loginMethod === 'phone' ? maskPhone(loginOtpContact) : maskEmail(loginOtpContact)}. Codes expire in 10 minutes.
          </p>
          <Field
            id="login-otp-code"
            label="6-digit sign-in code"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            placeholder="Enter the code you received"
            value={otp}
            error={errors.otp}
            onChange={(event) => { setOtp(event.target.value.replace(/\D/g, '').slice(0, 6)); setErrors({}); }}
          />
          {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}
          <Button type="submit" className="auth-submit" disabled={isSubmitting}>
            {isSubmitting ? 'Verifying…' : 'Verify and sign in'}
          </Button>
          <button type="button" className="auth-recovery-back" disabled={isSubmitting} onClick={() => { setMode('login'); setOtp(''); setErrors({}); }}>
            <Icon name="arrowLeft" size={16} />
            <span>Back to login</span>
          </button>
        </form>
      )}

      {recoveryStep && (
        <>
          <div
            className="auth-flow-progress"
            aria-label={`Password recovery step ${recoveryStep} of 3`}
          >
            <div className="auth-flow-progress__labels">
              <span>Contact</span>
              <span>Verify</span>
              <span>New password</span>
            </div>

            <div className="auth-flow-progress__bars" aria-hidden="true">
              {[1, 2, 3].map((step) => (
                <span
                  key={step}
                  className={
                    step <= recoveryStep
                      ? 'auth-flow-progress__bar auth-flow-progress__bar--active'
                      : 'auth-flow-progress__bar'
                  }
                />
              ))}
            </div>
          </div>

          {mode === 'request' && (
            <form className="auth-form" onSubmit={handleSendCode} noValidate>
              <p className="inline-notice">SMS password reset is temporarily disabled. Use your verified email address.</p>
              <MethodSwitcher
                value={recoveryMethod}
                label="Choose phone or email for password reset"
                phoneDisabled
                onChange={(method) => {
                  setRecoveryMethod(method);
                  setErrors({});
                }}
              />

              <IdentifierField
                method={recoveryMethod}
                idPrefix="recovery"
                value={getIdentifier(recoveryMethod)}
                error={errors.recoveryIdentifier}
                onChange={(event) => {
                  updateIdentifier(recoveryMethod, event.target.value);
                  setErrors((current) => ({
                    ...current,
                    recoveryIdentifier: '',
                  }));
                }}
              />

              <HumanVerification key={`reset-${verificationAttempt}`} onToken={setVerificationToken} />
              {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}
              <Button type="submit" className="auth-submit" disabled={isSubmitting}>
                {isSubmitting ? 'Sending code…' : 'Send verification code'}
              </Button>

              <button
                type="button"
                className="auth-recovery-back"
                onClick={returnToLogin}
              >
                <Icon name="arrowLeft" size={16} />
                <span>Back to login</span>
              </button>
            </form>
          )}

          {mode === 'verify' && (
            <form className="auth-form" onSubmit={handleVerifyCode} noValidate>
              <div className="auth-recovery-note" role="status">
                <strong>Check your {recoveryMethod === 'phone' ? 'text messages' : 'email'}.</strong>
                <span>{recoveryMessage}</span>
              </div>

              <p className="auth-recovery-destination">
                Code destination: {recoveryDestination}. The server checks the code when you save your new password.
              </p>

              {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}

              <Field
                id="recovery-otp"
                label="6-digit verification code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                placeholder="Enter the code from your message"
                value={otp}
                error={errors.otp}
                onChange={(event) => {
                  setOtp(event.target.value.replace(/\D/g, '').slice(0, 6));
                  setErrors((current) => ({
                    ...current,
                    otp: '',
                  }));
                }}
              />

              <Button type="submit" className="auth-submit">
                Continue
              </Button>

              <button
                type="button"
                className="auth-recovery-back"
                onClick={() => {
                  setMode('request');
                  setErrors({});
                }}
              >
                <Icon name="arrowLeft" size={16} />
                <span>Change phone or email</span>
              </button>
            </form>
          )}

          {mode === 'reset' && (
            <form
              className="auth-form"
              onSubmit={handleResetPassword}
              noValidate
            >
              {errors.form && <p className="form-alert" role="alert">{errors.form}</p>}
              <PasswordField
                id="new-password"
                label="New password"
                autoComplete="new-password"
                placeholder="At least 8 characters"
                value={newPassword}
                error={errors.newPassword}
                visible={showNewPassword}
                onToggle={() => setShowNewPassword((current) => !current)}
                onChange={(event) => {
                  setNewPassword(event.target.value);
                  setErrors((current) => ({
                    ...current,
                    newPassword: '',
                  }));
                }}
              />

              <PasswordField
                id="confirm-password"
                label="Confirm new password"
                autoComplete="new-password"
                placeholder="Re-enter your password"
                value={confirmPassword}
                error={errors.confirmPassword}
                visible={showConfirmPassword}
                onToggle={() => setShowConfirmPassword((current) => !current)}
                onChange={(event) => {
                  setConfirmPassword(event.target.value);
                  setErrors((current) => ({
                    ...current,
                    confirmPassword: '',
                  }));
                }}
              />

              <Button type="submit" className="auth-submit" disabled={isSubmitting}>
                {isSubmitting ? 'Saving password…' : 'Save new password'}
              </Button>

              <button
                type="button"
                className="auth-recovery-back"
                onClick={() => {
                  setMode('verify');
                  setErrors({});
                }}
              >
                <Icon name="arrowLeft" size={16} />
                <span>Back to verification</span>
              </button>
            </form>
          )}
        </>
      )}

      {mode === 'success' && (
        <div className="auth-success">
          <span className="auth-success__icon">
            <Icon name="check" size={28} />
          </span>
          <p>{recoveryMessage || 'Your password has been reset. You can now sign in.'}</p>
          <Button onClick={returnToLogin} className="auth-submit">
            Back to login
          </Button>
        </div>
      )}
    </AuthLayout>
  );
}
