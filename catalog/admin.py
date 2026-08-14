from django.contrib import admin
from .models import Supplier, Product, StockMovement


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
