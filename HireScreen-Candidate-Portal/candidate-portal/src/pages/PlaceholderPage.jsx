import { Link } from 'react-router-dom';

/** Temporary stand-in for screens that are built in later steps. */
export default function PlaceholderPage({ title }) {
  return (
    <div className="bg-surface-container-lowest rounded-lg shadow-sm p-space-xl text-center max-w-md mx-auto">
      <h1 className="font-headline-lg text-headline-lg text-on-surface">{title}</h1>
      <p className="font-body-default text-body-default text-on-surface-variant mt-2">This screen is built in the next step.</p>
      <div className="mt-space-md">
        <Link to="/jobs" className="text-primary font-body-medium text-body-medium hover:underline">
          Back to Open Jobs
        </Link>
      </div>
    </div>
  );
}
