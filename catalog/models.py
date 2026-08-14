from django.db import models


class Supplier(models.Model):
    class PaymentTerms(models.TextChoices):
        ON_DELIVERY = "COD",    "Cash on delivery"
        CREDIT      = "CREDIT", "Credit (pay later)"
        MIXED       = "MIXED",  "Mixed / varies"

    name          = models.CharField(max_length=120)
    phone         = models.CharField(max_length=40, blank=True)
    address       = models.TextField(blank=True)
    payment_terms = models.CharField(max_length=10, choices=PaymentTerms.choices, default=PaymentTerms.CREDIT)
    note          = models.TextField(blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)
    updated_at    = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(models.Model):
    class Category(models.TextChoices):
        SHOES     = "SHOES",     "Shoes"
        CLOTHING  = "CLOTHING",  "Clothing"
        UNDERWEAR = "UNDERWEAR", "Underwear"
        ACCESSORY = "ACCESSORY", "Accessory"
        OTHER     = "OTHER",     "Other"

    class Segment(models.TextChoices):
        WOMEN  = "WOMEN",  "Women"
        MEN    = "MEN",    "Men"
        KIDS   = "KIDS",   "Kids / Babies"
        UNISEX = "UNISEX", "Unisex"

    sku       = models.CharField("SKU / code", max_length=40, unique=True)
    name      = models.CharField(max_length=120)
    category  = models.CharField(max_length=10, choices=Category.choices, default=Category.SHOES)
    segment   = models.CharField(max_length=10, choices=Segment.choices, default=Segment.UNISEX)
    size      = models.CharField(max_length=20, blank=True)
    color     = models.CharField(max_length=30, blank=True)

    supplier  = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="products",
        null=True,
        blank=True,
    )

    selling_price  = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    average_cost   = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    stock_quantity = models.IntegerField(default=0)

    is_active  = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["category", "segment", "name"]

    def __str__(self):
        return f"{self.sku} — {self.name}"


class StockMovement(models.Model):
    class Kind(models.TextChoices):
        IN     = "IN",     "Stock in (received)"
        OUT    = "OUT",    "Stock out (sold)"
        ADJUST = "ADJUST", "Adjustment"

    product    = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    kind       = models.CharField(max_length=10, choices=Kind.choices)
    quantity   = models.IntegerField(help_text="Positive for stock in, negative for stock out")
    unit_cost  = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    reference  = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.get_kind_display()} · {self.quantity} × {self.product.sku}"
