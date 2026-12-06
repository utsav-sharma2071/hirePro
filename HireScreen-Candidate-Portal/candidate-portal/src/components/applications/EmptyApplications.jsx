import { Link } from 'react-router-dom';
import Icon from '../ui/Icon.jsx';

export default function EmptyApplications() {
  return (
    <div className="mb-8 bg-surface-container-lowest rounded-lg p-8 sm:p-12 text-center shadow-sm">
      <div className="w-12 h-12 rounded-full bg-surface-container-low mx-auto mb-4 flex items-center justify-center text-secondary">
        <Icon name="inbox" className="text-[26px]" />
      </div>
      <h2 className="font-headline-md text-headline-md text-on-surface mb-2">You have not applied to any jobs yet</h2>
      <p className="font-body-default text-body-default text-on-surface-variant max-w-lg mx-auto mb-6">
        When you submit applications for open positions at HireScreen Careers, their live review status will appear here.
      </p>
      <Link
        to="/jobs"
        className="inline-flex items-center gap-2 bg-primary-container text-on-primary px-5 py-2.5 rounded-lg font-body-medium text-body-medium hover:bg-primary transition-colors shadow-sm"
      >
        <Icon name="search" className="text-[18px]" />
        Browse open jobs
      </Link>
    </div>
  );
}
