import { forwardRef, useState } from 'react';
import Icon from './Icon.jsx';
import { FieldMessage, inputClasses } from './TextField.jsx';

const PasswordField = forwardRef(function PasswordField(
  { id, label, required = false, error = '', hint = '', variant = 'outlined', labelAction = null, ...rest },
  ref
) {
  const [visible, setVisible] = useState(false);
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;

  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between">
        <label htmlFor={id} className="font-label-default text-label-default text-on-surface">
          {label} {required && <span className="text-error">*</span>}
        </label>
        {labelAction}
      </div>
      <div className="relative flex items-center">
        <input
          ref={ref}
          id={id}
          type={visible ? 'text' : 'password'}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          className={`${inputClasses(Boolean(error), variant)} pr-10`}
          {...rest}
        />
        <button
          type="button"
          aria-label={visible ? 'Hide password' : 'Show password'}
          onClick={() => setVisible((v) => !v)}
          className="absolute right-2.5 text-secondary hover:text-on-surface focus:outline-none flex items-center justify-center p-0.5"
        >
          <Icon name={visible ? 'visibility_off' : 'visibility'} className="text-[18px]" />
        </button>
      </div>
      <FieldMessage id={id} error={error} hint={hint} />
    </div>
  );
});

export default PasswordField;
