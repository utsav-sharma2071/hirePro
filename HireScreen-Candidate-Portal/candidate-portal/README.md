# HireScreen Candidate Portal (phase 1: front end, mock data)

    npm install
    npm run dev

Mock accounts (src/mocks/users.js):
- rahul.verma@gmail.com / Password1  (verified)
- priya.nair@example.com / Password1 (unverified -> goes to "Verify your email")
- error@example.com (any password)   (simulates a server failure)

Sign-up flow (mock): create an account, then open the browser console (F12). The
"verification email" link is printed there as: [mock] Verification link for ... : http://localhost:5173/verify-email/confirm?token=...
Open that link to verify, then sign in.

Screens only import from src/api/index.js. To connect the real Candidate Gateway,
set VITE_USE_MOCK=false and complete src/api/client.js.

Open Jobs (mock): 24 jobs, 9 per page. Filters and page number are kept in the URL.
Type __error in the search box to see the error state.

Job Details + Apply (mock): the resume must be PDF or DOCX, up to 5 MB.
Put the word "error" in the resume file name (e.g. error_cv.pdf) to see the failed-submission message.
Applying adds the job to your applications (shown as "Applied" on Open Jobs). Data resets when the tab is closed.

My Applications (mock): shows 4 sample applications plus any you submit.
To see the empty state, open the browser console (F12) and run:
    sessionStorage.setItem('hirescreen.mock.applications','[]'); location.reload()
To go back to the sample data:
    sessionStorage.removeItem('hirescreen.mock.applications'); location.reload()

Connecting the Python backend (candidate-backend): start it (port 8001), then in .env set all of
    VITE_USE_MOCK_AUTH=false
    VITE_USE_MOCK_JOBS=false
    VITE_USE_MOCK_APPLICATIONS=false
    VITE_API_BASE_URL=http://localhost:8001
and restart npm run dev (Vite only reads .env when it starts). Open the portal as http://localhost:5173
(the backend's FRONTEND_URL must be exactly that address). src/api/client.js translates the backend's answers
into the shapes the screens use. With the real jobs the Experience filter and the work-model line are hidden
because HR does not provide them yet.
