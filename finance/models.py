from decimal import Decimal
from django.db import models
from django.utils import timezone


class Loan(models.Model):
    lender        = models.CharField(max_length=120)
    principal     = models.DecimalField(max_digits=14, decimal_places=2, help_text="Original amount borrowed")
    interest_rate = models.DecimalField(max_digits=6, decimal_places=2, default=0, help_text="Annual % — for your reference")
    date_taken    = models.DateField(default=timezone.localdate)
    is_active     = models.BooleanField(default=True)
    note          = models.TextField(blank=True)
    created_at    = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date_taken", "-id"]

    def __str__(self):
        return f"{self.lender} — {self.principal}"

    @property
    def total_repaid(self):
        agg = self.repayments.filter(category=CashEntry.Category.LOAN_REPAYMENT).aggregate(s=models.Sum("amount"))
        return agg["s"] or Decimal("0")

    @property
    def balance(self):
        return self.principal - self.total_repaid


class CashEntry(models.Model):
    class Category(models.TextChoices):
        RENT           = "RENT",           "Rent"
        WAGES          = "WAGES",          "Wages / salaries"
        UTILITIES      = "UTILITIES",      "Utilities (electricity, water)"
        TRANSPORT      = "TRANSPORT",      "Transport"
        OTHER_EXPENSE  = "OTHER_EXPENSE",  "Other expense"
        DRAWING        = "DRAWING",        "Owner drawing (personal)"
        LOAN_REPAYMENT = "LOAN_REPAYMENT", "Loan repayment"
        CAPITAL        = "CAPITAL",        "Owner capital (money in)"
        LOAN_RECEIVED  = "LOAN_RECEIVED",  "Loan received"
        OTHER_INCOME   = "OTHER_INCOME",   "Other income"

    IN_CATEGORIES      = {Category.CAPITAL, Category.LOAN_RECEIVED, Category.OTHER_INCOME}
    OPERATING_EXPENSES = {Category.RENT, Category.WAGES, Category.UTILITIES,
                          Category.TRANSPORT, Category.OTHER_EXPENSE}

    date        = models.DateField(default=timezone.localdate)
    category    = models.CharField(max_length=20, choices=Category.choices)
    amount      = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=200, blank=True)
    loan        = models.ForeignKey(Loan, on_delete=models.PROTECT, null=True, blank=True,
                                    related_name="repayments",
                                    help_text="Only for loan repayments — which loan?")
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date", "-id"]
        verbose_name = "Cash entry"
        verbose_name_plural = "Cash entries"

    def __str__(self):
        return f"{self.date} · {self.get_category_display()} · {self.amount}"

    @property
    def direction(self):
        return "IN" if self.category in self.IN_CATEGORIES else "OUT"

    @property
    def is_operating_expense(self):
        return self.category in self.OPERATING_EXPENSES

    @property
    def signed_amount(self):
        return self.amount if self.direction == "IN" else -self.amount
