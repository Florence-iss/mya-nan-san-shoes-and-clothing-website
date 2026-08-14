from django.contrib import admin, messages
from .models import Sale, SaleLine, _reverse_sale


class SaleLineInline(admin.TabularInline):
    model = SaleLine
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


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display  = ["number", "date", "status", "payment_method", "total_amount", "total_cost", "profit_display", "is_posted"]
    list_filter   = ["status", "is_posted", "payment_method"]
    search_fields = ["number", "customer_email"]
    inlines       = [SaleLineInline]
    actions       = ["reverse_sales"]

    def get_readonly_fields(self, request, obj=None):
        base = ["number", "total_amount", "total_cost", "profit_display", "is_posted"]
        if obj is not None and obj.is_posted:
            return base + ["date", "status", "payment_method", "customer_email"]
        return base

    @admin.display(description="Profit")
    def profit_display(self, obj):
        return obj.profit

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        sale = form.instance
        for line in sale.lines.select_related("product"):
            changed = False
            if not line.unit_price:
                line.unit_price = line.product.selling_price
                changed = True
            if not line.unit_cost:
                line.unit_cost = line.product.average_cost
                changed = True
            if changed:
                line.save(update_fields=["unit_price", "unit_cost"])
        sale.recalculate_totals()
        sale.save(update_fields=["total_amount", "total_cost"])
        try:
            sale.post_stock()
        except ValueError as e:
            sale.status = Sale.Status.DRAFT
            sale.save(update_fields=["status"])
            messages.error(request, f"Kept as Draft — {e}. Lower the quantity or receive more stock, then complete it.")

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_posted:
            return False
        return super().has_delete_permission(request, obj)

    @admin.action(description="Reverse selected sales (put stock back, to Draft)")
    def reverse_sales(self, request, queryset):
        done = sum(1 for s in queryset if _reverse_sale(s))
        if done:
            messages.success(request, f"Reversed {done} sale(s). Stock restored; they are editable Drafts again.")
        else:
            messages.info(request, "Nothing to reverse (only completed sales can be reversed).")
