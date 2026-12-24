
from django.db import models


class Company(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACTIVE = "active", "Active"
        SUSPENDED = "suspended", "Suspended"

    class CompanySize(models.TextChoices):
        SIZE_1_10 = "1-10", "1–10 employees"
        SIZE_11_50 = "11-50", "11–50 employees"
        SIZE_51_200 = "51-200", "51–200 employees"
        SIZE_201_500 = "201-500", "201–500 employees"
        SIZE_501_1000 = "501-1000", "501–1,000 employees"
        SIZE_1001_5000 = "1001-5000", "1,001–5,000 employees"
        SIZE_5000_PLUS = "5000+", "5,000+ employees"

    name = models.CharField(max_length=255)
    industry = models.CharField(max_length=100)
    company_size = models.CharField(
        max_length=20,
        choices=CompanySize.choices,
        blank=True,
        default="",
    )
    business_email = models.EmailField()
    phone = models.CharField(max_length=30)

    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    country = models.CharField(max_length=100)

    timezone = models.CharField(
        max_length=64,
        default="UTC",
        help_text="IANA timezone used for company-local dates and schedules.",
    )

    website = models.URLField(max_length=255, blank=True)

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )

    onboarding_completed = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "companies"
        ordering = ["name"]

    def __str__(self):
        return self.name
