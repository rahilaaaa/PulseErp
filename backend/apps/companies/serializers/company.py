
from rest_framework import serializers
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from apps.companies.models import Company


class CompanyProfileSerializer(serializers.ModelSerializer):
    business_email = serializers.EmailField(read_only=True)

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
            "timezone",
            "website",
            "status",
            "onboarding_completed",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "business_email",
            "status",
            "onboarding_completed",
            "created_at",
            "updated_at",
        ]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Company name cannot be empty."
            )
        return value

    def validate_industry(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Industry cannot be empty."
            )
        return value

    def validate_company_size(self, value):
        if value not in Company.CompanySize.values:
            raise serializers.ValidationError(
                "Select a valid company size."
            )
        return value

    def validate_phone(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Phone number cannot be empty."
            )
        return value

    def validate_address_line_1(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Address line 1 cannot be empty."
            )
        return value

    def validate_city(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("City cannot be empty.")
        return value

    def validate_state(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("State cannot be empty.")
        return value

    def validate_postal_code(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(
                "Postal code cannot be empty."
            )
        return value

    def validate_country(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Country cannot be empty.")
        return value

    def validate_timezone(self, value):
        value = value.strip()
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise serializers.ValidationError(
                "Enter a valid IANA timezone identifier."
            ) from exc
        return value
