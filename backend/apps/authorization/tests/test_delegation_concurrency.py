"""PostgreSQL contention checks for user-initiated grants.

Run only through Django's test runner against a disposable QA settings target.
The test runner creates its own test database. Never import this module from
a shell connected to a persistent database.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import sleep

from django.core.exceptions import ValidationError
from django.db import close_old_connections, transaction
from django.test import TransactionTestCase

from apps.accounts.models import User
from apps.authorization.models import CompanyRole, Permission, RolePermission
from apps.authorization.services.roles import replace_role_permissions
from apps.companies.models import Company
from apps.memberships.models import CompanyMembership, MembershipRole


class DelegationConcurrencyTests(TransactionTestCase):
    reset_sequences = False

    def setUp(self):
        self.company = Company.objects.create(
            name="Delegation Race Co", business_email="race@qa.invalid",
            status=Company.Status.ACTIVE,
        )
        self.actor = User.objects.create_user(email="actor@qa.invalid", password="TestPassword123!")
        self.membership = CompanyMembership.objects.create(
            user=self.actor, company=self.company, role=CompanyMembership.Role.MEMBER,
            status=CompanyMembership.Status.ACTIVE,
        )
        self.held_role = CompanyRole.objects.create(company=self.company, name="Held", slug="held")
        self.target_role = CompanyRole.objects.create(company=self.company, name="Target", slug="target")
        # Migrations create this permission, until another transaction test clears the tables.
        self.permission, _ = Permission.objects.update_or_create(codename="billing.manage", defaults={
            "name": "Manage Billing", "source": Permission.Source.CORE, "module_key": "core", "is_active": True,
        })
        RolePermission.objects.create(role=self.held_role, permission=self.permission)
        MembershipRole.objects.create(membership=self.membership, role=self.held_role)

    def _grant(self, started):
        close_old_connections()
        try:
            started.set()
            try:
                replace_role_permissions(
                    role=self.target_role, permission_ids=[self.permission.pk], actor_user=self.actor,
                )
                return "granted"
            except ValidationError:
                return "refused"
        finally:
            close_old_connections()

    def _revoke_while_grant_waits(self, revoke):
        locked = Event()
        release = Event()
        grant_started = Event()

        def revoker():
            close_old_connections()
            try:
                with transaction.atomic():
                    revoke()
                    locked.set()
                    if not release.wait(timeout=10):
                        raise TimeoutError("Grant contention did not complete in time")
            finally:
                close_old_connections()

        with ThreadPoolExecutor(max_workers=2) as pool:
            revocation = pool.submit(revoker)
            self.assertTrue(locked.wait(timeout=10), "Revoker did not acquire its lock")
            grant = pool.submit(self._grant, grant_started)
            try:
                self.assertTrue(grant_started.wait(timeout=10), "Grant thread did not start")
                sleep(0.1)
                self.assertFalse(grant.done(), "Grant did not wait for the revocation lock")
            finally:
                release.set()
            revocation.result(timeout=10)
            self.assertEqual(grant.result(timeout=10), "refused")

        self.assertFalse(RolePermission.objects.filter(
            role=self.target_role, permission=self.permission,
        ).exists())

    def test_membership_suspension_commits_before_grant(self):
        def revoke():
            membership = CompanyMembership.objects.select_for_update().get(pk=self.membership.pk)
            membership.status = CompanyMembership.Status.SUSPENDED
            membership.save(update_fields=["status"])

        self._revoke_while_grant_waits(revoke)

    def test_held_role_permission_removal_commits_before_grant(self):
        def revoke():
            CompanyRole.objects.select_for_update().get(pk=self.held_role.pk)
            RolePermission.objects.filter(role=self.held_role, permission=self.permission).delete()

        self._revoke_while_grant_waits(revoke)
