"""Who may see what.

- All shops: Super Admin and Administrator. Everybody else only the shop saved on their user.
- Settings, salaries, changing expenses and changing points by hand: only Super Admin.
"""

from functools import wraps

from django.shortcuts import render

from company.models import Company

ADMINISTRATOR = 1


def forbidden(request):
    return render(request, '403.html', status=403)


def super_admin_only(view):
    @wraps(view)
    def check(request, *args, **kwargs):
        if not request.user.is_superuser:
            return forbidden(request)
        return view(request, *args, **kwargs)

    return check


def sees_all_shops(user):
    return user.is_superuser or user.position == ADMINISTRATOR


def allowed_shops(user):
    if sees_all_shops(user):
        return Company.objects.all()
    return Company.objects.filter(id=own_shop_id(user))


def own_shop_id(user):
    if user.company_id:
        return user.company_id
    # With only one shop there is nothing to choose
    shops = list(Company.objects.values_list('id', flat=True)[:2])
    return shops[0] if len(shops) == 1 else None


def may_use_shop(user, company_id):
    return sees_all_shops(user) or str(own_shop_id(user)) == str(company_id)


def limit_to_own_shop(request):
    """Make every page use the user's own shop, whatever the browser sent. False when that is not possible."""
    if sees_all_shops(request.user):
        return True

    own = own_shop_id(request.user)
    if own is None:
        return False
    own = str(own)

    # Pages read the shop from the cookie or from one of these two names
    request.COOKIES['company_id'] = own
    request.GET = request.GET.copy()
    for name in ('company_id', 'company'):
        request.GET[name] = own
        if any(value != own for value in request.POST.getlist(name)):
            return False
    return True
