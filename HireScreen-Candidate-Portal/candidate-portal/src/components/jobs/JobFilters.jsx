import Icon from '../ui/Icon.jsx';

// The dropdown choices and popular tags are passed in (they come from the API: see getJobFilters).
const NO_OPTIONS = { locations: [], experience: [], departments: [], popularTags: [] };

const selectClass =
  'w-full h-[38px] px-3 pr-8 rounded-lg bg-surface-container-lowest font-body-default text-body-default text-on-surface appearance-none focus:outline-none focus:ring-2 focus:ring-primary-container cursor-pointer';

function SelectBox({ wrapperClass, value, onChange, label, allLabel, children }) {
  return (
    <div className={`${wrapperClass} relative`}>
      <select aria-label={label} className={selectClass} value={value} onChange={onChange}>
        <option value="">{allLabel}</option>
        {children}
      </select>
      <Icon
        name="keyboard_arrow_down"
        className="absolute right-2.5 top-1/2 -translate-y-1/2 text-outline pointer-events-none text-[18px]"
      />
    </div>
  );
}

export default function JobFilters({ search, location, experience, department, options = NO_OPTIONS, onSearchChange, onFilterChange, onClear, onTagClick }) {
  const LOCATIONS = options.locations || [];
  const EXPERIENCE = options.experience || [];
  const DEPARTMENTS = options.departments || [];
  const POPULAR_TAGS = options.popularTags || [];
  const showExperience = EXPERIENCE.length > 0;
  return (
    <div className="bg-surface-container-lowest p-4 rounded-lg shadow-sm mb-6 flex flex-col gap-3">
      <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-center">
        <div className="md:col-span-4 relative flex items-center">
          <Icon name="search" className="absolute left-3 text-outline text-[18px] pointer-events-none" />
          <input
            type="text"
            aria-label="Search jobs"
            placeholder="Search by job title, keyword or skill..."
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            className="w-full h-[38px] pl-9 pr-3 rounded-lg bg-surface-container-lowest font-body-default text-body-default text-on-surface placeholder:text-outline focus:outline-none focus:ring-2 focus:ring-primary-container"
          />
        </div>

        <SelectBox
          wrapperClass={showExperience ? 'md:col-span-2' : 'md:col-span-3'}
          label="Filter by location"
          allLabel="All Locations"
          value={location}
          onChange={(e) => onFilterChange('location', e.target.value)}
        >
          {LOCATIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </SelectBox>

        {showExperience && (
          <SelectBox
            wrapperClass="md:col-span-2"
            label="Filter by experience"
            allLabel="All Experience"
            value={experience}
            onChange={(e) => onFilterChange('experience', e.target.value)}
          >
            {EXPERIENCE.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </SelectBox>
        )}

        <SelectBox
          wrapperClass={showExperience ? 'md:col-span-3' : 'md:col-span-4'}
          label="Filter by department"
          allLabel="All Departments"
          value={department}
          onChange={(e) => onFilterChange('department', e.target.value)}
        >
          {DEPARTMENTS.map((d) => (
            <option key={d} value={d}>
              {d}
            </option>
          ))}
        </SelectBox>

        <div className="md:col-span-1 flex items-center md:justify-end">
          <button
            type="button"
            onClick={onClear}
            className="font-label-default text-label-default text-primary-container hover:underline whitespace-nowrap cursor-pointer transition-colors"
          >
            Clear filters
          </button>
        </div>
      </div>

      {POPULAR_TAGS.length > 0 && (
        <div className="flex items-center gap-2 pt-2 text-on-surface-variant font-caption text-caption flex-wrap">
          <span className="text-on-surface-variant">Popular Tags:</span>
          {POPULAR_TAGS.map((tag) => (
            <button
              key={tag}
              type="button"
              onClick={() => onTagClick(tag)}
              className="px-2 py-0.5 rounded-lg bg-surface-container hover:bg-surface-variant text-on-surface transition-colors cursor-pointer"
            >
              {tag}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
