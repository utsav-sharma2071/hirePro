export default function RadioGroup({ name, label, required = false, options, value, onChange, error = '' }) {
  return (
    <fieldset aria-describedby={error ? `${name}-error` : undefined}>
      <legend className="block font-label-default text-label-default text-on-surface mb-1.5">
        {label} {required && <span className="text-error">*</span>}
      </legend>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 min-h-[38px]">
        {options.map((option, index) => (
          <label
            key={option.value}
            className="inline-flex items-center gap-2 cursor-pointer font-body-default text-body-default text-on-surface"
          >
            <input
              id={`${name}-${index}`}
              type="radio"
              name={name}
              value={option.value}
              checked={value === option.value}
              onChange={onChange}
              className="w-4 h-4 text-primary-container focus:ring-primary-container border-gray-300"
            />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
      {error && (
        <p id={`${name}-error`} className="font-caption text-caption text-error mt-1">
          {error}
        </p>
      )}
    </fieldset>
  );
}
