from decimal import Decimal
from django.db import models, transaction
from django.utils import timezone
from catalog.models import Product, StockMovement


class Sale(models.Model):
    class Status(models.TextChoices):
        DRAFT     = "DRAFT",     "Draft (not counted yet)"
        COMPLETED = "COMPLETED", "Completed (updates stock & money)"

    class Payment(models.TextChoices):
        CASH     = "CASH",     "Cash"
        TRANSFER = "TRANSFER", "Bank / mobile transfer"
        OTHER    = "OTHER",    "Other"

    number         = models.CharField(max_length=20, unique=True, blank=True, default="", editable=False)
    date           = models.DateField(default=timezone.localdate)
    status         = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    payment_method = models.CharField(max_length=10, choices=Payment.choices, default=Payment.CASH)
    customer_email = models.EmailField(blank=True, help_text="Optional — for emailed receipts later")

    total_amount   = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)
    total_cost     = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)

    is_posted      = models.BooleanField(default=False, editable=False)
    note           = models.TextField(blank=True)
    created_at     = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return self.number or "Sale"

    @staticmethod
    def _next_number():
        last = Sale.objects.exclude(number="").order_by("-number").first()
        n = 1
        if last and last.number.startswith("SO-"):
            try:
                n = int(last.number.split("-")[1]) + 1
            except (IndexError, ValueError):
                n = Sale.objects.count() + 1
        return f"SO-{n:06d}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = self._next_number()
        super().save(*args, **kwargs)

    @property
    def profit(self):
        return self.total_amount - self.total_cost

    def recalculate_totals(self):
        amount = Decimal("0")
        cost = Decimal("0")
        for l in self.lines.all():
            amount += l.line_total
            cost += l.line_cost
        self.total_amount = amount
        self.total_cost = cost

    def post_stock(self):
        if self.is_posted or self.status != self.Status.COMPLETED:
            return
        shortages = [l.product.sku for l in self.lines.select_related("product")
                     if l.quantity > l.product.stock_quantity]
        if shortages:
            raise ValueError("Not enough stock for: " + ", ".join(shortages))
        with transaction.atomic():
            for line in self.lines.select_related("product"):
                product = line.product
                product.stock_quantity = product.stock_quantity - line.quantity
                product.save(update_fields=["stock_quantity", "updated_at"])
                StockMovement.objects.create(
                    product=product,
                    kind=StockMovement.Kind.OUT,
                    quantity=-line.quantity,
                    unit_cost=line.unit_cost,
                    reference=f"Sale {self.number}",
                )
            self.is_posted = True
            self.save(update_fields=["is_posted"])


class SaleLine(models.Model):
    sale       = models.ForeignKey(Sale, on_delete=models.CASCADE, related_name="lines")
    product    = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="sale_lines")
    quantity   = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=0,
                                     help_text="Selling price per unit. Leave 0 to use the product's price.")
    unit_cost  = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False,
                                     help_text="Cost at time of sale (filled automatically)")

    def __str__(self):
        return f"{self.quantity} × {self.product.sku}"

    @property
    def line_total(self):
        return self.quantity * self.unit_price

    @property
    def line_cost(self):
        return self.quantity * self.unit_cost


def _reverse_sale(sale):
    """Undo a completed sale: put stock back and record the reversal."""
    if not sale.is_posted:
        return False
    with transaction.atomic():
        for line in sale.lines.select_related("product"):
            product = line.product
            product.stock_quantity = product.stock_quantity + line.quantity
            product.save(update_fields=["stock_quantity", "updated_at"])
            StockMovement.objects.create(
                product=product,
                kind=StockMovement.Kind.ADJUST,
                quantity=line.quantity,
                unit_cost=line.unit_cost,
                reference=f"Reversal of {sale.number}",
            )
        sale.is_posted = False
        sale.status = Sale.Status.DRAFT
        sale.save(update_fields=["is_posted", "status"])
    return True
