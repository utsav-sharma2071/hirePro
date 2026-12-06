export default function AppFooter() {
  const noop = (e) => e.preventDefault();
  return (
    <footer className="w-full border-t border-[#E2E8F0] bg-surface-container-lowest py-6">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4 font-caption text-caption text-on-surface-variant">
        <p className="text-center sm:text-left">© 2026 HireScreen Technologies India Pvt. Ltd. All rights reserved.</p>
        <div className="flex items-center gap-6">
          <a href="#" onClick={noop} className="hover:text-on-surface transition-colors">
            Candidate Privacy Policy
          </a>
          <span className="text-[#CBD5E1]">•</span>
          <a href="#" onClick={noop} className="hover:text-on-surface transition-colors">
            Support
          </a>
        </div>
      </div>
    </footer>
  );
}
