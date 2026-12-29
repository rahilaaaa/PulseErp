
import { Navigate, Route, Routes } from "react-router-dom";

import ProtectedPermissionRoute from "./routes/ProtectedPermissionRoute";
import ProtectedWorkspaceRoute from "./routes/ProtectedWorkspaceRoute";
import ProtectedProjectManagementRoute from "./routes/ProtectedProjectManagementRoute";
import ProtectedRoute from "./routes/ProtectedRoute";
import ProtectedPlatformAdminRoute from "./routes/ProtectedPlatformAdminRoute";
import GuestRoute from "./routes/GuestRoute";

import AcceptInvitationPage from "../features/members/pages/AcceptInvitationPage";
import LoginPage from "../features/auth/pages/LoginPage";
import RegisterPage from "../features/auth/pages/RegisterPage";
import VerifyEmailPage from "../features/auth/pages/VerifyEmailPage";
import RegistrationSuccessPage from "../features/auth/pages/RegistrationSuccessPage";
import ForgotPasswordPage from "../features/auth/pages/ForgotPasswordPage";
import ResetPasswordPage from "../features/auth/pages/ResetPasswordPage";

import DashboardLayout from "./layouts/DashboardLayout";
import PlatformAdminLayout from "./layouts/PlatformAdminLayout";
import AssistantPage from "../features/assistant/AssistantPage";
import { ASSISTANT_PATH } from "../features/assistant/useAssistant";
import OnboardingLayout from "../features/companies/layouts/OnboardingLayout";

import DashboardPage from "../features/dashboard/pages/DashboardPage";
import CompanySelectPage from "../features/companies/pages/CompanySelectPage";
import CompanySetupPage from "../features/companies/pages/CompanySetupPage";
import ModuleSelectionPage from "../features/companies/pages/WorkspaceSetupPage";
import ModulesPage from "../features/modules/pages/ModulesPage";
import ModuleLandingPage from "../features/modules/pages/ModuleLandingPage";
import RolesPage from "../features/authorization/pages/RolesPage";
import UsersPage from "../features/members/pages/UsersPage";
import CompanyDetailsPage from "../features/companies/pages/CompanyDetailsPage";
import ProfilePage from "../features/auth/pages/ProfilePage";
import CompanyBillingPage from "../features/billing/pages/BillingPage";
import BillingPage from "../features/platform-admin/pages/BillingPage";
// Platform Admin pages
import OverviewPage from "../features/platform-admin/pages/OverviewPage";
import CompaniesPage from "../features/platform-admin/pages/CompaniesPage";
import CompanyDetailPage from "../features/platform-admin/pages/CompanyDetailPage";
import PlatformAdminModulesPage from "../features/platform-admin/pages/ModulesPage";
import EmployeesPage from "../features/hrms/pages/EmployeesPage";
import EmployeeProfilePage from "../features/hrms/pages/EmployeeProfilePage";
import AttendancePage from "../features/hrms/pages/AttendancePage";
import HrAttendancePage from "../features/hrms/pages/HrAttendancePage";
import LeavePage from "../features/hrms/pages/LeavePage";
import RequestLeavePage from "../features/hrms/pages/RequestLeavePage";
import HrLeavePage from "../features/hrms/pages/HrLeavePage";
import HrLeaveApprovalsPage from "../features/hrms/pages/HrLeaveApprovalsPage";
import HrmsDashboardPage from "../features/hrms/pages/HrmsDashboardPage";
import HolidaysPage from "../features/hrms/pages/HolidaysPage";
import HrmsLayout from "../features/hrms/layouts/HrmsLayout";
import NotificationsPage from "../features/notifications/pages/NotificationsPage";
import NotificationPreferencesPage from "../features/notifications/pages/NotificationPreferencesPage";
import ProjectOverviewPage from "../features/project-management/pages/ProjectOverviewPage";
import ProjectsPage from "../features/project-management/pages/ProjectsPage";
import MyProjectsPage from "../features/project-management/pages/MyProjectsPage";
import ProjectDetailsPage from "../features/project-management/pages/ProjectDetailsPage";
import MyTasksPage from "../features/project-management/pages/MyTasksPage";
import TaskBoardPage from "../features/project-management/pages/TaskBoardPage";
import TaskDetailsPage from "../features/project-management/pages/TaskDetailsPage";
import SubmissionPoliciesPage from "../features/project-management/pages/SubmissionPoliciesPage";
import TaskReviewsPage from "../features/project-management/pages/TaskReviewsPage";
import CalendarPage from "../features/project-management/pages/CalendarPage";
import ReportsPage from "../features/project-management/pages/ReportsPage";

