from decimal import Decimal
from datetime import date
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render
from django.db.models import Sum, F
from django.utils import timezone

from sales.models import Sale, SaleLine
from purchasing.models import Purchase
from finance.models import CashEntry, Loan
from catalog.models import Product


@staff_member_required
def dashboard(request):
    today = timezone.localdate()
    start = today.replace(day=1)

    # --- This month's sales (completed only) ---
    sales_qs = Sale.objects.filter(status=Sale.Status.COMPLETED, date__gte=start, date__lte=today)
    revenue = sales_qs.aggregate(s=Sum("total_amount"))["s"] or Decimal("0")
    cogs    = sales_qs.aggregate(s=Sum("total_cost"))["s"] or Decimal("0")
    gross_profit = revenue - cogs

    # --- This month's operating expenses ---
    expenses = (CashEntry.objects
                .filter(date__gte=start, date__lte=today,
                        category__in=CashEntry.OPERATING_EXPENSES)
                .aggregate(s=Sum("amount"))["s"] or Decimal("0"))
    net_profit = gross_profit - expenses

    # --- What you owe suppliers (unpaid across all received purchases) ---
    owed_suppliers = Decimal("0")
    for p in Purchase.objects.filter(is_posted=True):
        owed_suppliers += p.amount_owed

    # --- What you owe on loans ---
    owed_loans = sum((l.balance for l in Loan.objects.filter(is_active=True)), Decimal("0"))

    # --- Stock alerts ---
    out_of_stock = Product.objects.filter(is_active=True, stock_quantity__lte=0).count()
    low_stock    = Product.objects.filter(is_active=True, stock_quantity__gt=0, stock_quantity__lte=3).count()
    stock_value  = (Product.objects.filter(is_active=True)
                    .aggregate(v=Sum(F("stock_quantity") * F("average_cost")))["v"] or Decimal("0"))

    # --- Counts ---
    sales_count    = sales_qs.count()
    purchase_count = Purchase.objects.filter(date__gte=start, date__lte=today).count()

    alert_products = (Product.objects.filter(is_active=True, stock_quantity__lte=3)
                      .order_by('stock_quantity')[:15])

    context = {
        "month_label": start.strftime("%B %Y"),
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gross_profit,
        "expenses": expenses,
        "net_profit": net_profit,
        "owed_suppliers": owed_suppliers,
        "owed_loans": owed_loans,
        "out_of_stock": out_of_stock,
        "low_stock": low_stock,
        "stock_value": stock_value,
        "sales_count": sales_count,
        "purchase_count": purchase_count,
        "alert_products": alert_products,
    }
    return render(request, "dashboard.html", context)
