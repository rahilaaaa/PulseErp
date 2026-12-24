
from rest_framework import serializers


class ModuleKeyActionSerializer(serializers.Serializer):
    module_key = serializers.SlugField(
        max_length=100,
        required=True,
    )


class InstallCompanyModuleSerializer(ModuleKeyActionSerializer):
    pass


class UninstallCompanyModuleSerializer(ModuleKeyActionSerializer):
    pass


class EnableCompanyModuleSerializer(ModuleKeyActionSerializer):
    pass


class DisableCompanyModuleSerializer(ModuleKeyActionSerializer):
    pass


class CompanyModuleSerializer(serializers.Serializer):
    module_key = serializers.CharField()
    status = serializers.CharField()
    is_enabled = serializers.BooleanField()
    installed_at = serializers.DateTimeField()
    uninstalled_at = serializers.DateTimeField(allow_null=True)


class AvailableModuleSerializer(serializers.Serializer):
    key = serializers.CharField()
    name = serializers.CharField()
    version = serializers.CharField(allow_blank=True)
    description = serializers.CharField(allow_blank=True)

    status = serializers.CharField()
    is_registered = serializers.BooleanField()
    requires_subscription = serializers.BooleanField()

    monthly_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        allow_null=True,
    )
    yearly_price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        allow_null=True,
    )
    currency = serializers.CharField(
        allow_null=True,
        allow_blank=True,
    )

    installation_status = serializers.ChoiceField(
        choices=[
            "installed",
            "uninstalled",
            "not_installed",
        ],
    )

    is_enabled = serializers.BooleanField()
    can_install = serializers.BooleanField()
    can_enable = serializers.BooleanField()
    can_disable = serializers.BooleanField()
    can_access = serializers.BooleanField()