import "./App.css";

export default function App() {
  return (
    <Routes>
      {/* Guest-only routes */}
      <Route element={<GuestRoute />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      </Route>

      {/* Public routes - email links */}
      <Route
        path="/accept-invitation"
        element={<AcceptInvitationPage />}
      />

      <Route
        path="/registration-success"
        element={<RegistrationSuccessPage />}
      />

      <Route
        path="/verify-email"
        element={<VerifyEmailPage />}
      />

      <Route
        path="/reset-password"
        element={<ResetPasswordPage />}
      />

      {/* All authenticated routes */}
      <Route element={<ProtectedRoute />}>
        {/* Company selection */}
        <Route
          path="/companies"
          element={<CompanySelectPage />}
        />

        {/* Company onboarding */}
        <Route element={<OnboardingLayout />}>
          <Route
            path="/company-setup"
            element={<CompanySetupPage />}
          />

          <Route
            path="/workspace-setup"
            element={<ModuleSelectionPage />}
          />
        </Route>

        {/* Platform Admin workspace */}
        <Route element={<ProtectedPlatformAdminRoute />}>
          <Route element={<PlatformAdminLayout />}>
            <Route
              path="/platform-admin"
              element={
                <Navigate
                  to="/platform-admin/overview"
                  replace
                />
              }
            />

            <Route
              path="/platform-admin/overview"
              element={<OverviewPage />}
            />

            <Route
              path="/platform-admin/companies"
              element={<CompaniesPage />}
            />

            <Route
              path="/platform-admin/companies/:id"
              element={<CompanyDetailPage />}
            />

            <Route
              path="/platform-admin/modules"
              element={<PlatformAdminModulesPage />}
            />


            <Route
              path="/platform-admin/billing"
              element={<BillingPage />}
            />

            <Route
              path="/platform-admin/notifications"
              element={<NotificationsPage />}
            />

            <Route
              path="/platform-admin/notifications/settings"
              element={<NotificationPreferencesPage />}
            />
          </Route>
        </Route>

        {/* Company workspace */}
        <Route element={<DashboardLayout />}>
          {/* The Overview shell is available to every active company member. */}
          <Route element={<ProtectedWorkspaceRoute />}>
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path={ASSISTANT_PATH} element={<AssistantPage />} />
          </Route>

          {/* Module management */}
          <Route
            element={
              <ProtectedPermissionRoute feature="modules" />
            }
          >
            <Route
              path="/modules"
              element={<ModulesPage />}
            />
          </Route>

          {/* Roles and permissions */}
          <Route
            element={
              <ProtectedPermissionRoute feature="roles" />
            }
          >
            <Route
              path="/roles"
              element={<RolesPage />}
            />
          </Route>

          {/* User management */}
          <Route
            element={
              <ProtectedPermissionRoute feature="users" />
            }
          >
            <Route
              path="/users"
              element={<UsersPage />}
            />
          </Route>

          {/* Company details: full profile requires company.settings.view */}
          <Route element={<ProtectedPermissionRoute feature="company-details" />}>
            <Route
              path="/company-details"
              element={<CompanyDetailsPage />}
            />
          </Route>

          {/* Billing: read (billing.view) or management (billing.manage) */}
          <Route element={<ProtectedPermissionRoute feature="billing" />}>
            <Route path="/billing" element={<CompanyBillingPage />} />
          </Route>

          <Route element={<ProtectedProjectManagementRoute />}>
            <Route element={<ProtectedPermissionRoute feature="project-overview" />}>
              <Route path="/projects/overview" element={<ProjectOverviewPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="projects" />}>
              <Route path="/projects/list" element={<ProjectsPage />} />
              <Route path="/projects/list/:projectId" element={<ProjectDetailsPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="my-projects" />}>
              <Route path="/projects/my-projects" element={<MyProjectsPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="my-tasks" />}>
              <Route path="/projects/my-tasks" element={<MyTasksPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="task-reviews" />}>
              <Route path="/projects/task-reviews" element={<TaskReviewsPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="calendar" />}>
              <Route path="/projects/calendar" element={<CalendarPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="reports" />}>
              <Route path="/projects/reports" element={<ReportsPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="submission-policies" />}>
              <Route path="/projects/settings/submission-policies" element={<SubmissionPoliciesPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute feature="task-board" />}>
                <Route path="/projects/task-board" element={<TaskBoardPage />} />
            </Route>
            <Route element={<ProtectedPermissionRoute permissions={["project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all"]} mode="any" />}>
              <Route path="/projects/tasks/:taskId" element={<TaskDetailsPage />} />
              <Route path="/projects/tasks/:taskId/submissions/:submissionId" element={<TaskDetailsPage />} />
            </Route>
          </Route>

          <Route element={<HrmsLayout />}>
            <Route path="/hrms" element={<HrmsDashboardPage />} />

          <Route element={<ProtectedPermissionRoute feature="employees" />}>
            <Route path="/hrms/employees" element={<EmployeesPage />} />
            <Route path="/hrms/employees/:id" element={<EmployeeProfilePage />} />
          </Route>

          <Route element={<ProtectedPermissionRoute feature="my-attendance" />}>
            <Route path="/hrms/attendance" element={<AttendancePage />} />
          </Route>
          <Route element={<ProtectedPermissionRoute feature="attendance-management" />}>
            <Route path="/hrms/attendance/manage" element={<HrAttendancePage />} />
          </Route>

          <Route element={<ProtectedPermissionRoute feature="my-leave" />}>
            <Route path="/hrms/leave" element={<LeavePage />} />
          </Route>
          <Route element={<ProtectedPermissionRoute feature="request-leave" />}>
            <Route path="/hrms/leave/request" element={<RequestLeavePage />} />
          </Route>
          <Route element={<ProtectedPermissionRoute feature="leave-management" />}>
            <Route path="/hrms/leave/manage" element={<HrLeavePage />} />
          </Route>
          <Route element={<ProtectedPermissionRoute feature="holidays" />}>
            <Route path="/hrms/holidays" element={<HolidaysPage />} />
          </Route>
          <Route element={<ProtectedPermissionRoute feature="leave-approvals" />}>
            <Route path="/hrms/leave/approvals" element={<HrLeaveApprovalsPage />} />
          </Route>
          </Route>
          <Route path="/workspace-modules/hrms" element={<Navigate to="/hrms" replace />} />

          {/* Notifications (every member, active company only) */}
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route element={<ProtectedPermissionRoute permission="notifications.preferences.manage" />}>
            <Route path="/settings/notifications" element={<NotificationPreferencesPage />} />
          </Route>

          {/* User profile */}
          <Route
            path="/profile"
            element={<ProfilePage />}
          />

          {/* Dynamic module landing page */}
          <Route
            path="/workspace-modules/:moduleKey"
            element={<ModuleLandingPage />}
          />
        </Route>
      </Route>

      {/* Default routes */}
      <Route
        path="/"
        element={<Navigate to="/dashboard" replace />}
      />

      <Route
        path="*"
        element={<Navigate to="/" replace />}
      />
    </Routes>
  );
}
