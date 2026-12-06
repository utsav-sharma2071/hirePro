import { forwardRef } from 'react';
import Icon from './Icon.jsx';

/**
 * Three input looks exist in the prototype:
 *  - "outlined": white with 1px grey inner border (sign in)
 *  - "filled":   light blue-grey fill, no border (sign up)
 *  - "bordered": white with a real 1px border and blue focus ring (apply form)
 */
export const inputClasses = (hasError, variant = 'outlined') => {
  if (variant === 'filled') {
    return [
      'w-full h-[38px] px-3 bg-surface-container-low rounded-lg text-body-default font-body-default text-on-surface',
      'focus:outline-none focus:bg-surface transition-all placeholder:text-outline',
      hasError
        ? 'shadow-[inset_0_0_0_1px_#ba1a1a] focus:shadow-[inset_0_0_0_1px_#ba1a1a,0_0_0_2px_rgba(186,26,26,0.2)]'
        : 'focus:shadow-[0_0_0_2px_rgba(29,78,216,0.2)]',
    ].join(' ');
  }
  if (variant === 'bordered') {
    return [
      'w-full h-[38px] px-3 bg-surface-container-lowest border rounded-lg text-on-surface font-body-default text-body-default',
      'focus:outline-none focus:ring-1 transition-colors placeholder:text-outline',
      hasError
        ? 'border-error focus:border-error focus:ring-error'
        : 'border-[#D1D5DB] focus:border-primary-container focus:ring-primary-container',
    ].join(' ');
  }
  return [
    'w-full h-[38px] px-3 font-body-default text-body-default text-on-surface bg-surface-container-lowest rounded-DEFAULT',
    'transition-colors placeholder:text-outline focus:outline-none focus:bg-surface-container-lowest',
    hasError
      ? 'shadow-[inset_0_0_0_1px_#ba1a1a] focus:shadow-[inset_0_0_0_2px_#ba1a1a]'
      : 'shadow-[inset_0_0_0_1px_#D1D5DB] focus:shadow-[inset_0_0_0_2px_#1D4ED8]',
  ].join(' ');
};

export function FieldMessage({ id, error, hint }) {
  if (error) {
    return (
      <p id={`${id}-error`} className="font-caption text-caption text-error">
        {error}
      </p>
    );
  }
  if (hint) {
    return (
      <span id={`${id}-hint`} className="font-caption text-caption text-secondary">
        {hint}
      </span>
    );
  }
  return null;
}

const TextField = forwardRef(function TextField(
  { id, label, required = false, error = '', hint = '', variant = 'outlined', trailingIcon, className = '', ...rest },
  ref
) {
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  const input = (
    <input
      ref={ref}
      id={id}
      aria-invalid={error ? 'true' : undefined}
      aria-describedby={describedBy}
      className={`${inputClasses(Boolean(error), variant)} ${trailingIcon ? 'pr-9' : ''} ${className}`}
      {...rest}
    />
  );
  return (
    <div className={`flex flex-col ${variant === 'bordered' ? 'gap-1.5' : 'gap-1'}`}>
      <label htmlFor={id} className="font-label-default text-label-default text-on-surface">
        {label} {required && <span className="text-error">*</span>}
      </label>
      {trailingIcon ? (
        <div className="relative">
          {input}
          <Icon name={trailingIcon} className="absolute right-2.5 top-2.5 text-[18px] text-secondary pointer-events-none" />
        </div>
      ) : (
        input
      )}
      <FieldMessage id={id} error={error} hint={hint} />
    </div>
  );
});

export default TextField;
