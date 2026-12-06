import { forwardRef } from 'react';
import Icon from './Icon.jsx';
import { FieldMessage, inputClasses } from './TextField.jsx';

const SelectField = forwardRef(function SelectField(
  { id, label, required = false, error = '', hint = '', placeholder = 'Select', options = [], value, ...rest },
  ref
) {
  const describedBy = error ? `${id}-error` : hint ? `${id}-hint` : undefined;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="font-label-default text-label-default text-on-surface">
        {label} {required && <span className="text-error">*</span>}
      </label>
      <div className="relative">
        <select
          ref={ref}
          id={id}
          value={value}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          className={`${inputClasses(Boolean(error), 'bordered')} pl-3 pr-8 appearance-none cursor-pointer ${value ? '' : 'text-outline'}`}
          {...rest}
        >
          <option value="">{placeholder}</option>
          {options.map((o) => (
            <option key={o.value} value={o.value} className="text-on-surface">
              {o.label}
            </option>
          ))}
        </select>
        <Icon name="expand_more" className="absolute right-2.5 top-2.5 text-[18px] text-secondary pointer-events-none" />
      </div>
      <FieldMessage id={id} error={error} hint={hint} />
    </div>
  );
});

export default SelectField;
