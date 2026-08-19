from decimal import Decimal
from django.test import TestCase
from catalog.models import Product, StockMovement, StockAdjustment


class StockAdjustmentTests(TestCase):
    def setUp(self):
        self.product = Product.objects.create(
            sku="ADJ-01", name="Adjust Test",
            average_cost=Decimal("8000"), stock_quantity=8)

    def test_adjustment_downward(self):
        adj = StockAdjustment.objects.create(product=self.product, counted_qty=6)
        adj.apply()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 6)
        self.assertEqual(adj.difference, -2)
        self.assertTrue(adj.is_posted)

    def test_adjustment_upward_writes_movement(self):
        adj = StockAdjustment.objects.create(product=self.product, counted_qty=11)
        adj.apply()
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 11)
        move = StockMovement.objects.filter(product=self.product, kind=StockMovement.Kind.ADJUST).first()
        self.assertEqual(move.quantity, 3)

    def test_apply_is_idempotent(self):
        adj = StockAdjustment.objects.create(product=self.product, counted_qty=6)
        adj.apply()
        adj.apply()   # second call must do nothing
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock_quantity, 6)
