from django.urls import path

from .controllers.attendance import (
    AttendanceCheckInView, AttendanceCheckOutView, AttendanceCorrectionView, AttendanceDetailView,
    AttendanceListView, AttendanceSelfView, AttendanceSummaryView,
)
from .controllers.dashboard import HRMSDashboardView, HRMSHomeView
from .controllers.employees import (
    EligibleMembershipListView, EmployeeCollectionView, EmployeeDetailView, LinkEmployeeMembershipView,
    MyEmployeeView,
)
from .controllers.leave import (
    LeaveApprovalSummaryView, LeaveApprovalListView, LeaveApprovalDetailView, LeaveRequestOptionsView, LeaveBalanceListView, LeaveBalanceMeView, LeaveCancelView,
    LeaveDecisionView, LeavePolicyView, LeaveReportingManagerListView, LeaveRequestDetailView,
    LeaveRequestListView, LeaveTypeDetailView, LeaveTypeListView,
)
from .controllers.management_options import ManagementOptionsView
from .controllers.organization import (
    DepartmentDetailView, DepartmentListView, DesignationDetailView, DesignationListView,
    HolidayDetailView, HolidayListView,
)


urlpatterns = [
    path("", HRMSHomeView.as_view(), name="hrms-home"),
    path("dashboard/", HRMSDashboardView.as_view(), name="hrms-dashboard"),
    path("employees/", EmployeeCollectionView.as_view(), name="hrms-employees"),
    path("management-options/", ManagementOptionsView.as_view(), name="hrms-management-options"),
    path("employees/me/", MyEmployeeView.as_view(), name="hrms-my-employee"),
    path("employees/<int:pk>/", EmployeeDetailView.as_view(), name="hrms-employee-detail"),
    path("employees/<int:pk>/link-membership/", LinkEmployeeMembershipView.as_view(), name="hrms-link-membership"),
    path("eligible-memberships/", EligibleMembershipListView.as_view(), name="hrms-eligible-memberships"),
    path("departments/", DepartmentListView.as_view(), name="hrms-departments"),
    path("departments/<int:pk>/", DepartmentDetailView.as_view(), name="hrms-department-detail"),
    path("designations/", DesignationListView.as_view(), name="hrms-designations"),
    path("designations/<int:pk>/", DesignationDetailView.as_view(), name="hrms-designation-detail"),
    path("attendance/check-in/", AttendanceCheckInView.as_view(), name="hrms-attendance-check-in"),
    path("attendance/check-out/", AttendanceCheckOutView.as_view(), name="hrms-attendance-check-out"),
    path("attendance/me/", AttendanceSelfView.as_view(), name="hrms-attendance-me"),
    path("attendance/summary/", AttendanceSummaryView.as_view(), name="hrms-attendance-summary"),
    path("attendance/<int:pk>/correct/", AttendanceCorrectionView.as_view(), name="hrms-attendance-correct"),
    path("attendance/<int:pk>/", AttendanceDetailView.as_view(), name="hrms-attendance-detail"),
    path("attendance/", AttendanceListView.as_view(), name="hrms-attendance"),
    path("leave/types/", LeaveTypeListView.as_view(), name="hrms-leave-types"),
    path("leave/types/<int:pk>/", LeaveTypeDetailView.as_view(), name="hrms-leave-type-detail"),
    path("leave/policy/", LeavePolicyView.as_view(), name="hrms-leave-policy"),
    path("leave/balances/", LeaveBalanceListView.as_view(), name="hrms-leave-balances"),
    path("leave/balances/me/", LeaveBalanceMeView.as_view(), name="hrms-leave-balances-me"),
    path("leave/requests/", LeaveRequestListView.as_view(), name="hrms-leave-requests"),
    path("leave/request-options/", LeaveRequestOptionsView.as_view(), name="hrms-leave-request-options"),
    path("leave/approvals/", LeaveApprovalListView.as_view(), name="hrms-leave-approvals"),
    path("leave/approvals/<int:pk>/", LeaveApprovalDetailView.as_view(), name="hrms-leave-approval-detail"),
    path("leave/requests/summary/", LeaveApprovalSummaryView.as_view(), name="hrms-leave-summary"),
    path("leave/requests/<int:pk>/", LeaveRequestDetailView.as_view(), name="hrms-leave-request-detail"),
    path("leave/reporting-managers/", LeaveReportingManagerListView.as_view(), name="hrms-leave-reporting-managers"),
    path("leave/requests/<int:pk>/cancel/", LeaveCancelView.as_view(), name="hrms-leave-cancel"),
    path("leave/requests/<int:pk>/<str:action>/", LeaveDecisionView.as_view(), name="hrms-leave-decision"),
    path("holidays/", HolidayListView.as_view(), name="hrms-holidays"),
    path("holidays/<int:pk>/", HolidayDetailView.as_view(), name="hrms-holiday-detail"),
]
