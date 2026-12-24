
from rest_framework import serializers

from apps.companies.models import Company
from apps.company_modules.models import CompanyModule
from apps.plugin_manager.models import ModuleCatalog
from apps.billing.models import CompanyModuleSubscription


class CompanyOverviewSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()
    pending = serializers.IntegerField()
    suspended = serializers.IntegerField()


class UserOverviewSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    active = serializers.IntegerField()


class PlatformAdminOverviewSerializer(serializers.Serializer):
    companies = CompanyOverviewSerializer()
    users = UserOverviewSerializer()
    active_memberships = serializers.IntegerField()
    installed_modules = serializers.IntegerField()


class CompanyListSerializer(serializers.ModelSerializer):
    active_memberships_count = serializers.IntegerField(read_only=True)
    installed_modules_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Company
        fields = [
            "id",
            "name",
            "industry",
            "company_size",
            "business_email",
            "phone",
            "status",
            "onboarding_completed",
            "active_memberships_count",
            "installed_modules_count",
            "created_at",
        ]


class CompanyDetailSerializer(serializers.ModelSerializer):
    active_memberships_count = serializers.IntegerField(read_only=True)
    pending_memberships_count = serializers.IntegerField(read_only=True)
    installed_modules_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Company
        fields = [
            "id",
            "name",
            "industry",
            "company_size",
            "business_email",
            "phone",
            "address_line_1",
            "address_line_2",
            "city",
            "state",
            "postal_code",
            "country",
            "website",
            "status",
            "onboarding_completed",
            "active_memberships_count",
            "pending_memberships_count",
            "installed_modules_count",
            "created_at",
            "updated_at",
            
        ]
        read_only_fields = [
            "id",
            "status",
            "onboarding_completed",
            "created_at",
            "updated_at",
        ]


class PlatformAdminModuleSerializer(serializers.Serializer):
    key = serializers.CharField()
    name = serializers.CharField()
    version = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)
    status = serializers.ChoiceField(
        choices=ModuleCatalog.Status.choices
    )
    is_registered = serializers.BooleanField()
    installed_companies = serializers.IntegerField()
    uninstalled_companies = serializers.IntegerField()


class UpdateModuleStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(
        choices=ModuleCatalog.Status.choices
    )


class PlatformAdminModuleCompanySerializer(serializers.ModelSerializer):
    company_name = serializers.CharField(
        source="company.name",
        read_only=True,
    )
    industry = serializers.CharField(
        source="company.industry",
        read_only=True,
    )
    company_status = serializers.CharField(
        source="company.status",
        read_only=True,
    )
    business_email = serializers.EmailField(
        source="company.business_email",
        read_only=True,
    )
    subscription_status = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()

    def _subscription(self, obj):
        return (
            CompanyModuleSubscription.objects
            .filter(company_id=obj.company_id, module__key=obj.module_key)
            .prefetch_related("payments")
            .order_by("-created_at")
            .first()
        )

    def get_subscription_status(self, obj):
        subscription = self._subscription(obj)
        return subscription.status if subscription else "not_applicable"

    def get_payment_status(self, obj):
        subscription = self._subscription(obj)
        if subscription is None:
            return "not_applicable"
        payment = subscription.payments.order_by("-created_at").first()
        return payment.status if payment else "not_applicable"

    class Meta:
        model = CompanyModule
        fields = [
            "company_id",
            "company_name",
            "industry",
            "company_status",
            "business_email",
            "status",
            "installed_at",
            "subscription_status",
            "payment_status",
        ]
