from django.db import models
from django.db.models import Q


class CompanyScopedTimestampedModel(models.Model):
    company = models.ForeignKey(
        "companies.Company",
        on_delete=models.CASCADE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Department(CompanyScopedTimestampedModel):
    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "hrms_departments"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"],
                name="hrms_department_company_name_unique",
            ),
        ]

    def __str__(self):
        return self.name


class Designation(CompanyScopedTimestampedModel):
    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "hrms_designations"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"],
                name="hrms_designation_company_name_unique",
            ),
        ]

    def __str__(self):
        return self.name


class Employee(CompanyScopedTimestampedModel):
    class EmploymentStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        INACTIVE = "inactive", "Inactive"
        TERMINATED = "terminated", "Terminated"

    membership = models.ForeignKey(
        "memberships.CompanyMembership",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employee_records",
    )
    employee_number = models.CharField(max_length=50)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150, blank=True)
    department = models.ForeignKey(
        Department,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employees",
    )
    designation = models.ForeignKey(
        Designation,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="employees",
    )
    reporting_manager = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="direct_reports",
    )
    joining_date = models.DateField()
    employment_status = models.CharField(
        max_length=20,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
        db_index=True,
    )

    class Meta:
        db_table = "hrms_employees"
        ordering = ["employee_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "employee_number"],
                name="hrms_employee_company_number_unique",
            ),
            models.UniqueConstraint(
                fields=["company", "membership"],
                condition=Q(membership__isnull=False),
                name="hrms_employee_company_membership_unique",
            ),
        ]
        indexes = [
            models.Index(
                fields=["company", "employment_status"],
                name="hrms_emp_company_status_idx",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        errors = {}
        for field_name in ("membership", "department", "designation", "reporting_manager"):
            related = getattr(self, field_name, None)
            if related is not None and related.company_id != self.company_id:
                errors[field_name] = "This record must belong to the employee's company."
        if self.reporting_manager_id == self.pk and self.pk:
            errors["reporting_manager"] = "An employee cannot manage themselves."
        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f"{self.employee_number} - {self.first_name} {self.last_name}".strip()


class AttendanceRecord(CompanyScopedTimestampedModel):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        INCOMPLETE = "incomplete", "Incomplete"

    employee = models.ForeignKey(
        Employee,
        on_delete=models.PROTECT,
        related_name="attendance_records",
    )
    check_in_at = models.DateTimeField()
    check_out_at = models.DateTimeField(null=True, blank=True)
    attendance_date = models.DateField(db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.INCOMPLETE,
        db_index=True,
    )

    class Meta:
        db_table = "hrms_attendance_records"
        ordering = ["-check_in_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee"],
                condition=Q(check_out_at__isnull=True),
                name="hrms_attendance_one_open_per_employee",
            ),
        ]
        indexes = [
            models.Index(
                fields=["company", "attendance_date"],
                name="hrms_att_company_date_idx",
            ),
            models.Index(
                fields=["company", "status"],
                name="hrms_att_company_status_idx",
            ),
        ]

    @property
    def worked_duration_seconds(self):
        if self.check_out_at is None:
            return None
        return int((self.check_out_at - self.check_in_at).total_seconds())


class AttendanceCorrection(CompanyScopedTimestampedModel):
    attendance = models.ForeignKey(
        AttendanceRecord,
        on_delete=models.PROTECT,
        related_name="corrections",
    )
    actor = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="hrms_attendance_corrections",
    )
    previous_check_in_at = models.DateTimeField()
    previous_check_out_at = models.DateTimeField(null=True, blank=True)
    new_check_in_at = models.DateTimeField()
    new_check_out_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField()

    class Meta:
        db_table = "hrms_attendance_corrections"
        ordering = ["-created_at"]


class LeavePolicy(CompanyScopedTimestampedModel):
    leave_year_start_month = models.PositiveSmallIntegerField(default=1)
    leave_year_start_day = models.PositiveSmallIntegerField(default=1)
    exclude_weekends = models.BooleanField(default=True)
    exclude_holidays = models.BooleanField(default=True)
    allow_half_day = models.BooleanField(default=True)
    allow_negative_balance = models.BooleanField(default=False)
    allow_past_requests = models.BooleanField(default=False)
    approval_required = models.BooleanField(default=True)

    class Meta:
        db_table = "hrms_leave_policies"
        constraints = [
            models.UniqueConstraint(
                fields=["company"],
                name="hrms_leave_policy_company_unique",
            ),
        ]


class LeaveType(CompanyScopedTimestampedModel):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    is_paid = models.BooleanField(default=True)
    annual_allocation = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    requires_approval = models.BooleanField(default=True)
    allow_negative_balance = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = "hrms_leave_types"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "name"],
                name="hrms_leave_type_company_name_unique",
            ),
        ]


class LeaveBalance(CompanyScopedTimestampedModel):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="leave_balances")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="balances")
    leave_year = models.PositiveIntegerField()
    allocated_days = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    used_days = models.DecimalField(max_digits=7, decimal_places=2, default=0)
    pending_days = models.DecimalField(max_digits=7, decimal_places=2, default=0)

    class Meta:
        db_table = "hrms_leave_balances"
        ordering = ["leave_type__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["employee", "leave_type", "leave_year"],
                name="hrms_leave_balance_employee_type_year_unique",
            ),
        ]

    @property
    def available_days(self):
        return self.allocated_days - self.used_days - self.pending_days


class LeaveRequest(CompanyScopedTimestampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        APPROVED = "approved", "Approved"
        REJECTED = "rejected", "Rejected"
        CANCELLED = "cancelled", "Cancelled"

    class HalfDayPeriod(models.TextChoices):
        MORNING = "morning", "Morning"
        AFTERNOON = "afternoon", "Afternoon"

    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="leave_requests")
    # Manager chosen on the request form; notified by email.
    reporting_manager = models.ForeignKey(
        Employee, null=True, blank=True, on_delete=models.SET_NULL, related_name="managed_leave_requests",
    )
    leave_type = models.ForeignKey(LeaveType, on_delete=models.PROTECT, related_name="leave_requests")
    start_date = models.DateField()
    end_date = models.DateField()
    duration = models.DecimalField(max_digits=7, decimal_places=2)
    is_half_day = models.BooleanField(default=False)
    half_day_period = models.CharField(max_length=20, choices=HalfDayPeriod.choices, blank=True, default="")
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    decided_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="decided_leave_requests")
    decision_comment = models.TextField(blank=True)

    class Meta:
        db_table = "hrms_leave_requests"
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["company", "status"], name="hrms_leave_req_co_status_idx"),
            models.Index(fields=["employee", "start_date", "end_date"], name="hrms_leave_req_emp_dates_idx"),
        ]


class LeaveRequestHistory(CompanyScopedTimestampedModel):
    leave_request = models.ForeignKey(LeaveRequest, on_delete=models.PROTECT, related_name="history")
    previous_status = models.CharField(max_length=20, blank=True, default="")
    new_status = models.CharField(max_length=20)
    actor = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="leave_request_history_events")
    comment = models.TextField(blank=True)

    class Meta:
        db_table = "hrms_leave_request_history"
        ordering = ["created_at"]


class CompanyHoliday(CompanyScopedTimestampedModel):
    date = models.DateField()
    name = models.CharField(max_length=150)

    class Meta:
        db_table = "hrms_company_holidays"
        ordering = ["date", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["company", "date"],
                name="hrms_company_holiday_date_unique",
            ),
        ]
