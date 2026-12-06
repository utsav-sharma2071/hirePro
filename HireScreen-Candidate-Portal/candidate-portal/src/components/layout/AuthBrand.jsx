/** Text logo shown at the top of the auth cards (replaces the broken prototype image). */
export default function AuthBrand() {
  return (
    <div className="flex flex-col mb-space-lg">
      <span className="font-headline-md text-headline-md text-on-surface tracking-tight leading-none">HireScreen</span>
      <span className="font-caption text-caption text-secondary font-medium tracking-wide uppercase mt-0.5">
        Candidate Careers
      </span>
    </div>
  );
}
