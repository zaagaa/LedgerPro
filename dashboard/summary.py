"""Numbers and chart data for the dashboard."""

import calendar
from datetime import datetime, time, timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils.timezone import make_aware

from expenses.models import Expenses
from invoice.models import Invoice
from purchase.models import Payment, Purchase

TREND_DAYS = 30
CHART_MONTHS = 4


def between(field, first_day, last_day):
    """Filter for a date-time field, covering both days completely."""
    return {
        f'{field}__gte': make_aware(datetime.combine(first_day, time.min)),
        f'{field}__lt': make_aware(datetime.combine(last_day + timedelta(days=1), time.min)),
    }


def percent_change(now, before):
    """Change in percent, or None when there is nothing sensible to compare with."""
    if not before or before < 0:
        return None
    return round((now - before) / before * 100)


def total(queryset, field):
    return queryset.aggregate(total=Sum(field))['total'] or 0


class Summary:
    def __init__(self, day, company_id=None):
        self.day = day
        self.company = {'company_id': company_id} if company_id else {}
        self.month_start = day.replace(day=1)
        self.month_end = day.replace(day=calendar.monthrange(day.year, day.month)[1])

    def invoices(self, first, last):
        return Invoice.objects.filter(**self.company, **between('invoice_date', first, last))

    def expenses(self, first, last):
        return Expenses.objects.filter(**self.company, **between('entry_date', first, last))

    def purchases(self, first, last):
        return Purchase.objects.filter(**self.company, transaction_date__range=(first, last))

    def payments(self, first, last):
        return Payment.objects.filter(**self.company, transaction_date__range=(first, last))

    def day_tiles(self):
        """The selected day, each compared with the day before."""
        yesterday = self.day - timedelta(days=1)
        tiles = []
        for label, rows, field, icon, more_is_good in [
            ('Sale', self.invoices, 'total_amount', 'dash2.svg', True),
            ('Purchase', self.purchases, 'payable_amount', 'dash1.svg', None),
            ('Payment', self.payments, 'amount', 'dash3.svg', None),
            ('Expenses', self.expenses, 'amount', 'dash4.svg', None),
        ]:
            value = total(rows(self.day, self.day), field)
            change = percent_change(value, total(rows(yesterday, yesterday), field))
            tiles.append(
                {
                    'label': label,
                    'value': value,
                    'icon': f'bootstrap/assets/img/icons/{icon}',
                    'change': change,
                    'size': abs(change) if change is not None else None,
                    'good': None if more_is_good is None or not change else change > 0,
                }
            )
        return tiles

    def month_sale(self):
        """Sale up to the selected day, compared with the whole of last month."""
        value = total(self.invoices(self.month_start, self.day), 'total_amount')
        last = self.month_start - timedelta(days=1)
        change = percent_change(value, total(self.invoices(last.replace(day=1), last), 'total_amount'))
        return {'value': value, 'change': change, 'size': abs(change) if change is not None else None}

    def month_purchase(self):
        return total(self.purchases(self.month_start, self.month_end), 'payable_amount')

    def month_payment(self):
        return total(self.payments(self.month_start, self.month_end), 'amount')

    def sundry_creditor(self):
        purchase = Purchase.objects.filter(**self.company, transaction_date__lte=self.day, stock_only=0)
        payment = Payment.objects.filter(**self.company, transaction_date__lte=self.day)
        return total(purchase, 'payable_amount') - total(payment, 'amount')

    def how_paid(self):
        """The day's sale split by payment type. Cash is what is left over, as in the POS bill list."""
        sums = self.invoices(self.day, self.day).aggregate(
            sale=Sum('total_amount'), card=Sum('card'), upi=Sum('upi'), credit=Sum('credit')
        )
        # Cancelled bills come in pairs (the bill and its reversal), so neither is counted
        bills = (
            (self.invoices(self.day, self.day).filter(total_amount__gt=0).aggregate(count=Count('id'))['count'])
            - self.invoices(self.day, self.day).filter(cancel_no__isnull=False).count()
        )
        bills = max(bills, 0)
        sale, card, upi, credit = (sums[key] or 0 for key in ('sale', 'card', 'upi', 'credit'))
        parts = [('Cash', sale - card - upi - credit), ('Card', card), ('UPI', upi), ('Credit', credit)]
        return {
            'bills': bills,
            'average': sale / bills if bills else 0,
            'parts': [
                {
                    'label': label,
                    'amount': amount,
                    'percent': min(max(round(amount / sale * 100), 0), 100) if sale > 0 else 0,
                }
                for label, amount in parts
            ],
        }

    def daily_sales(self):
        first = self.day - timedelta(days=TREND_DAYS - 1)
        rows = (
            self.invoices(first, self.day)
            .annotate(on=TruncDate('invoice_date'))
            .values('on')
            .annotate(total=Sum('total_amount'))
        )
        totals = {row['on']: row['total'] or 0 for row in rows}
        days = [first + timedelta(days=i) for i in range(TREND_DAYS)]
        return {
            'labels': [f'{day.day} {day:%b}' for day in days],
            'sales': [round(totals.get(day, 0)) for day in days],
        }

    def monthly(self, show_amounts):
        """Last months' sale, purchase and payment. Without show_amounts, only as a percent of sale."""
        months = [self.month_start]
        while len(months) < CHART_MONTHS:
            months.insert(0, (months[0] - timedelta(days=1)).replace(day=1))

        def by_month(rows, date_field, field):
            rows = rows.annotate(month=TruncMonth(date_field)).values('month').annotate(total=Sum(field))
            return {(row['month'].year, row['month'].month): row['total'] or 0 for row in rows}

        span = months[0], self.month_end
        totals = {
            'sales': by_month(self.invoices(*span), 'invoice_date', 'total_amount'),
            'purchase': by_month(self.purchases(*span), 'transaction_date', 'payable_amount'),
            'payment': by_month(self.payments(*span), 'transaction_date', 'amount'),
        }
        keys = [(month.year, month.month) for month in months]
        series = {name: [round(values.get(key, 0)) for key in keys] for name, values in totals.items()}
        if not show_amounts:
            sales = series['sales']
            series = {
                name: [round(value / sale * 100) if sale > 0 else 0 for value, sale in zip(values, sales)]
                for name, values in series.items()
            }
        return {'labels': [f'{month:%b %Y}' for month in months], 'amounts': show_amounts, **series}
