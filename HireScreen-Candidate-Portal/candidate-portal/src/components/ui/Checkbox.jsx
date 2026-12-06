import { forwardRef } from 'react';

const Checkbox = forwardRef(function Checkbox({ id, error = '', children, ...rest }, ref) {
  return (
    <div className="pt-1">
      <label className="flex items-start gap-2.5 cursor-pointer select-none">
        <input
          ref={ref}
          id={id}
          type="checkbox"
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          className="mt-1 w-4 h-4 rounded text-primary focus:ring-0 cursor-pointer accent-primary-container shrink-0"
          {...rest}
        />
        <span className="text-caption font-caption text-on-surface-variant leading-relaxed">{children}</span>
      </label>
      {error && (
        <p id={`${id}-error`} className="font-caption text-caption text-error mt-1 pl-[26px]">
          {error}
        </p>
      )}
    </div>
  );
});

export default Checkbox;
