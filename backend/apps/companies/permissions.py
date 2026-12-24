
from apps.authorization.permissions import HasCompanyPermission


class CanManageCompany(HasCompanyPermission):
    """
    Only company members with company.settings.update
    can modify company details.
    """

    message = "You do not have permission to update company settings."

    permission_codename = "company.settings.update"


class CanViewCompanyProfile(HasCompanyPermission):
    """
    Only company members with company.settings.view can read the full
    company profile (contact details, address and other profile fields).
    """

    message = "You do not have permission to view company details."

    permission_codename = "company.settings.view"
