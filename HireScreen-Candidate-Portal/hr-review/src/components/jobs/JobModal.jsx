import { useEffect, useRef, useState } from 'react';
import * as hrApi from '../../api/hrApi.js';
import { useHrAuth } from '../../context/HrAuthContext.jsx';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';
import SelectField from '../ui/SelectField.jsx';
import TextField from '../ui/TextField.jsx';

const EMPTY_FORM = {
  title: '',
  department: 'Core Backend Platform',
  location: 'Bengaluru, India (Hybrid)',
  locationShort: 'Bengaluru, India',
  employmentType: 'Full-time',
  experience: '3 - 6 Years',
  openings: 1,
  priority: 'Standard',
  targetCTC: '₹18L - ₹26L',
  noticePeriod: 'Max 30 Days',
  education: "Bachelor's Degree in Computer Science or related field",
  skills: ['React', 'Python', 'SQL'],
  description: '',
  status: 'Open',
};

export default function JobModal({ open, job, statuses, employmentTypes, saving, onClose, onSave }) {
  const { auth } = useHrAuth();
  const [values, setValues] = useState(EMPTY_FORM);
  const [skillDraft, setSkillDraft] = useState('');
  const [jdInfo, setJdInfo] = useState('');
  const [parsingJd, setParsingJd] = useState(false);
  const [error, setError] = useState('');
  const jdInputRef = useRef(null);

  useEffect(() => {
    if (!open) return;
    setError('');
    setSkillDraft('');
    setJdInfo('');
    if (job) {
      setValues({
        title: job.title || '',
        department: job.department || '',
        location: job.location || '',
        locationShort: job.locationShort || '',
        employmentType: job.employmentType || 'Full-time',
        experience: job.experience || '',
        openings: job.openings || 1,
        priority: job.priority || 'Standard',
        targetCTC: job.targetCTC || 'Competitive',
        noticePeriod: job.noticePeriod || 'Max 30 Days',
        education: job.education || '',
        skills: Array.isArray(job.skills) ? job.skills : [],
        description: job.description || '',
        status: job.status || 'Open',
      });
    } else {
      setValues(EMPTY_FORM);
    }
  }, [open, job]);

  useEffect(() => {
    if (!open) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  function update(field, val) {
    setValues((prev) => ({ ...prev, [field]: val }));
    if (error) setError('');
  }

  function addSkill() {
    const clean = skillDraft.trim();
    if (!clean) return;
    const parts = clean
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean);
    setValues((prev) => {
      const existingLower = new Set(prev.skills.map((s) => s.toLowerCase()));
      const additions = parts.filter((p) => !existingLower.has(p.toLowerCase()));
      return { ...prev, skills: [...prev.skills, ...additions].slice(0, 20) };
    });
    setSkillDraft('');
  }

  function removeSkill(skill) {
    setValues((prev) => ({ ...prev, skills: prev.skills.filter((s) => s !== skill) }));
  }

  async function handleJdUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setParsingJd(true);
    setError('');
    setJdInfo('');
    try {
      const parsed = await hrApi.parseJdFile(file, auth);
      setValues((prev) => {
        const mergedSkills = [...prev.skills];
        const seen = new Set(mergedSkills.map((s) => s.toLowerCase()));
        (parsed.skills || []).forEach((s) => {
          if (!seen.has(s.toLowerCase())) {
            seen.add(s.toLowerCase());
            mergedSkills.push(s);
          }
        });
        return {
          ...prev,
          skills: mergedSkills.slice(0, 20),
          experience: parsed.experience || prev.experience,
          description: parsed.description || prev.description,
        };
      });
      setJdInfo(`Parsed ${parsed.fileName}: extracted ${parsed.skills?.length || 0} skills`);
    } catch (err) {
      setError(err.message || 'Could not parse uploaded JD file.');
    } finally {
      setParsingJd(false);
      e.target.value = '';
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    if (!values.title.trim()) {
      setError('Job title is required.');
      return;
    }
    const payload = {
      ...values,
      title: values.title.trim(),
      department: values.department.trim() || 'General',
      location: values.location.trim() || 'Remote',
      locationShort: values.locationShort.trim() || values.location.trim() || 'Remote',
      openings: Math.max(1, parseInt(values.openings, 10) || 1),
    };
    await onSave(payload);
  }

  return (
    <div
      className="fixed inset-0 z-50 bg-on-surface/50 backdrop-blur-[1px] flex items-center justify-center p-4 overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-label={job ? `Edit ${job.id}` : 'Create Job Role & Requisition'}
    >
      <div className="bg-surface-container-lowest rounded-xl shadow-lg border border-[#E2E8F0] w-full max-w-3xl overflow-hidden my-8">
        <div className="px-6 py-4 border-b border-[#E2E8F0] flex items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-headline-md text-headline-md text-on-surface">
                {job ? `Edit Job Role — ${job.id}` : 'Create New Job Role & Requisition'}
              </h2>
              <span className="px-2 py-0.5 rounded-full bg-surface-container text-primary font-badge text-[11px] font-semibold">
                {values.priority}
              </span>
            </div>
            <p className="font-caption text-caption text-on-surface-variant mt-0.5">
              Upload a JD document or configure requirements directly. Required skills drive Match % scoring.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="w-9 h-9 rounded-lg flex items-center justify-center text-on-surface-variant hover:bg-surface-container-low"
          >
            <Icon name="close" className="text-[20px]" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[80vh] overflow-y-auto">
          {/* JD File Upload Parser */}
          <div className="p-3.5 rounded-xl bg-surface-container-low/60 border border-[#E2E8F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <Icon name="upload_file" className="text-[20px] text-primary-container shrink-0" />
              <div>
                <p className="font-label-default text-label-default text-on-surface">Upload JD File (PDF, DOCX, TXT)</p>
                <p className="font-caption text-caption text-on-surface-variant">
                  {jdInfo || 'Auto-extracts skills, experience level, and role description'}
                </p>
              </div>
            </div>
            <div>
              <input
                ref={jdInputRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={handleJdUpload}
                className="hidden"
              />
              <Button
                variant="secondary"
                size="sm"
                radius="lg"
                iconLeft="auto_awesome"
                loading={parsingJd}
                loadingText="Parsing..."
                onClick={() => jdInputRef.current?.click()}
              >
                Upload & Parse JD
              </Button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <TextField
                id="job-title"
                label="Job Title"
                variant="bordered"
                required
                placeholder="e.g. Senior Java & Cloud Engineer"
                value={values.title}
                onChange={(e) => update('title', e.target.value)}
                error={error}
              />
            </div>

            <TextField
              id="job-department"
              label="Department"
              variant="bordered"
              required
              placeholder="e.g. Core Backend Platform"
              value={values.department}
              onChange={(e) => update('department', e.target.value)}
            />

            <SelectField
              id="job-status"
              label="Requisition Status"
              options={statuses}
              value={values.status}
              onChange={(e) => update('status', e.target.value)}
            />

            <TextField
              id="job-location"
              label="Target Location (Display)"
              variant="bordered"
              required
              placeholder="e.g. Bengaluru, India (Hybrid)"
              value={values.location}
              onChange={(e) => update('location', e.target.value)}
            />

            <TextField
              id="job-location-short"
              label="Filter Location (Short)"
              variant="bordered"
              placeholder="e.g. Bengaluru, India"
              value={values.locationShort}
              onChange={(e) => update('locationShort', e.target.value)}
            />

            <TextField
              id="job-experience"
              label="Experience Level"
              variant="bordered"
              required
              placeholder="e.g. 3 - 6 Years"
              value={values.experience}
              onChange={(e) => update('experience', e.target.value)}
            />

            <SelectField
              id="job-type"
              label="Employment Type"
              options={employmentTypes}
              value={values.employmentType}
              onChange={(e) => update('employmentType', e.target.value)}
            />

            <TextField
              id="job-openings"
              label="Number of Openings"
              type="number"
              min="1"
              max="100"
              variant="bordered"
              value={values.openings}
              onChange={(e) => update('openings', e.target.value)}
            />

            <SelectField
              id="job-priority"
              label="Hiring Priority (HR Private)"
              options={['Standard', 'Priority Hiring', 'Critical Priority']}
              value={values.priority}
              onChange={(e) => update('priority', e.target.value)}
            />

            <TextField
              id="job-ctc"
              label="Target CTC Budget (HR Private)"
              variant="bordered"
              placeholder="e.g. ₹18L - ₹26L"
              value={values.targetCTC}
              onChange={(e) => update('targetCTC', e.target.value)}
            />

            <TextField
              id="job-notice"
              label="Notice Period Preference (HR Private)"
              variant="bordered"
              placeholder="e.g. Max 30 Days"
              value={values.noticePeriod}
              onChange={(e) => update('noticePeriod', e.target.value)}
            />

            <div className="sm:col-span-2">
              <TextField
                id="job-education"
                label="Education Qualification"
                variant="bordered"
                placeholder="e.g. Bachelor's Degree in Computer Science"
                value={values.education}
                onChange={(e) => update('education', e.target.value)}
              />
            </div>

            <div className="sm:col-span-2 flex flex-col gap-2">
              <label htmlFor="job-skill-input" className="font-label-default text-label-default text-on-surface">
                Required Technical Skills & Scoring Keywords
              </label>
              <div className="flex gap-2">
                <input
                  id="job-skill-input"
                  type="text"
                  placeholder="Add skill (e.g. Kubernetes, Terraform) and press Add..."
                  value={skillDraft}
                  onChange={(e) => setSkillDraft(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      e.preventDefault();
                      addSkill();
                    }
                  }}
                  className="flex-1 h-[38px] px-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:ring-1 focus:border-primary-container focus:ring-primary-container"
                />
                <Button variant="secondary" size="sm" radius="lg" iconLeft="add" onClick={addSkill}>
                  Add skill
                </Button>
              </div>
              {values.skills.length > 0 && (
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {values.skills.map((skill) => (
                    <span
                      key={skill}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-surface-container text-on-surface font-caption text-caption font-medium"
                    >
                      <span>{skill}</span>
                      <button
                        type="button"
                        onClick={() => removeSkill(skill)}
                        aria-label={`Remove ${skill}`}
                        className="text-secondary hover:text-error leading-none"
                      >
                        <Icon name="close" className="text-[14px]" />
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>

            <div className="sm:col-span-2 flex flex-col gap-1.5">
              <label htmlFor="job-description" className="font-label-default text-label-default text-on-surface">
                Job Description & Deliverables
              </label>
              <textarea
                id="job-description"
                rows={4}
                placeholder="Describe responsibilities, impact, and technical deliverables..."
                value={values.description}
                onChange={(e) => update('description', e.target.value)}
                className="w-full p-3 rounded-lg border border-[#D1D5DB] bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:ring-1 focus:border-primary-container focus:ring-primary-container"
              />
            </div>
          </div>

          <div className="pt-4 border-t border-[#E2E8F0] flex items-center justify-between gap-3">
            <span className="font-caption text-caption text-on-surface-variant">
              {values.status === 'Open'
                ? 'Accepting candidates on Candidate Portal'
                : `Marked ${values.status} — hidden from Candidate Portal`}
            </span>
            <div className="flex items-center gap-2.5">
              <Button variant="secondary" radius="lg" onClick={onClose}>
                Cancel
              </Button>
              <Button type="submit" radius="lg" elevated loading={saving} loadingText="Saving...">
                {job ? 'Save Changes' : 'Create Job Role'}
              </Button>
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
