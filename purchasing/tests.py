from decimal import Decimal
from django.test import TestCase
from catalog.models import Supplier, Product, StockMovement
from purchasing.models import Purchase, PurchaseLine, _reverse_purchase


class PurchasingEngineTests(TestCase):
    def setUp(self):
        self.supplier = Supplier.objects.create(name="Test Supplier")
        self.product = Product.objects.create(
            sku="TEST-01", name="Test Shoe",
            selling_price=Decimal("15000"),
            average_cost=Decimal("0"), stock_quantity=0,
        )

    def _receive(self, qty, unit_cost, amount_paid=0):
        purchase = Purchase.objects.create(
            supplier=self.supplier,
            status=Purchase.Status.RECEIVED,
            amount_paid=Decimal(str(amount_paid)),
        )
        PurchaseLine.objects.create(
            purchase=purchase, product=self.product,
            quantity=qty, unit_cost=Decimal(str(unit_cost)),
        )
        purchase.recalculate_total()
        purchase.save()
        purchase.post_stock()
        return purchase

    def test_receiving_updates_stock_and_average_cost(self):
        self._receive(10, 8000)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)
        self.assertEqual(self.product.average_cost, Decimal("8000.00"))

    def test_weighted_average_blends_two_receipts(self):
        self._receive(10, 8000)     # 10 @ 8000
        self._receive(10, 12000)    # + 10 @ 12000  ->  avg should be 10000
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 20)
        self.assertEqual(self.product.average_cost, Decimal("10000.00"))

    def test_amount_owed_is_total_minus_paid(self):
        purchase = self._receive(10, 8000, amount_paid=50000)
        self.assertEqual(purchase.total_cost, Decimal("80000.00"))
        self.assertEqual(purchase.amount_owed, Decimal("30000.00"))

    def test_receiving_writes_stock_movement(self):
        self._receive(10, 8000)
        move = StockMovement.objects.filter(
            product=self.product, kind=StockMovement.Kind.IN).first()
        self.assertIsNotNone(move)
        self.assertEqual(move.quantity, 10)

    def test_double_posting_is_blocked(self):
        purchase = self._receive(10, 8000)
        purchase.post_stock()   # try to apply a second time
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 10)   # not 20

    def test_reversing_purchase_restores_stock(self):
        purchase = self._receive(10, 8000)
        _reverse_purchase(purchase)
        self.product.refresh_from_db()
        purchase.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 0)
        self.assertFalse(purchase.is_posted)
        self.assertEqual(purchase.status, Purchase.Status.DRAFT)

    def test_purchase_auto_numbering(self):
        p1 = self._receive(1, 8000)
        p2 = self._receive(1, 8000)
        self.assertEqual(p1.number, "PO-000001")
        self.assertEqual(p2.number, "PO-000002")
