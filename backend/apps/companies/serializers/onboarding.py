
import re
from apps.companies.models import Company
from rest_framework import serializers



class CompanyOnboardingSetupSerializer(serializers.Serializer):
    INDUSTRY_CHOICES = [
    "Manufacturing",
    "Retail & Wholesale",
    "Trading & Distribution",
    "Services & Professional Services",
    "Other",
]

    name = serializers.CharField(max_length=255)
    industry = serializers.CharField(max_length=100)
    company_size = serializers.ChoiceField(
                choices=Company.CompanySize.choices,
                required=True,
        )
    business_email = serializers.EmailField(read_only=True)
    phone = serializers.CharField(max_length=30)

    address_line_1 = serializers.CharField(max_length=255)
    address_line_2 = serializers.CharField(
        max_length=255,
        required=False,
        allow_blank=True,
        default="",
    )

    city = serializers.CharField(max_length=100)
    state = serializers.CharField(max_length=100)

    postal_code = serializers.CharField(max_length=20)

    # Country is fixed to India.
    country = serializers.CharField(
        required=False,
        default="India",
    )

    website = serializers.URLField(
        max_length=255,
        required=False,
        allow_blank=True,
        default="",
    )

    
    def validate_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Company name is required."
            )

        return value

    def validate_industry(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Industry is required."
            )

        return value

    def validate_company_size(self, value):
        if value not in Company.CompanySize.values:
            raise serializers.ValidationError(
                "Please select a valid company size."
            )
        return value

    
    def validate_phone(self, value):
        value = value.strip()

        # Allow optional +91, spaces, hyphens and parentheses.
        if not re.fullmatch(r"\+?[\d\s()-]+", value):
            raise serializers.ValidationError(
                "Enter a valid Indian mobile number."
            )

        digits = re.sub(r"\D", "", value)

        # Remove the Indian country code if supplied.
        if len(digits) == 12 and digits.startswith("91"):
            digits = digits[2:]

        if not re.fullmatch(r"[6-9]\d{9}", digits):
            raise serializers.ValidationError(
                "Enter a valid 10-digit Indian mobile number."
            )

        # Store every number in a consistent international format.
        return f"+91{digits}"

    def validate_address_line_1(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Address line 1 is required."
            )

        return value

    def validate_address_line_2(self, value):
        return value.strip()

    def validate_city(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "City is required."
            )

        return value

    def validate_state(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "State is required."
            )

        return value

    def validate_postal_code(self, value):
        value = value.strip()

        if not re.fullmatch(r"[1-9]\d{5}", value):
            raise serializers.ValidationError(
                "Enter a valid 6-digit Indian PIN code."
            )

        return value

    def validate_country(self, value):
        if value.strip().lower() != "india":
            raise serializers.ValidationError(
                "Country must be India."
            )

        return "India"

    def validate_website(self, value):
        return value.strip()

    def validate_industry(self, value):
        value = value.strip()

        if value not in self.INDUSTRY_CHOICES:
            raise serializers.ValidationError(
                "Please select a valid industry."
            )

        return value

