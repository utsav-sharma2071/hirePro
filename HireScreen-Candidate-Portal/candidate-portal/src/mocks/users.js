// Mock accounts for phase 1 (front end only).
export const MOCK_USERS = [
  {
    id: 'HS-CAN-8812',
    name: 'Rahul Verma',
    email: 'rahul.verma@gmail.com',
    password: 'Password1',
    verified: true,
  },
  {
    id: 'HS-CAN-9001',
    name: 'Priya Nair',
    email: 'priya.nair@example.com',
    password: 'Password1',
    verified: false, // login redirects to "Verify your email"
  },
];
