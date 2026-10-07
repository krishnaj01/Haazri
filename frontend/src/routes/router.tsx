import type { ComponentType } from 'react';
import { createBrowserRouter, type RouteObject } from 'react-router';

import { AppShell } from '@/components/layout/AppShell';
import RouteErrorBoundary from '@/pages/System/RouteErrorBoundary';
import { FullPageLoader, HomeRedirect, PublicOnly, RequireAuth, RequireRole, RequireStatus } from '@/routes/guards';

/** Lazy-load a page module (default export) so each role ships its own chunk. */
const page = (load: () => Promise<{ default: ComponentType }>): Pick<RouteObject, 'lazy'> => ({
  lazy: async () => ({ Component: (await load()).default }),
});

/** Lecture + device-request pages are shared by professors (own data) and admins (all data). */
const sharedReviewerRoutes: RouteObject[] = [
  { path: 'sessions', ...page(() => import('@/pages/Shared/SessionsPage')) },
  { path: 'sessions/:sessionId', ...page(() => import('@/pages/Shared/SessionDetailPage')) },
  { path: 'device-requests', ...page(() => import('@/pages/Shared/DeviceRequestsPage')) },
];

export const router = createBrowserRouter([
  {
    ErrorBoundary: RouteErrorBoundary,
    HydrateFallback: FullPageLoader,
    children: [
      {
        element: <PublicOnly />,
        children: [{ path: '/login', ...page(() => import('@/pages/Auth/LoginPage')) }],
      },
      { path: '/auth/callback', ...page(() => import('@/pages/Auth/AuthCallbackPage')) },
      {
        element: <RequireAuth />,
        children: [
          { index: true, element: <HomeRedirect /> },
          {
            element: <RequireStatus allow={['ONBOARDING']} />,
            children: [{ path: '/onboarding', ...page(() => import('@/pages/Auth/OnboardingPage')) }],
          },
          {
            element: <RequireStatus allow={['PENDING_APPROVAL']} />,
            children: [{ path: '/pending-approval', ...page(() => import('@/pages/Auth/PendingApprovalPage')) }],
          },
          {
            element: <RequireStatus allow={['REJECTED', 'SUSPENDED']} />,
            children: [{ path: '/account-status', ...page(() => import('@/pages/Auth/AccountStatusPage')) }],
          },
          // Full-screen projector view (no app chrome).
          {
            element: <RequireRole roles={['PROFESSOR', 'ADMIN']} />,
            children: [
              { path: '/professor/sessions/:sessionId/live', ...page(() => import('@/pages/Professor/LiveSessionPage')) },
            ],
          },
          {
            element: <AppShell />,
            children: [
              {
                element: <RequireRole roles={['STUDENT']} />,
                children: [
                  { path: '/scan', ...page(() => import('@/pages/Student/ScanPage')) },
                  {
                    path: '/student',
                    children: [
                      { index: true, ...page(() => import('@/pages/Student/StudentDashboard')) },
                      { path: 'history', ...page(() => import('@/pages/Student/HistoryPage')) },
                      { path: 'device', ...page(() => import('@/pages/Student/DevicePage')) },
                    ],
                  },
                ],
              },
              {
                element: <RequireRole roles={['PROFESSOR']} />,
                children: [
                  {
                    path: '/professor',
                    children: [
                      { index: true, ...page(() => import('@/pages/Professor/ProfessorDashboard')) },
                      { path: 'courses', ...page(() => import('@/pages/Professor/CoursesPage')) },
                      ...sharedReviewerRoutes,
                    ],
                  },
                ],
              },
              {
                element: <RequireRole roles={['ADMIN']} />,
                children: [
                  {
                    path: '/admin',
                    children: [
                      { index: true, ...page(() => import('@/pages/Admin/AdminDashboard')) },
                      { path: 'approvals', ...page(() => import('@/pages/Admin/ApprovalsPage')) },
                      { path: 'users', ...page(() => import('@/pages/Admin/UsersPage')) },
                      { path: 'courses', ...page(() => import('@/pages/Admin/CoursesPage')) },
                      { path: 'audit', ...page(() => import('@/pages/Admin/AuditPage')) },
                      ...sharedReviewerRoutes,
                    ],
                  },
                ],
              },
              { path: '/403', ...page(() => import('@/pages/System/ForbiddenPage')) },
            ],
          },
        ],
      },
      { path: '*', ...page(() => import('@/pages/System/NotFoundPage')) },
    ],
  },
]);
