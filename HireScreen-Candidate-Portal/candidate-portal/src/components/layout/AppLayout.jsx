import { Outlet } from 'react-router-dom';
import AppHeader from './AppHeader.jsx';
import AppFooter from './AppFooter.jsx';

/** Header + page area + footer for every signed-in screen. */
export default function AppLayout() {
  return (
    <>
      <AppHeader />
      <main className="w-full pt-14 min-h-[calc(100vh-56px)]">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8">
          <Outlet />
        </div>
      </main>
      <AppFooter />
    </>
  );
}
