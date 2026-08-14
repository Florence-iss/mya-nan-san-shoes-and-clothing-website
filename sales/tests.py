from decimal import Decimal
from django.test import TestCase
from catalog.models import Supplier, Product, StockMovement
from purchasing.models import Purchase, PurchaseLine
from sales.models import Sale, SaleLine, _reverse_sale


class SalesEngineTests(TestCase):
    def setUp(self):
        self.supplier = Supplier.objects.create(name="Test Supplier")
        self.product = Product.objects.create(
            sku="TEST-01", name="Test Shoe",
            selling_price=Decimal("15000"),
            average_cost=Decimal("0"), stock_quantity=0,
        )
        self._receive(10, 8000)   # stock 10, average cost 8000

    def _receive(self, qty, unit_cost):
        purchase = Purchase.objects.create(
            supplier=self.supplier, status=Purchase.Status.RECEIVED)
        PurchaseLine.objects.create(
            purchase=purchase, product=self.product,
            quantity=qty, unit_cost=Decimal(str(unit_cost)))
        purchase.recalculate_total()
        purchase.save()
        purchase.post_stock()
        self.product.refresh_from_db()

    def _make_sale(self, qty, unit_price, unit_cost):
        sale = Sale.objects.create(status=Sale.Status.COMPLETED)
        SaleLine.objects.create(
            sale=sale, product=self.product, quantity=qty,
            unit_price=Decimal(str(unit_price)),
            unit_cost=Decimal(str(unit_cost)))
        sale.recalculate_totals()
        sale.save()
        return sale

    def test_sale_lowers_stock_and_computes_profit(self):
        sale = self._make_sale(2, 15000, 8000)
        sale.post_stock()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 8)
        self.assertEqual(sale.total_amount, Decimal("30000.00"))
        self.assertEqual(sale.total_cost, Decimal("16000.00"))
        self.assertEqual(sale.profit, Decimal("14000.00"))

    def test_bargained_price_reduces_profit(self):
        sale = self._make_sale(1, 13000, 8000)   # haggled down to 13000
        sale.post_stock()
        self.assertEqual(sale.profit, Decimal("5000.00"))

    def test_cannot_oversell(self):
        sale = self._make_sale(15, 15000, 8000)  # only 10 in stock
        with self.assertRaises(ValueError):
            sale.post_stock()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)   # unchanged
        self.assertFalse(sale.is_posted)

    def test_sale_writes_stock_movement_out(self):
        sale = self._make_sale(2, 15000, 8000)
        sale.post_stock()
        move = StockMovement.objects.filter(
            product=self.product, kind=StockMovement.Kind.OUT).first()
        self.assertIsNotNone(move)
        self.assertEqual(move.quantity, -2)

    def test_reversing_sale_restores_stock(self):
        sale = self._make_sale(2, 15000, 8000)
        sale.post_stock()
        _reverse_sale(sale)
        self.product.refresh_from_db()
        sale.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertFalse(sale.is_posted)
        self.assertEqual(sale.status, Sale.Status.DRAFT)

    def test_sale_auto_numbering(self):
        s1 = self._make_sale(1, 15000, 8000)
        s2 = self._make_sale(1, 15000, 8000)
        self.assertEqual(s1.number, "SO-000001")
        self.assertEqual(s2.number, "SO-000002")
