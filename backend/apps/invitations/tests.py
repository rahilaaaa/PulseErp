
from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import User
from apps.authorization.models import (
    CompanyRole,
    Permission,
    RolePermission,
)
from apps.companies.models import Company
from apps.invitations.models import Invitation
from apps.invitations.services.acceptance import accept_invitation
from apps.invitations.services.management import create_invitation
from apps.invitations.services.tokens import hash_invitation_token
from apps.memberships.models import (
    CompanyMembership,
    MembershipRole,
)


# ============================================================
# Invitation Service Tests
# ============================================================

class InvitationServiceTests(TestCase):

    def setUp(self):
        self.inviter = User.objects.create_user(
            email="admin@example.com",
            password="StrongPassword123!",
        )

        self.invited_user = User.objects.create_user(
            email="employee@example.com",
            password="StrongPassword123!",
            is_active=True,
            email_verified_at=timezone.now(),
        )

        self.company = self.create_company("Company One")
        self.other_company = self.create_company("Company Two")

        # Only an active member of the company may send its invitations.
        CompanyMembership.objects.create(
            user=self.inviter,
            company=self.company,
            status=CompanyMembership.Status.ACTIVE,
        )

        self.company_admin_role = self.create_role(
            company=self.company,
            name="Company Admin",
            slug="company-admin",
            is_protected=True,
            is_system=True,
        )

        self.employee_role = self.create_role(
            company=self.company,
            name="Employee",
            slug="employee",
        )

        self.manager_role = self.create_role(
            company=self.company,
            name="Manager",
            slug="manager",
        )

        self.other_company_role = self.create_role(
            company=self.other_company,
            name="Employee",
            slug="employee",
        )

    def create_company(self, name):
        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=(
                f"{name.lower().replace(' ', '')}@example.com"
            ),
            phone="+919876543210",
            address_line_1="Main Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def create_role(
        self,
        company,
        name,
        slug,
        is_protected=False,
        is_system=False,
    ):
        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slug,
            is_protected=is_protected,
            is_system=is_system,
        )

    def test_create_invitation_with_multiple_roles(self):
        invitation, raw_token = create_invitation(
            company=self.company,
            email=" Employee@Example.com ",
            role_ids=[
                self.employee_role.id,
                self.manager_role.id,
            ],
            invited_by=self.inviter,
        )

        self.assertEqual(
            invitation.email,
            "employee@example.com",
        )

        self.assertEqual(
            invitation.status,
            Invitation.Status.PENDING,
        )

        self.assertEqual(
            invitation.role_assignments.count(),
            2,
        )

        self.assertEqual(
            set(
                invitation.role_assignments.values_list(
                    "role_id",
                    flat=True,
                )
            ),
            {
                self.employee_role.id,
                self.manager_role.id,
            },
        )

        self.assertEqual(
            invitation.token_hash,
            hash_invitation_token(raw_token),
        )

        self.assertNotEqual(
            invitation.token_hash,
            raw_token,
        )

    def test_create_invitation_requires_at_least_one_role(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                company=self.company,
                email="employee@example.com",
                role_ids=[],
                invited_by=self.inviter,
            )

        self.assertFalse(
            Invitation.objects.filter(
                email="employee@example.com",
            ).exists()
        )

    def test_create_invitation_rejects_duplicate_role_ids(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                company=self.company,
                email="employee@example.com",
                role_ids=[
                    self.employee_role.id,
                    self.employee_role.id,
                ],
                invited_by=self.inviter,
            )

        self.assertFalse(Invitation.objects.exists())

    def test_create_invitation_rejects_role_from_another_company(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                company=self.company,
                email="employee@example.com",
                role_ids=[
                    self.employee_role.id,
                    self.other_company_role.id,
                ],
                invited_by=self.inviter,
            )

        self.assertFalse(Invitation.objects.exists())

    def test_create_invitation_rejects_protected_role(self):
        with self.assertRaises(ValidationError):
            create_invitation(
                company=self.company,
                email="employee@example.com",
                role_ids=[self.company_admin_role.id],
                invited_by=self.inviter,
            )

        self.assertFalse(Invitation.objects.exists())

    def test_accept_invitation_creates_membership_with_all_roles(self):
        invitation, raw_token = create_invitation(
            company=self.company,
            email=self.invited_user.email,
            role_ids=[
                self.employee_role.id,
                self.manager_role.id,
            ],
            invited_by=self.inviter,
        )

        membership = accept_invitation(
            raw_token=raw_token,
            user=self.invited_user,
        )

        self.assertEqual(
            membership.user,
            self.invited_user,
        )

        self.assertEqual(
            membership.company,
            self.company,
        )

        self.assertEqual(
            membership.status,
            CompanyMembership.Status.ACTIVE,
        )

        self.assertEqual(
            membership.role_assignments.count(),
            2,
        )

        self.assertEqual(
            set(
                membership.role_assignments.values_list(
                    "role_id",
                    flat=True,
                )
            ),
            {
                self.employee_role.id,
                self.manager_role.id,
            },
        )

        invitation.refresh_from_db()

        self.assertEqual(
            invitation.status,
            Invitation.Status.ACCEPTED,
        )

        self.assertIsNotNone(invitation.accepted_at)

    def test_accept_invitation_rejects_wrong_email(self):
        invitation, raw_token = create_invitation(
            company=self.company,
            email="another@example.com",
            role_ids=[self.employee_role.id],
            invited_by=self.inviter,
        )

        with self.assertRaises(ValidationError):
            accept_invitation(
                raw_token=raw_token,
                user=self.invited_user,
            )

        invitation.refresh_from_db()

        self.assertEqual(
            invitation.status,
            Invitation.Status.PENDING,
        )

        self.assertFalse(
            CompanyMembership.objects.filter(
                user=self.invited_user,
                company=self.company,
            ).exists()
        )

    def test_accept_invitation_rejects_unverified_user(self):
        unverified_user = User.objects.create_user(
            email="unverified@example.com",
            password="StrongPassword123!",
            is_active=True,
        )

        invitation, raw_token = create_invitation(
            company=self.company,
            email=unverified_user.email,
            role_ids=[self.employee_role.id],
            invited_by=self.inviter,
        )

        with self.assertRaises(ValidationError):
            accept_invitation(
                raw_token=raw_token,
                user=unverified_user,
            )

        self.assertFalse(
            CompanyMembership.objects.filter(
                user=unverified_user,
                company=self.company,
            ).exists()
        )

    def test_accept_invitation_rejects_expired_token(self):
        invitation, raw_token = create_invitation(
            company=self.company,
            email=self.invited_user.email,
            role_ids=[self.employee_role.id],
            invited_by=self.inviter,
        )

        invitation.expires_at = (
            timezone.now() - timedelta(days=1)
        )
        invitation.save(update_fields=["expires_at"])

        with self.assertRaises(ValidationError):
            accept_invitation(
                raw_token=raw_token,
                user=self.invited_user,
            )

        invitation.refresh_from_db()

        self.assertEqual(
            invitation.status,
            Invitation.Status.EXPIRED,
        )

        self.assertFalse(
            CompanyMembership.objects.filter(
                user=self.invited_user,
                company=self.company,
            ).exists()
        )


