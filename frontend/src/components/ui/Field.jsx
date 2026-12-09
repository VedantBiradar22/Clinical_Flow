export default function Field({ label, id, hint, error, ...props }) {
  return (
    <div className="field">
      <label className="field__label" htmlFor={id}>{label}</label>
      <input
        className={`field__input${error ? ' field__input--error' : ''}`}
        id={id}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
        {...props}
      />
      {error && <p className="field__error" id={`${id}-error`}>{error}</p>}
      {!error && hint && <p className="field__hint" id={`${id}-hint`}>{hint}</p>}
    </div>
  );
}
