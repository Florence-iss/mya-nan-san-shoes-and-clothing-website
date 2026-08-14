from decimal import Decimal
from django.db import models, transaction
from django.utils import timezone
from catalog.models import Supplier, Product, StockMovement


class Purchase(models.Model):
    class Status(models.TextChoices):
        DRAFT    = "DRAFT",    "Draft (not received yet)"
        RECEIVED = "RECEIVED", "Received (updates stock)"

    number      = models.CharField(max_length=20, unique=True, blank=True, default="", editable=False)
    supplier    = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchases")
    date        = models.DateField(default=timezone.localdate)
    reference   = models.CharField(max_length=60, blank=True, help_text="Supplier's invoice or delivery note number (optional)")
    status      = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)

    total_cost  = models.DecimalField(max_digits=14, decimal_places=2, default=0, editable=False)
    amount_paid = models.DecimalField(max_digits=14, decimal_places=2, default=0,
                                      help_text="How much you have paid so far. The rest is owed.")

    is_posted   = models.BooleanField(default=False, editable=False)
    note        = models.TextField(blank=True)
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]

    def __str__(self):
        return f"{self.number or 'Purchase'} — {self.supplier}"

    @staticmethod
    def _next_number():
        last = Purchase.objects.exclude(number="").order_by("-number").first()
        n = 1
        if last and last.number.startswith("PO-"):
            try:
                n = int(last.number.split("-")[1]) + 1
            except (IndexError, ValueError):
                n = Purchase.objects.count() + 1
        return f"PO-{n:06d}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = self._next_number()
        super().save(*args, **kwargs)

    @property
    def amount_owed(self):
        return self.total_cost - self.amount_paid

    def recalculate_total(self):
        self.total_cost = sum((l.line_total for l in self.lines.all()), Decimal("0"))

    def post_stock(self):
        if self.is_posted or self.status != self.Status.RECEIVED:
            return
        with transaction.atomic():
            for line in self.lines.select_related("product"):
                product = line.product
                old_qty = product.stock_quantity
                old_avg = product.average_cost
                new_qty = old_qty + line.quantity
                if new_qty > 0:
                    product.average_cost = (
                        (old_qty * old_avg) + (line.quantity * line.unit_cost)
                    ) / new_qty
                product.stock_quantity = new_qty
                product.save(update_fields=["average_cost", "stock_quantity", "updated_at"])
                StockMovement.objects.create(
                    product=product,
                    kind=StockMovement.Kind.IN,
                    quantity=line.quantity,
                    unit_cost=line.unit_cost,
                    reference=f"Purchase {self.number}",
                )
            self.is_posted = True
            self.save(update_fields=["is_posted"])


class PurchaseLine(models.Model):
    purchase  = models.ForeignKey(Purchase, on_delete=models.CASCADE, related_name="lines")
    product   = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="purchase_lines")
    quantity  = models.PositiveIntegerField()
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, help_text="Cost per unit from the supplier")

    def __str__(self):
        return f"{self.quantity} × {self.product.sku}"

    @property
    def line_total(self):
        return self.quantity * self.unit_cost


def _reverse_purchase(purchase):
    """Undo a posted purchase: pull stock back down and record the reversal."""
    if not purchase.is_posted:
        return False
    with transaction.atomic():
        for line in purchase.lines.select_related("product"):
            product = line.product
            product.stock_quantity = product.stock_quantity - line.quantity
            product.save(update_fields=["stock_quantity", "updated_at"])
            StockMovement.objects.create(
                product=product,
                kind=StockMovement.Kind.ADJUST,
                quantity=-line.quantity,
                unit_cost=line.unit_cost,
                reference=f"Reversal of {purchase.number}",
            )
        purchase.is_posted = False
        purchase.status = Purchase.Status.DRAFT
        purchase.save(update_fields=["is_posted", "status"])
    return True