# ============================================================
# Invitation API Tests
# ============================================================

class InvitationAPITests(APITestCase):

    def setUp(self):
        self.company = self.create_company("Company One")
        self.other_company = self.create_company("Company Two")

        self.admin_user = self.create_user(
            "admin@example.com",
        )

        self.member_user = self.create_user(
            "member@example.com",
        )

        self.invited_user = self.create_user(
            "employee@example.com",
            verified=True,
        )

        self.admin_membership = self.create_membership(
            self.admin_user,
            self.company,
        )

        self.member_membership = self.create_membership(
            self.member_user,
            self.company,
        )

        self.admin_role = self.create_role(
            self.company,
            "Company Admin",
            "company-admin",
            is_protected=True,
        )

        self.employee_role = self.create_role(
            self.company,
            "Employee",
            "employee",
        )

        self.manager_role = self.create_role(
            self.company,
            "HR Manager",
            "hr-manager",
        )

        self.assign_role(
            self.admin_membership,
            self.admin_role,
        )

        self.assign_role(
            self.member_membership,
            self.employee_role,
        )

        self.permissions = {
            codename: self.create_permission(codename)
            for codename in [
                "users.view",
                "users.invite",
                "roles.assign",
            ]
        }

        self.assign_permissions(
            self.admin_role,
            [
                "users.view",
                "users.invite",
                "roles.assign",
            ],
        )

        self.assign_permissions(
            self.employee_role,
            ["users.view"],
        )

        self.invitation_url = reverse(
            "invitations:company-invitations",
        )

        self.authenticate_as(self.admin_user)

    def create_user(self, email, verified=False):
        return User.objects.create_user(
            email=email,
            password="TestPassword123!",
            is_active=True,
            email_verified_at=(
                timezone.now() if verified else None
            ),
        )

    def create_company(self, name):
        email_prefix = name.lower().replace(" ", "")

        return Company.objects.create(
            name=name,
            industry="Technology",
            business_email=f"{email_prefix}@example.com",
            phone="1234567890",
            address_line_1="123 Test Street",
            city="Kochi",
            state="Kerala",
            postal_code="682001",
            country="India",
            status=Company.Status.ACTIVE,
        )

    def create_membership(self, user, company):
        return CompanyMembership.objects.create(
            user=user,
            company=company,
            status=CompanyMembership.Status.ACTIVE,
        )

    def create_role(
        self,
        company,
        name,
        slug,
        is_protected=False,
    ):
        return CompanyRole.objects.create(
            company=company,
            name=name,
            slug=slug,
            is_system=is_protected,
            is_protected=is_protected,
        )

    def create_permission(self, codename):
        return Permission.objects.create(
            codename=codename,
            name=codename.replace(".", " ").title(),
            module_key="core",
            source=Permission.Source.CORE,
            is_active=True,
        )

    def assign_role(self, membership, role):
        return MembershipRole.objects.create(
            membership=membership,
            role=role,
        )

    def assign_permissions(self, role, codenames):
        RolePermission.objects.bulk_create([
            RolePermission(
                role=role,
                permission=self.permissions[codename],
            )
            for codename in codenames
        ])

    def authenticate_as(self, user):
        refresh = RefreshToken.for_user(user)
        refresh["company_id"] = self.company.pk

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh.access_token}"
        )

    def create_test_invitation(self, email):
        return create_invitation(
            company=self.company,
            email=email,
            role_ids=[self.employee_role.pk],
            invited_by=self.admin_user,
        )

    def test_company_admin_can_list_invitations(self):
        self.create_test_invitation(
            "employee@example.com",
        )

        response = self.client.get(self.invitation_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(len(response.data), 1)

        self.assertEqual(
            response.data[0]["email"],
            "employee@example.com",
        )

        self.assertEqual(
            response.data[0]["assigned_roles"][0]["role_slug"],
            "employee",
        )

    @patch("apps.invitations.controllers.management.send_invitation_email")
    def test_company_admin_can_create_invitation(self, mock_email):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                self.invitation_url,
                {
                    "email": "newemployee@example.com",
                    "role_ids": [
                        self.employee_role.pk,
                        self.manager_role.pk,
                    ],
                },
                format="json",
            )

        self.assertEqual(
            response.status_code,
            status.HTTP_201_CREATED,
        )

        invitation = Invitation.objects.get(
            email="newemployee@example.com",
        )

        self.assertEqual(
            invitation.role_assignments.count(),
            2,
        )

        self.assertEqual(
            len(response.data["invitation"]["assigned_roles"]),
            2,
        )

        mock_email.assert_called_once()

    def test_invitation_creation_requires_role_assignment_permission(self):
        self.assign_permissions(
            self.employee_role,
            ["users.invite"],
        )

        self.authenticate_as(self.member_user)

        response = self.client.post(
            self.invitation_url,
            {
                "email": "newemployee@example.com",
                "role_ids": [self.employee_role.pk],
            },
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.assertFalse(
            Invitation.objects.filter(
                email="newemployee@example.com",
            ).exists()
        )

    def test_user_without_users_view_cannot_list_invitations(self):
        RolePermission.objects.filter(
            role=self.employee_role,
            permission=self.permissions["users.view"],
        ).delete()

        self.authenticate_as(self.member_user)

        response = self.client.get(self.invitation_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    @patch("apps.invitations.services.management.send_invitation_email")
    def test_company_admin_can_resend_invitation(self, mock_email):
        invitation, _ = self.create_test_invitation(
            "employee@example.com",
        )

        url = reverse(
            "invitations:resend-invitation",
            kwargs={"invitation_id": invitation.id},
        )

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        invitation.refresh_from_db()

        self.assertEqual(
            invitation.resend_count,
            1,
        )

        mock_email.assert_called_once()

    def test_resend_requires_only_users_invite(self):
        self.assign_permissions(
            self.employee_role,
            ["users.invite"],
        )

        invitation, _ = self.create_test_invitation(
            "employee@example.com",
        )

        self.authenticate_as(self.member_user)

        url = reverse(
            "invitations:resend-invitation",
            kwargs={"invitation_id": invitation.id},
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_company_admin_can_revoke_invitation(self):
        invitation, _ = self.create_test_invitation(
            "employee@example.com",
        )

        url = reverse(
            "invitations:revoke-invitation",
            kwargs={"invitation_id": invitation.id},
        )

        response = self.client.patch(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        invitation.refresh_from_db()

        self.assertEqual(
            invitation.status,
            Invitation.Status.REVOKED,
        )

    def test_validate_persists_expired_status_before_returning_error(self):
        invitation, raw_token = self.create_test_invitation("employee@example.com")
        invitation.expires_at = timezone.now() - timedelta(minutes=1)
        invitation.save(update_fields=["expires_at"])
        self.client.credentials()

        response = self.client.get(
            reverse("invitations:validate-invitation"),
            {"token": raw_token},
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, ["This invitation has expired."])
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, Invitation.Status.EXPIRED)

    def test_revoke_persists_expired_status_before_returning_error(self):
        invitation, _ = self.create_test_invitation("employee@example.com")
        invitation.expires_at = timezone.now() - timedelta(minutes=1)
        invitation.save(update_fields=["expires_at"])

        response = self.client.patch(
            reverse("invitations:revoke-invitation", kwargs={"invitation_id": invitation.id})
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data, {"detail": "This invitation has expired."})
        invitation.refresh_from_db()
        self.assertEqual(invitation.status, Invitation.Status.EXPIRED)
        self.assertIsNone(invitation.revoked_at)

    def test_revoke_requires_users_invite(self):
        self.assign_permissions(
            self.employee_role,
            ["users.invite"],
        )

        invitation, _ = self.create_test_invitation(
            "employee@example.com",
        )

        self.authenticate_as(self.member_user)

        url = reverse(
            "invitations:revoke-invitation",
            kwargs={"invitation_id": invitation.id},
        )

        response = self.client.patch(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

    def test_user_cannot_resend_another_company_invitation(self):
        other_role = self.create_role(
            self.other_company,
            "Other Member",
            "other-member",
        )
        other_inviter = self.create_user("other-admin@example.com")
        self.create_membership(other_inviter, self.other_company)

        invitation, _ = create_invitation(
            company=self.other_company,
            email="employee@example.com",
            role_ids=[other_role.pk],
            invited_by=other_inviter,
        )

        url = reverse(
            "invitations:resend-invitation",
            kwargs={"invitation_id": invitation.id},
        )

        response = self.client.post(url)

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_authenticated_user_can_accept_invitation(self):
        invitation, raw_token = create_invitation(
            company=self.company,
            email=self.invited_user.email,
            role_ids=[
                self.employee_role.pk,
                self.manager_role.pk,
            ],
            invited_by=self.admin_user,
        )

        self.authenticate_as(self.invited_user)

        response = self.client.post(
            reverse("invitations:accept-invitation"),
            {"token": raw_token},
            format="json",
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        membership = CompanyMembership.objects.get(
            user=self.invited_user,
            company=self.company,
        )

        self.assertEqual(
            membership.role_assignments.count(),
            2,
        )

        returned_role_slugs = {
            role["slug"]
            for role in response.data["membership"]["roles"]
        }

        self.assertEqual(
            returned_role_slugs,
            {"employee", "hr-manager"},
        )

        invitation.refresh_from_db()

        self.assertEqual(
            invitation.status,
            Invitation.Status.ACCEPTED,
        )
