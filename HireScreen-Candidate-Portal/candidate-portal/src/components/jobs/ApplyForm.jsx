import { useState } from 'react';
import * as api from '../../api/index.js';
import {
  validateCtc,
  validateCurrentLocation,
  validateExperienceYears,
  parseCtcToLpa,
  validateResume,
} from '../../utils/validators.js';
import Alert from '../ui/Alert.jsx';
import Button from '../ui/Button.jsx';
import FileUpload from '../ui/FileUpload.jsx';
import RadioGroup from '../ui/RadioGroup.jsx';
import SelectField from '../ui/SelectField.jsx';
import TextField from '../ui/TextField.jsx';

const NOTICE_OPTIONS = [
  { value: 'Immediate', label: 'Immediate joiner' },
  { value: '15 days', label: '15 days' },
  { value: '30 days', label: '30 days' },
  { value: '60 days', label: '60 days' },
  { value: '90 days', label: '90 days' },
];

const EMPTY = {
  currentLocation: '',
  totalExperience: '',
  currentCtc: '',
  expectedCtc: '',
  noticePeriod: '',
  relocate: '',
  consent: false,
};

export default function ApplyForm({ job, onSubmitted }) {
  const [resume, setResume] = useState(null);
  const [values, setValues] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const asksRelocation = Boolean(job.relocateTo);
  const fieldOrder = ['resume', 'currentLocation', 'totalExperience', 'currentCtc', 'expectedCtc', 'noticePeriod', ...(asksRelocation ? ['relocate'] : []), 'consent'];

  function check(name, v = values, file = resume) {
    switch (name) {
      case 'resume':
        return validateResume(file);
      case 'currentLocation':
        return validateCurrentLocation(v.currentLocation);
      case 'totalExperience':
        return validateExperienceYears(v.totalExperience);
      case 'currentCtc':
        return validateCtc(v.currentCtc, 'Current CTC');
      case 'expectedCtc':
        return validateCtc(v.expectedCtc, 'Expected CTC');
      case 'noticePeriod':
        return v.noticePeriod ? '' : 'Select your notice period.';
      case 'relocate':
        return v.relocate ? '' : `Tell us if you are willing to relocate to ${job.relocateTo}.`;
      case 'consent':
        return v.consent ? '' : 'Please confirm the declaration to submit your application.';
      default:
        return '';
    }
  }

  function focusField(name) {
    const ids = { resume: 'resume-browse', relocate: 'relocate-0' };
    const el = document.getElementById(ids[name] || name);
    el?.focus();
    el?.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }

  function handleChange(e) {
    const { name, type, checked, value } = e.target;
    setValues((v) => ({ ...v, [name]: type === 'checkbox' ? checked : value }));
    if (errors[name]) setErrors((prev) => ({ ...prev, [name]: '' }));
    if (formError) setFormError('');
  }

  function handleBlur(e) {
    const { name } = e.target;
    setErrors((prev) => ({ ...prev, [name]: check(name) }));
  }

  function handleSelectResume(file) {
    const problem = validateResume(file);
    setResume(problem ? null : file);
    setErrors((prev) => ({ ...prev, resume: problem }));
    if (formError) setFormError('');
  }

  function handleRemoveResume() {
    setResume(null);
    setErrors((prev) => ({ ...prev, resume: '' }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setFormError('');

    const next = {};
    fieldOrder.forEach((name) => {
      next[name] = check(name);
    });
    setErrors(next);
    const firstInvalid = fieldOrder.find((name) => next[name]);
    if (firstInvalid) {
      focusField(firstInvalid);
      return;
    }

    setSubmitting(true);
    try {
      const application = await api.applyToJob({
        jobId: job.id,
        resume,
        currentLocation: values.currentLocation.trim(),
        totalExperience: parseFloat(values.totalExperience),
        currentCtcLpa: parseCtcToLpa(values.currentCtc),
        expectedCtcLpa: parseCtcToLpa(values.expectedCtc),
        noticePeriod: values.noticePeriod,
        relocate: asksRelocation ? values.relocate : null,
        consent: values.consent,
      });
      onSubmitted(application);
    } catch (err) {
      setFormError(err.message || 'We could not submit your application. Please try again.');
      setSubmitting(false);
    }
  }

  return (
    <section id="apply-section" className="bg-surface-container-lowest border border-[#E2E8F0] rounded-lg p-4 sm:p-6 shadow-sm">
      <div className="border-b border-[#E2E8F0] pb-4 mb-6">
        <h2 className="font-headline-md text-headline-md text-on-surface">Apply for this position</h2>
        <p className="font-caption text-caption text-on-surface-variant mt-1">
          Please verify your candidate details below. All fields marked with an asterisk (
          <span className="text-error font-semibold">*</span>) are required.
        </p>
      </div>

      <form className="space-y-6" onSubmit={handleSubmit} noValidate>
        <div>
          <label className="block font-label-default text-label-default text-on-surface mb-2">
            Resume / CV <span className="text-error">*</span>{' '}
            <span className="font-normal text-on-surface-variant text-[12px]">(PDF or DOCX up to 5 MB)</span>
          </label>
          <FileUpload file={resume} error={errors.resume} onSelect={handleSelectResume} onRemove={handleRemoveResume} />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-5 pt-2">
          <TextField
            id="currentLocation"
            name="currentLocation"
            variant="bordered"
            label="Current Location"
            required
            trailingIcon="pin_drop"
            autoComplete="address-level2"
            placeholder="e.g. Bengaluru, Karnataka"
            value={values.currentLocation}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.currentLocation}
          />
          <TextField
            id="totalExperience"
            name="totalExperience"
            variant="bordered"
            label="Total Experience (years)"
            required
            inputMode="decimal"
            placeholder="e.g. 4.5"
            value={values.totalExperience}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.totalExperience}
          />
          <TextField
            id="currentCtc"
            name="currentCtc"
            variant="bordered"
            label="Current CTC (₹ LPA)"
            required
            placeholder="e.g. 14,00,000 or 14 LPA"
            value={values.currentCtc}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.currentCtc}
          />
          <TextField
            id="expectedCtc"
            name="expectedCtc"
            variant="bordered"
            label="Expected CTC (₹ LPA)"
            required
            placeholder="e.g. 18,00,000 or 18 LPA"
            value={values.expectedCtc}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.expectedCtc}
          />
          <SelectField
            id="noticePeriod"
            name="noticePeriod"
            label="Notice Period"
            required
            placeholder="Select notice period"
            options={NOTICE_OPTIONS}
            value={values.noticePeriod}
            onChange={handleChange}
            onBlur={handleBlur}
            error={errors.noticePeriod}
          />
          {asksRelocation && (
            <RadioGroup
              name="relocate"
              label={`Willing to relocate to ${job.relocateTo}?`}
              required
              options={[
                { value: 'Yes', label: 'Yes, ready to relocate' },
                { value: 'No', label: `No, ${job.relocateTo} only` },
              ]}
              value={values.relocate}
              onChange={handleChange}
              error={errors.relocate}
            />
          )}
        </div>

        <div className="pt-2 border-t border-[#E2E8F0]">
          <label className="flex items-start gap-3 cursor-pointer">
            <input
              id="consent"
              name="consent"
              type="checkbox"
              checked={values.consent}
              onChange={handleChange}
              aria-invalid={errors.consent ? 'true' : undefined}
              className="w-4 h-4 mt-0.5 rounded border-[#CBD5E1] text-primary-container focus:ring-primary-container shrink-0"
            />
            <span className="font-body-default text-body-default text-on-surface">
              I confirm that the information provided in this application is accurate and complete to the best of my
              knowledge. I authorize HireScreen Technologies to verify employment history, credentials, and references.
            </span>
          </label>
          {errors.consent && <p className="font-caption text-caption text-error mt-1.5 pl-7">{errors.consent}</p>}
        </div>

        {formError && <Alert variant="error">{formError}</Alert>}

        <div className="flex items-center justify-between pt-2 gap-4">
          <p className="font-caption text-caption text-on-surface-variant hidden sm:block">
            Estimated application review time: 2-3 business days
          </p>
          <Button
            type="submit"
            size="form"
            radius="lg"
            elevated
            loading={submitting}
            loadingText="Submitting..."
            iconRight="send"
            className="w-full sm:w-auto"
          >
            Submit Application
          </Button>
        </div>
      </form>
    </section>
  );
}
