import Icon from './Icon.jsx';

const STYLES = {
  error: { box: 'bg-error-container text-error', text: 'text-error', icon: 'error' },
  info: { box: 'bg-primary-fixed text-on-primary-fixed-variant', text: 'text-on-primary-fixed-variant', icon: 'info' },
  success: { box: 'bg-emerald-50 text-emerald-800 border border-emerald-200', text: 'text-emerald-800', icon: 'check_circle' },
};

export default function Alert({ variant = 'error', onDismiss, children }) {
  const s = STYLES[variant] || STYLES.info;
  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`rounded-lg p-3 flex items-start justify-between gap-3 ${s.box}`}
    >
      <div className="flex items-start gap-2">
        <Icon name={s.icon} className="text-[18px] shrink-0 leading-none mt-0.5" />
        <span className={`font-caption text-caption font-medium ${s.text}`}>{children}</span>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="text-current opacity-70 hover:opacity-100 leading-none"
        >
          <Icon name="close" className="text-[16px]" />
        </button>
      )}
    </div>
  );
}
