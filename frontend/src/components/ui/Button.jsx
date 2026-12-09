export default function Button({
  children,
  variant = 'primary',
  size = 'medium',
  href,
  icon,
  className = '',
  type = 'button',
  ...props
}) {
  const classes = `button button--${variant} button--${size} ${className}`.trim();
  const content = <>{icon && <span className="button__icon">{icon}</span>}{children}</>;

  if (href) {
    return <a className={classes} href={href} {...props}>{content}</a>;
  }

  return <button className={classes} type={type} {...props}>{content}</button>;
}
