import { forwardRef } from 'react';
import { FieldMessage, inputClasses } from './TextField.jsx';

/** Mobile number with the fixed "+91 (IN)" prefix box, as in the prototype. */
const PhoneField = forwardRef(function PhoneField(
  { id, label, required = false, error = '', hint = '', variant = 'filled', ...rest },
  ref
) {
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="font-label-default text-label-default text-on-surface">
        {label} {required && <span className="text-error">*</span>}
      </label>
      <div className="flex items-center gap-2">
        <div className="h-[38px] px-3 bg-surface-container-high rounded-lg text-body-default font-body-default text-on-surface font-medium flex items-center justify-center select-none shrink-0">
          +91 (IN)
        </div>
        <input
          ref={ref}
          id={id}
          type="tel"
          inputMode="numeric"
          autoComplete="tel-national"
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          className={`${inputClasses(Boolean(error), variant)} flex-1 min-w-0`}
          {...rest}
        />
      </div>
      <FieldMessage id={id} error={error} hint={hint} />
    </div>
  );
});

export default PhoneField;
