from django.contrib import admin

from .models import AICompanyAccess


@admin.register(AICompanyAccess)
class AICompanyAccessAdmin(admin.ModelAdmin):
    list_display = ("company_id", "enabled", "monthly_budget_usd")
