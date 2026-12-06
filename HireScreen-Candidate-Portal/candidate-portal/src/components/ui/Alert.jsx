import Icon from './Icon.jsx';

const STYLES = {
  error: { box: 'bg-error-container text-error', text: 'text-error', icon: 'error' },
  info: { box: 'bg-primary-fixed text-on-primary-fixed-variant', text: 'text-on-primary-fixed-variant', icon: 'info' },
};

export default function Alert({ variant = 'error', children }) {
  const s = STYLES[variant];
  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`rounded-DEFAULT p-space-sm flex items-start gap-space-xs ${s.box}`}
    >
      <Icon name={s.icon} className="text-[18px] shrink-0 leading-none mt-0.5" />
      <span className={`font-caption text-caption font-medium ${s.text}`}>{children}</span>
    </div>
  );
}
