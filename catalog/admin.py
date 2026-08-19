from django.contrib import admin
from .models import Supplier, Product, StockMovement, StockAdjustment


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display  = ["name", "phone", "payment_terms"]
    search_fields = ["name", "phone", "address"]
    list_filter   = ["payment_terms"]
    fields        = ["name", "phone", "address", "payment_terms", "note"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display  = ["sku", "name", "category", "segment", "size", "color", "selling_price", "average_cost", "stock_quantity", "supplier"]
    search_fields = ["sku", "name"]
    list_filter   = ["category", "segment", "is_active", "supplier"]


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display    = ["created_at", "product", "kind", "quantity", "unit_cost", "reference"]
    list_filter     = ["kind"]
    search_fields   = ["product__sku", "product__name", "reference"]
    readonly_fields = ["created_at"]


@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display        = ["created_at", "product", "reason", "previous_qty", "counted_qty", "difference", "is_posted"]
    list_filter         = ["reason", "is_posted"]
    search_fields       = ["product__sku", "product__name", "note"]
    autocomplete_fields = ["product"]

    def get_readonly_fields(self, request, obj=None):
        base = ["previous_qty", "difference", "is_posted", "created_at"]
        if obj is not None and obj.is_posted:
            return base + ["product", "counted_qty", "reason", "note"]
        return base

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_posted:
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        obj.apply()
