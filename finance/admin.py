from django.contrib import admin
from .models import Loan, CashEntry


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display  = ["lender", "principal", "total_repaid_display", "balance_display", "interest_rate", "date_taken", "is_active"]
    search_fields = ["lender", "note"]
    list_filter   = ["is_active"]

    @admin.display(description="Repaid")
    def total_repaid_display(self, obj):
        return obj.total_repaid

    @admin.display(description="Balance owed")
    def balance_display(self, obj):
        return obj.balance


@admin.register(CashEntry)
class CashEntryAdmin(admin.ModelAdmin):
    list_display        = ["date", "category", "direction_display", "amount", "description"]
    list_filter         = ["category", "date"]
    search_fields       = ["description"]
    date_hierarchy      = "date"
    autocomplete_fields = ["loan"]

    @admin.display(description="In/Out")
    def direction_display(self, obj):
        return obj.direction
