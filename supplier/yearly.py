"""One supplier's purchases, payments and balance, month by month for a financial year (April to March)."""

from collections import defaultdict
from datetime import date

from django.db.models import Q, Sum
from django.db.models.functions import TruncMonth

from purchase.models import Payment, Purchase

APRIL = 4
BANK_PAYMENTS = ('CHEQUE', 'RTGS/NEFT')


def financial_year(day):
    """The year in which the financial year of this day starts: 2026 for April 2026 to March 2027."""
    return day.year if day.month >= APRIL else day.year - 1


def year_label(year):
    return f'{year}-{(year + 1) % 100:02d}'


def money(amount):
    # Adding many amounts can leave something like -0.0000001
    return round(amount, 2) or 0


def uncleared(payments, today):
    """Cheques and transfers the bank has not confirmed, and everything dated after today.

    Cash, UPI, returns and so on are never matched with the bank statement, so they count as cleared.
    """
    waiting = payments.filter(paid_by__in=BANK_PAYMENTS).exclude(bank_checked=1).exclude(cheque_cleared=1)
    return payments.filter(Q(pk__in=waiting.values('pk')) | Q(transaction_date__gt=today))


def by_month(entries, field):
    rows = (
        entries.exclude(transaction_date=None)
        .annotate(month=TruncMonth('transaction_date'))
        .values('month')
        .annotate(total=Sum(field))
        .order_by('month')
    )
    return defaultdict(float, {row['month']: row['total'] or 0 for row in rows})


def yearly_transaction(company_id, supplier_id, today, year=None):
    """Counts the same entries as "Current Balance" on the Supplier Account page, with post-dated payments.

    The current year goes on to the next April, to show the post-dated cheques of that month too.
    """
    payments = Payment.objects.filter(company_id=company_id, supplier_id=supplier_id)
    purchases = Purchase.objects.filter(company_id=company_id, supplier_id=supplier_id, stock_only=0, finish=1)
    purchase, payment = by_month(purchases, 'payable_amount'), by_month(payments, 'amount')
    waiting = by_month(uncleared(payments, today), 'amount')

    active = {financial_year(month) for month in [*purchase, *payment]}
    if not active:
        return {'years': []}
    # The current and the next year can always be chosen, the older ones only when they have entries
    this_year = financial_year(today)
    years = sorted(active | {this_year, this_year + 1}, reverse=True)
    if year not in years:
        year = this_year

    first = date(year, APRIL, 1)
    opening = balance = money(
        sum(amount for month, amount in purchase.items() if month < first)
        - sum(amount for month, amount in payment.items() if month < first)
    )
    months = []
    for number in range(13 if year == this_year else 12):
        month = date(year + (number + 3) // 12, (number + 3) % 12 + 1, 1)
        row = {
            'month': month,
            'purchase': money(purchase[month]),
            'payment': money(payment[month]),
            'uncleared': money(waiting[month]),
        }
        balance = row['balance'] = money(balance + row['purchase'] - row['payment'])
        months.append(row)

    return {
        'years': [{'value': value, 'label': year_label(value)} for value in years],
        'year': year,
        'opening': opening,
        'months': months,
        'total': {name: money(sum(row[name] for row in months)) for name in ('purchase', 'payment', 'uncleared')},
        'closing': balance,
    }
