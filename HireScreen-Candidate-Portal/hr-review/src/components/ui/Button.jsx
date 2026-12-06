import Icon from './Icon.jsx';

const VARIANTS = {
  primary: 'bg-primary-container hover:bg-primary text-on-primary',
  secondary:
    'bg-surface-container-lowest text-on-surface shadow-[inset_0_0_0_1px_#D1D5DB] hover:bg-surface-container-low',
  tonal: 'bg-surface-container-low hover:bg-surface-container-high text-on-surface',
};
const SIZES = {
  md: 'h-[40px] px-4',
  sm: 'h-[38px] px-4',
  header: 'h-9 px-4',
  form: 'h-10 px-6',
};
const RADII = { DEFAULT: 'rounded-DEFAULT', lg: 'rounded-lg' };

export default function Button({
  variant = 'primary',
  size = 'md',
  radius = 'DEFAULT',
  elevated = false,
  loading = false,
  loadingText,
  fullWidth = false,
  iconLeft,
  iconLeftClassName = '',
  iconRight,
  className = '',
  children,
  disabled,
  type = 'button',
  ...rest
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={[
        'font-body-medium text-body-medium inline-flex items-center justify-center',
        'transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-container focus-visible:ring-offset-2',
        'disabled:opacity-70 disabled:cursor-not-allowed cursor-pointer',
        elevated ? 'shadow-sm' : 'shadow-none',
        SIZES[size],
        RADII[radius],
        VARIANTS[variant],
        fullWidth ? 'w-full' : '',
        className,
      ].join(' ')}
      {...rest}
    >
      {iconLeft && !loading && <Icon name={iconLeft} className={`text-[18px] mr-2 ${iconLeftClassName}`} />}
      <span>{loading && loadingText ? loadingText : children}</span>
      {loading ? (
        <Icon name="progress_activity" className="animate-spin text-[18px] ml-2" />
      ) : (
        iconRight && <Icon name={iconRight} className="text-[18px] ml-2" />
      )}
    </button>
  );
}
