"""What is in stock: bought, sold and left, for the purchases marked for stock maintenance.

Pieces with the same item and the same attributes (brand, size, ...) are counted together. The pages and the
automatic WhatsApp orders use the same count.
"""

import re
from collections import defaultdict
from datetime import timedelta
from math import ceil

from django.db.models import F, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from automation.models import Stock_Order_Brand_Setting, Stock_Order_Setting
from invoice.models import Sale
from purchase.models import Stock, Stock_Attribute


def pieces_bought(stock):
    return (stock.qty or 0) * (stock.unit or 1)


def pieces_left(stock):
    return pieces_bought(stock) - (stock.sold or 0)


def natural(text):
    """Sorts "SIZE 9" before "SIZE 10"."""
    return [(0, int(part), '') if part.isdigit() else (1, 0, part) for part in re.split(r'(\d+)', text.lower()) if part]


class Item:
    """One kind of product, with all its purchases."""

    def __init__(self, inventory, attributes):
        self.inventory = inventory
        self.attribute_ids = frozenset(row['attribute_id'] for row in attributes)
        self.brand_id, self.brand = None, ''
        self.details = []
        for row in sorted(attributes, key=lambda row: (row['type'] or '').upper()):
            if (row['type'] or '').strip().upper() == 'BRAND':
                self.brand_id, self.brand = row['attribute_id'], row['name']
            else:
                self.details.append(f"{row['type']}: {row['name']}" if row['type'] else row['name'])
        self.stocks = []
        self.setting = self.brand_setting = None

    @property
    def id(self):
        """Any of its stocks finds the item again."""
        return self.stocks[0].id

    @property
    def name(self):
        return self.inventory.inventory_name

    @property
    def description(self):
        return ' | '.join(part for part in [self.name, self.brand, *self.details] if part)

    @property
    def suppliers(self):
        suppliers = {stock.supplier_id: stock.supplier for stock in self.stocks if stock.supplier}
        return sorted(suppliers.values(), key=lambda supplier: supplier.supplier_name.lower())

    @property
    def bought(self):
        return sum(pieces_bought(stock) for stock in self.stocks)

    @property
    def sold(self):
        return sum(stock.sold or 0 for stock in self.stocks)

    @property
    def left(self):
        return round(self.bought - self.sold, 3) or 0

    @property
    def value(self):
        """What the pieces left have cost, after discount and before tax."""
        total = 0
        for stock in self.stocks:
            bought = pieces_bought(stock)
            if bought:
                total += stock.row_total / bought * max(pieces_left(stock), 0)
        return round(total, 2)

    @property
    def is_low(self):
        return bool(self.setting and self.setting.enabled and self.left <= self.setting.minimum_stock)

    @property
    def status(self):
        if self.left < 0:
            return 'Check count'
        if self.is_low:
            return 'Low'
        return 'In stock' if self.left else 'Out of stock'

    @property
    def per_box(self):
        own = self.setting and self.setting.per_box_contain
        return own or (self.brand_setting and self.brand_setting.per_box_contain) or 1

    @property
    def order_quantity(self):
        return max(self.setting.maximum_stock - self.left, 0) if self.is_low else 0

    @property
    def order_boxes(self):
        return ceil(self.order_quantity / self.per_box)

    @property
    def order_supplier(self):
        """The supplier chosen for the brand, or the only one it was bought from."""
        if self.brand_setting and self.brand_setting.default_supplier:
            return self.brand_setting.default_supplier
        return self.suppliers[0] if len(self.suppliers) == 1 else None


def stock_items(company_id):
    stocks = list(
        Stock.objects.filter(company_id=company_id, purchase__stock_maintenance=True, inventory__isnull=False)
        .select_related('inventory', 'supplier', 'purchase')
        .order_by('created_at')
    )
    attributes = defaultdict(dict)
    rows = Stock_Attribute.objects.filter(
        stock__company_id=company_id, stock__purchase__stock_maintenance=True, attribute__isnull=False
    ).values(
        'stock_id', 'attribute_id', name=F('attribute__attribute_name'), type=F('attribute__parent__attribute_name')
    )
    for row in rows:
        attributes[row['stock_id']][row['attribute_id']] = row

    items = {}
    for stock in stocks:
        own = attributes[stock.id]
        key = (stock.inventory_id, frozenset(own))
        if key not in items:
            items[key] = Item(stock.inventory, list(own.values()))
        items[key].stocks.append(stock)

    settings = Stock_Order_Setting.objects.filter(inventory__company_id=company_id).prefetch_related('attributes')
    for setting in settings:
        attribute_ids = frozenset(row.attribute_id for row in setting.attributes.all() if row.attribute_id)
        key = (setting.inventory_id, attribute_ids)
        if key in items:
            items[key].setting = setting

    brand_settings = {
        (row.inventory_id, row.brand_id): row
        for row in Stock_Order_Brand_Setting.objects.filter(inventory__company_id=company_id).select_related(
            'default_supplier'
        )
    }
    for item in items.values():
        item.brand_setting = brand_settings.get((item.inventory.id, item.brand_id))

    return sorted(items.values(), key=lambda item: natural(item.description))


def sales_by_day(stocks):
    """{stock id: {day: pieces sold}}. A cancelled bill cancels itself out."""
    rows = (
        Sale.objects.filter(stock__in=[stock.id for stock in stocks])
        .annotate(day=TruncDate('invoice__invoice_date'))
        .values('stock_id', 'day')
        .annotate(pieces=Sum(F('unit') * F('qty')))
    )
    days = defaultdict(dict)
    for row in rows:
        if row['pieces']:
            days[row['stock_id']][row['day']] = row['pieces']
    return days


def purchase_day(stock):
    return stock.purchase.transaction_date or timezone.localtime(stock.created_at).date()


def history(item):
    """Purchases and sales of one item by day, the newest first, with the pieces left after each."""
    entries = [
        {
            'day': purchase_day(stock),
            'in': pieces_bought(stock),
            'out': 0,
            'supplier': stock.supplier,
            'invoice_number': stock.purchase.invoice_number,
        }
        for stock in item.stocks
    ]
    sold = defaultdict(float)
    for days in sales_by_day(item.stocks).values():
        for day, pieces in days.items():
            sold[day] += pieces
    entries += [{'day': day, 'in': 0, 'out': pieces} for day, pieces in sold.items() if pieces]

    entries.sort(key=lambda entry: (entry['day'], not entry['in']))
    left = 0
    for entry in entries:
        left = round(left + entry['in'] - entry['out'], 3)
        entry['left'] = left
    return entries[::-1]


def not_selling(items, days, today):
    """Items in stock that were neither bought nor sold in these days, the longest wait first."""
    items = [item for item in items if item.left > 0]
    sales = sales_by_day([stock for item in items for stock in item.stocks])
    waiting = []
    for item in items:
        sold_days = [day for stock in item.stocks for day, pieces in sales[stock.id].items() if pieces > 0]
        last_sale = max(sold_days, default=None)
        last_purchase = max(purchase_day(stock) for stock in item.stocks)
        since = max(last_sale or last_purchase, last_purchase)
        if since <= today - timedelta(days=days):
            waiting.append(
                {'item': item, 'last_sale': last_sale, 'last_purchase': last_purchase, 'days': (today - since).days}
            )
    return sorted(waiting, key=lambda row: -row['days'])
