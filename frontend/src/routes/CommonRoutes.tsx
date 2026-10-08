import React, { lazy, Suspense } from 'react';
import { BrowserRouter as Router, Outlet, Route, Routes } from 'react-router-dom';

import { ScreenLoader } from '@/components/ScreenLoader';
import { PrivateLayout } from '@/layouts';
import { HomeRedirect, PrivateRoute, RoleRoute, StatusRoute } from '@/routes/PrivateRoutes';
import { PublicRoute } from '@/routes/PublicRoutes';

// Declared once at module level: each page is its own chunk (students never load admin code).
const Pages = {
  Login: lazy(() => import('@/views/auth/LoginPage')),
  AuthCallback: lazy(() => import('@/views/auth/AuthCallbackPage')),
  Onboarding: lazy(() => import('@/views/auth/OnboardingPage')),
  PendingApproval: lazy(() => import('@/views/auth/PendingApprovalPage')),
  AccountStatus: lazy(() => import('@/views/auth/AccountStatusPage')),
  Scan: lazy(() => import('@/views/student/ScanPage')),
  StudentDashboard: lazy(() => import('@/views/student/StudentDashboard')),
  History: lazy(() => import('@/views/student/HistoryPage')),
  Device: lazy(() => import('@/views/student/DevicePage')),
  ProfessorDashboard: lazy(() => import('@/views/professor/ProfessorDashboard')),
  ProfessorCourses: lazy(() => import('@/views/professor/CoursesPage')),
  LiveSession: lazy(() => import('@/views/professor/LiveSessionPage')),
  Sessions: lazy(() => import('@/views/shared/SessionsPage')),
  SessionDetail: lazy(() => import('@/views/shared/SessionDetailPage')),
  DeviceRequests: lazy(() => import('@/views/shared/DeviceRequestsPage')),
  AdminDashboard: lazy(() => import('@/views/admin/AdminDashboard')),
  Approvals: lazy(() => import('@/views/admin/ApprovalsPage')),
  Users: lazy(() => import('@/views/admin/UsersPage')),
  AdminCourses: lazy(() => import('@/views/admin/CoursesPage')),
  Audit: lazy(() => import('@/views/admin/AuditPage')),
  Forbidden: lazy(() => import('@/views/system/ForbiddenPage')),
  NotFound: lazy(() => import('@/views/system/NotFoundPage')),
};

const el = (Page: React.ComponentType) => <Page />;

const ShellLayout = () => (
  <PrivateLayout>
    <Suspense fallback={<ScreenLoader show text="Loading…" />}>
      <Outlet />
    </Suspense>
  </PrivateLayout>
);

export const AppRoutes: React.FC = () => (
  <Router>
    <Suspense fallback={<ScreenLoader show text="Loading…" />}>
      <Routes>
        <Route path="/login" element={<PublicRoute>{el(Pages.Login)}</PublicRoute>} />
        <Route path="/auth/callback" element={el(Pages.AuthCallback)} />

        <Route element={<PrivateRoute />}>
          <Route index element={<HomeRedirect />} />
          <Route element={<StatusRoute allow={['ONBOARDING']} />}>
            <Route path="/onboarding" element={el(Pages.Onboarding)} />
          </Route>
          <Route element={<StatusRoute allow={['PENDING_APPROVAL']} />}>
            <Route path="/pending-approval" element={el(Pages.PendingApproval)} />
          </Route>
          <Route element={<StatusRoute allow={['REJECTED', 'SUSPENDED']} />}>
            <Route path="/account-status" element={el(Pages.AccountStatus)} />
          </Route>

          {/* Full-screen projector view (no app chrome). */}
          <Route element={<RoleRoute roles={['PROFESSOR', 'ADMIN']} />}>
            <Route path="/professor/sessions/:sessionId/live" element={el(Pages.LiveSession)} />
          </Route>

          <Route element={<ShellLayout />}>
            <Route element={<RoleRoute roles={['STUDENT']} />}>
              <Route path="/scan" element={el(Pages.Scan)} />
              <Route path="/student" element={el(Pages.StudentDashboard)} />
              <Route path="/student/history" element={el(Pages.History)} />
              <Route path="/student/device" element={el(Pages.Device)} />
            </Route>
            <Route element={<RoleRoute roles={['PROFESSOR']} />}>
              <Route path="/professor" element={el(Pages.ProfessorDashboard)} />
              <Route path="/professor/courses" element={el(Pages.ProfessorCourses)} />
              <Route path="/professor/sessions" element={el(Pages.Sessions)} />
              <Route path="/professor/sessions/:sessionId" element={el(Pages.SessionDetail)} />
              <Route path="/professor/device-requests" element={el(Pages.DeviceRequests)} />
            </Route>
            <Route element={<RoleRoute roles={['ADMIN']} />}>
              <Route path="/admin" element={el(Pages.AdminDashboard)} />
              <Route path="/admin/approvals" element={el(Pages.Approvals)} />
              <Route path="/admin/users" element={el(Pages.Users)} />
              <Route path="/admin/courses" element={el(Pages.AdminCourses)} />
              <Route path="/admin/sessions" element={el(Pages.Sessions)} />
              <Route path="/admin/sessions/:sessionId" element={el(Pages.SessionDetail)} />
              <Route path="/admin/device-requests" element={el(Pages.DeviceRequests)} />
              <Route path="/admin/audit" element={el(Pages.Audit)} />
            </Route>
            <Route path="/403" element={el(Pages.Forbidden)} />
          </Route>
        </Route>

        <Route path="*" element={el(Pages.NotFound)} />
      </Routes>
    </Suspense>
  </Router>
);
