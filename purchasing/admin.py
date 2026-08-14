from django.contrib import admin, messages
from .models import Purchase, PurchaseLine, _reverse_purchase


class PurchaseLineInline(admin.TabularInline):
    model = PurchaseLine
    extra = 1
    autocomplete_fields = ["product"]

    def _locked(self, obj):
        return obj is not None and obj.is_posted

    def has_add_permission(self, request, obj=None):
        return not self._locked(obj) and super().has_add_permission(request, obj)

    def has_change_permission(self, request, obj=None):
        return not self._locked(obj) and super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        return not self._locked(obj)


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display        = ["number", "date", "supplier", "status", "total_cost", "amount_paid", "amount_owed_display", "is_posted"]
    list_filter         = ["status", "is_posted", "supplier"]
    search_fields       = ["number", "reference", "supplier__name"]
    autocomplete_fields = ["supplier"]
    inlines             = [PurchaseLineInline]
    actions             = ["reverse_purchases"]

    def get_readonly_fields(self, request, obj=None):
        base = ["number", "total_cost", "amount_owed_display", "is_posted"]
        if obj is not None and obj.is_posted:
            return base + ["supplier", "date", "reference", "status"]
        return base

    @admin.display(description="Amount owed")
    def amount_owed_display(self, obj):
        return obj.amount_owed

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        purchase = form.instance
        purchase.recalculate_total()
        purchase.save(update_fields=["total_cost"])
        purchase.post_stock()

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_posted:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Reverse selected purchases (undo stock, back to Draft)")
    def reverse_purchases(self, request, queryset):
        done = 0
        for purchase in queryset:
            if _reverse_purchase(purchase):
                done += 1
        if done:
            messages.success(request, f"Reversed {done} purchase(s). Stock pulled back; they are now editable Drafts again.")
        else:
            messages.info(request, "Nothing to reverse (only received purchases can be reversed).")
