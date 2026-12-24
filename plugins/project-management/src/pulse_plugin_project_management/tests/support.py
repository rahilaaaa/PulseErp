"""Shared fixtures for Project Management monitoring, lifecycle and reminder tests.

Records are created with the same snapshot fields the services write, so the
tests exercise real rows. Nothing here is a mock of the code under test.
"""

from datetime import timedelta

from django.utils import timezone

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.memberships.models import CompanyMembership, MembershipRole
from apps.plugin_manager.models import ModuleCatalog
from pulse_plugin_project_management import repositories
from pulse_plugin_project_management.models import (
    Project, ProjectMember, Task, TaskSubmission, TaskSubmissionReview,
)

API = "/api/plugins/project-management/"


def make_company(name, timezone_name="Asia/Kolkata"):
    company = Company.objects.create(
        name=name, industry="Technology", business_email=f"{name.lower().replace(' ', '')}@pm.test",
        phone="+911234567890", address_line_1="1 Road", city="Kannur", state="Kerala",
        postal_code="670001", country="India", status=Company.Status.ACTIVE,
    )
    if timezone_name != company.timezone:
        company.timezone = timezone_name
        company.save(update_fields=["timezone"])
    return company


def enable_project_management(company):
    ModuleCatalog.objects.get_or_create(
        key="project_management",
        defaults={"name": "Project Management", "version": "1.0", "status": ModuleCatalog.Status.AVAILABLE, "is_registered": True},
    )
    CompanyModule.objects.update_or_create(
        company=company, module_key="project_management",
        defaults={"status": CompanyModule.Status.INSTALLED, "is_enabled": True},
    )


def disable_project_management(company):
    CompanyModule.objects.filter(company=company, module_key="project_management").update(is_enabled=False)


def make_user(email):
    return User.objects.create_user(email=email, password="secret", first_name=email.split("@")[0].title())


def make_membership(user, company, status=CompanyMembership.Status.ACTIVE):
    return CompanyMembership.objects.create(
        user=user, company=company, role=CompanyMembership.Role.MEMBER, status=status,
    )


def grant(membership, *codenames):
    role, _ = CompanyRole.objects.get_or_create(
        company=membership.company, slug=f"pm-role-{membership.pk}", defaults={"name": f"PM role {membership.pk}"},
    )
    MembershipRole.objects.get_or_create(membership=membership, role=role)
    for codename in codenames:
        permission, _ = Permission.objects.get_or_create(
            codename=f"project_management.{codename}",
            defaults={"name": codename, "module_key": "project_management", "source": Permission.Source.PLUGIN, "is_active": True},
        )
        RolePermission.objects.get_or_create(role=role, permission=permission)


def make_project(company, manager, *, code, status=Project.Status.ACTIVE, due_date=None, name=None):
    project = Project.objects.create(
        company=company, code=code, name=name or f"Project {code}", status=status,
        manager=manager, manager_membership_id_snapshot=manager.pk, due_date=due_date,
    )
    add_member(project, manager, manager.user)
    return project


def add_member(project, membership, actor_user):
    existing = ProjectMember.objects.filter(project=project, membership=membership, removed_at__isnull=True).first()
    if existing:
        return existing
    return repositories.add_project_member(project=project, membership=membership, actor=actor_user)


def make_task(project, assignee, *, title, status=Task.Status.TODO, due_date=None, priority="medium", actor=None):
    actor = actor or assignee
    return Task.objects.create(
        project=project, code=f"TSK-{Task.objects.count() + 1:06d}-{project.code}", title=title,
        assignee=assignee, assignee_membership_id_snapshot=assignee.pk,
        assigned_by=actor, assigned_by_membership_id_snapshot=actor.pk,
        status=status, due_date=due_date, priority=priority,
        completed_at=timezone.now() if status == Task.Status.COMPLETED else None,
    )


def add_review(task, decision, *, reviewer, feedback="Needs work", version=None):
    """Create a submission with a review, in the states the services produce."""
    version = version or (task.submissions.count() + 1)
    submission = TaskSubmission.objects.create(
        task=task, version=version, submitter=task.assignee, submitter_membership_id_snapshot=task.assignee.pk,
        subject=task.assignee, subject_membership_id_snapshot=task.assignee.pk,
        reviewer=reviewer, reviewer_membership_id_snapshot=reviewer.pk,
        description="Work done", status=TaskSubmission.Status.SUBMITTED, submitted_at=timezone.now(),
    )
    TaskSubmissionReview.objects.create(
        submission=submission, decision=decision,
        feedback="" if decision == TaskSubmissionReview.Decision.APPROVED else feedback,
        reviewer=reviewer, reviewer_membership_id_snapshot=reviewer.pk,
    )
    return submission


def add_pending_submission(task, *, reviewer, version=None):
    version = version or (task.submissions.count() + 1)
    return TaskSubmission.objects.create(
        task=task, version=version, submitter=task.assignee, submitter_membership_id_snapshot=task.assignee.pk,
        subject=task.assignee, subject_membership_id_snapshot=task.assignee.pk,
        reviewer=reviewer, reviewer_membership_id_snapshot=reviewer.pk,
        description="Work done", status=TaskSubmission.Status.SUBMITTED, submitted_at=timezone.now(),
    )


def days_from(today, offset):
    return today + timedelta(days=offset)
