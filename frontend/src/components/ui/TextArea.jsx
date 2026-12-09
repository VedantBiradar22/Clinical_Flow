export default function TextArea({ label, id, hint, rows = 3, ...props }) {
  return (
    <label className="field" htmlFor={id}>
      <span className="field__label">{label}</span>
      <textarea className="field__input field__textarea" id={id} rows={rows} {...props} />
      {hint && <span className="field__hint">{hint}</span>}
    </label>
  );
}
