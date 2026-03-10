from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout, authenticate
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_POST, require_http_methods
from django.db.models import Sum, Count, Q, F
from django.utils import timezone
from django.contrib import messages
from django.core.paginator import Paginator
import json
from datetime import timedelta
from decimal import Decimal

from .models import Product, Category, Sale, SaleItem, StockMovement, Customer, Debt


# ─── AUTH ──────────────────────────────────────────────────────────────────────
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        messages.error(request, "Username yoki parol noto'g'ri!")
    return render(request, 'users/login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


# ─── DASHBOARD ─────────────────────────────────────────────────────────────────
@login_required
def dashboard(request):
    from datetime import date as date_type
    today = timezone.now().date()

    # ── Sana filtri ───────────────────────────────────────────────────────
    raw_from = request.GET.get('date_from', '')
    raw_to   = request.GET.get('date_to', '')
    try:
        date_from = date_type.fromisoformat(raw_from) if raw_from else today
    except ValueError:
        date_from = today
    try:
        date_to = date_type.fromisoformat(raw_to) if raw_to else today
    except ValueError:
        date_to = today
    if date_from > date_to:
        date_from, date_to = date_to, date_from

    # ── Asosiy queryset ───────────────────────────────────────────────────
    base_qs = Sale.objects.filter(
        status='completed',
        created_at__date__gte=date_from,
        created_at__date__lte=date_to,
    )
    if request.user.is_seller():
        base_qs = base_qs.filter(seller=request.user)

    # ── Tushum ────────────────────────────────────────────────────────────
    period_revenue = base_qs.aggregate(total=Sum('total_amount'))['total'] or 0
    period_count   = base_qs.count()

    # ── Foyda ─────────────────────────────────────────────────────────────
    profit_agg = SaleItem.objects.filter(sale__in=base_qs).aggregate(
        total_profit=Sum((F('unit_price') - F('unit_cost')) * F('quantity'))
    )
    period_profit = profit_agg['total_profit'] or 0

    # ── Qo'shimcha statistikalar (period uchun) ──────────────────────────
    # Chegirma jami
    period_discount = base_qs.aggregate(d=Sum('discount'))['d'] or 0
    # Sotilgan mahsulotlar soni (dona/kg/...)
    period_items_count = SaleItem.objects.filter(sale__in=base_qs).aggregate(
        total=Sum('quantity')
    )['total'] or 0
    # O'rtacha chek
    period_avg_sale = (period_revenue / period_count) if period_count else 0

    # ── Bugun (is_today bo'lmasa alohida ko'rsatamiz) ─────────────────────
    today_qs = Sale.objects.filter(status='completed', created_at__date=today)
    if request.user.is_seller():
        today_qs = today_qs.filter(seller=request.user)
    today_revenue = today_qs.aggregate(total=Sum('total_amount'))['total'] or 0
    today_count   = today_qs.count()
    today_profit  = SaleItem.objects.filter(sale__in=today_qs).aggregate(
        tp=Sum((F('unit_price') - F('unit_cost')) * F('quantity'))
    )['tp'] or 0

    # ── Grafik ────────────────────────────────────────────────────────────
    delta_days = (date_to - date_from).days
    chart_data = []
    if delta_days <= 31:
        for i in range(delta_days + 1):
            day = date_from + timedelta(days=i)
            qs  = Sale.objects.filter(status='completed', created_at__date=day)
            if request.user.is_seller():
                qs = qs.filter(seller=request.user)
            rev = qs.aggregate(r=Sum('total_amount'))['r'] or 0
            prf = SaleItem.objects.filter(sale__in=qs).aggregate(
                tp=Sum((F('unit_price') - F('unit_cost')) * F('quantity'))
            )['tp'] or 0
            chart_data.append({'date': day.strftime('%d-%b'), 'revenue': float(rev), 'profit': float(prf)})
    else:
        weeks = min((delta_days // 7) + 1, 12)
        for w in range(weeks):
            wstart = date_from + timedelta(weeks=w)
            wend   = min(wstart + timedelta(days=6), date_to)
            qs     = Sale.objects.filter(status='completed', created_at__date__gte=wstart, created_at__date__lte=wend)
            if request.user.is_seller():
                qs = qs.filter(seller=request.user)
            rev = qs.aggregate(r=Sum('total_amount'))['r'] or 0
            prf = SaleItem.objects.filter(sale__in=qs).aggregate(
                tp=Sum((F('unit_price') - F('unit_cost')) * F('quantity'))
            )['tp'] or 0
            chart_data.append({'date': f"{wstart.strftime('%d.%m')}-{wend.strftime('%d.%m')}", 'revenue': float(rev), 'profit': float(prf)})

    # ── Top mahsulotlar ───────────────────────────────────────────────────
    top_products = SaleItem.objects.filter(sale__in=base_qs).values(
        'product__name', 'product__image'
    ).annotate(
        total_qty=Sum('quantity'),
        total_revenue=Sum(F('quantity') * F('unit_price')),
        total_profit=Sum((F('unit_price') - F('unit_cost')) * F('quantity')),
    ).order_by('-total_qty')[:5]

    # ── Ombor ─────────────────────────────────────────────────────────────
    products           = Product.objects.filter(is_active=True).select_related('category')
    low_stock_products = products.filter(stock__lt=5, stock__gt=0)
    out_of_stock       = products.filter(stock=0)

    # ── So'nggi sotuvlar ──────────────────────────────────────────────────
    recent_sales = base_qs.order_by('-created_at').select_related('seller')[:15]

    context = {
        'period_revenue':      period_revenue,
        'period_count':        period_count,
        'period_profit':       period_profit,
        'period_discount':     period_discount,
        'period_items_count':  period_items_count,
        'period_avg_sale':     period_avg_sale,
        'today_revenue':       today_revenue,
        'today_count':         today_count,
        'today_profit':        today_profit,
        'date_from':           date_from.isoformat(),
        'date_to':             date_to.isoformat(),
        'is_today':            (date_from == today and date_to == today),
        'chart_data':     json.dumps(chart_data),
        'products':           products,
        'low_stock_products': low_stock_products,
        'out_of_stock':       out_of_stock,
        'total_products':     products.count(),
        'top_products':   top_products,
        'recent_sales':   recent_sales,
        'categories':     Category.objects.all(),
    }
    return render(request, 'pos/dashboard.html', context)

# ─── POS PAGE ──────────────────────────────────────────────────────────────────
@login_required
def pos_view(request):
    products = Product.objects.filter(is_active=True, stock__gt=0).select_related('category').order_by('category__name', 'name')
    categories = Category.objects.all()
    context = {
        'products': products,
        'categories': categories,
    }
    return render(request, 'pos/pos.html', context)


# ─── HTMX: Search products ─────────────────────────────────────────────────────
@login_required
def search_products(request):
    query = request.GET.get('q', '')
    category_id = request.GET.get('category', '')
    products = Product.objects.filter(is_active=True, stock__gt=0)
    if query:
        products = products.filter(Q(name__icontains=query) | Q(barcode__icontains=query))
    if category_id:
        products = products.filter(category_id=category_id)
    products = products.select_related('category')[:50]
    return render(request, 'pos/partials/product_grid.html', {'products': products})


# ─── HTMX: Add to cart ─────────────────────────────────────────────────────────
@login_required
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, id=product_id, is_active=True)
    cart = request.session.get('cart', {})
    pid = str(product_id)
    if pid in cart:
        if cart[pid]['quantity'] < product.stock:
            cart[pid]['quantity'] += 1
    else:
        cart[pid] = {
            'id':       product.id,
            'name':     product.name,
            'price':    float(product.sale_price),
            'cost':     float(product.cost_price),
            'quantity': 1,
            'stock':    product.stock,
            'unit':     product.unit,
        }
    request.session['cart'] = cart
    request.session.modified = True
    return render(request, 'pos/partials/cart.html', {'cart': cart, 'cart_items': _get_cart_items(cart)})


@login_required
def update_cart_item(request, product_id):
    quantity = int(request.POST.get('quantity', 1))
    cart = request.session.get('cart', {})
    pid = str(product_id)
    if pid in cart:
        if quantity <= 0:
            del cart[pid]
        else:
            product = get_object_or_404(Product, id=product_id)
            cart[pid]['quantity'] = min(quantity, product.stock)
    request.session['cart'] = cart
    request.session.modified = True
    return render(request, 'pos/partials/cart.html', {'cart': cart, 'cart_items': _get_cart_items(cart)})


@login_required
def remove_from_cart(request, product_id):
    cart = request.session.get('cart', {})
    pid = str(product_id)
    if pid in cart:
        del cart[pid]
    request.session['cart'] = cart
    request.session.modified = True
    return render(request, 'pos/partials/cart.html', {'cart': cart, 'cart_items': _get_cart_items(cart)})


@login_required
def clear_cart(request):
    request.session['cart'] = {}
    request.session.modified = True
    return render(request, 'pos/partials/cart.html', {'cart': {}, 'cart_items': []})


def _get_cart_items(cart):
    items = []
    total = Decimal('0')
    for pid, item in cart.items():
        subtotal = Decimal(str(item['price'])) * item['quantity']
        total += subtotal
        items.append({**item, 'subtotal': float(subtotal), 'pid': pid})
    return {'items': items, 'total': float(total)}


# ─── Checkout / Complete Sale ───────────────────────────────────────────────────
@login_required
@require_POST
def checkout(request):
    cart = request.session.get('cart', {})
    if not cart:
        return JsonResponse({'success': False, 'error': 'Savat bo\'sh!'})

    payment_method = request.POST.get('payment_method', 'cash')
    # Chegirma qiymatini formatlangan ko'rinishdan (10 000) tozalash
    raw_discount = (request.POST.get('discount', '0') or '0').replace(' ', '').replace(',', '')
    try:
        discount = Decimal(raw_discount)
    except Exception:
        discount = Decimal('0')
    notes = request.POST.get('notes', '')

    # Create sale
    sale = Sale.objects.create(
        seller=request.user,
        payment_method=payment_method,
        discount=discount,
        notes=notes,
    )

    total = Decimal('0')
    for pid, item in cart.items():
        product = get_object_or_404(Product, id=item['id'])
        qty = item['quantity']
        if product.stock < qty:
            sale.delete()
            return JsonResponse({'success': False, 'error': f"{product.name} omborda yetarli emas!"})

        SaleItem.objects.create(
            sale=sale,
            product=product,
            quantity=qty,
            unit_price=Decimal(str(item['price'])),
            unit_cost=Decimal(str(item['cost'])),
        )
        # Deduct stock
        product.stock = product.stock - qty
        product.save()

        StockMovement.objects.create(
            product=product,
            movement_type='out',
            quantity=qty,
            reason=f"Sotuv #{sale.receipt_number}",
            created_by=request.user,
        )
        total += Decimal(str(item['price'])) * qty

    sale.total_amount = total - discount
    sale.save()

    # ── Debt (qarz) logikasi ───────────────────────────────────────────────
    amount_paid_raw = (request.POST.get('amount_paid', '').strip() or '0').replace(' ', '').replace(',', '')
    try:
        amount_paid = Decimal(amount_paid_raw)
    except Exception:
        amount_paid = Decimal('0')
    if amount_paid < 0:
        amount_paid = Decimal('0')
    if amount_paid > sale.total_amount:
        amount_paid = sale.total_amount

    debt_amount = sale.total_amount - amount_paid

    if debt_amount > 0:
        customer_name = (request.POST.get('debt_name') or '').strip()
        customer_phone = (request.POST.get('debt_phone') or '').strip()
        due_raw = (request.POST.get('debt_due_date') or '').strip()

        if not (customer_name and customer_phone and due_raw):
            sale.delete()
            return JsonResponse({
                'success': False,
                'error': "Qarz uchun mijoz ismi, telefon raqami va muddati kerak.",
            })

        from datetime import date as date_type

        try:
            due_date = date_type.fromisoformat(due_raw)
        except ValueError:
            sale.delete()
            return JsonResponse({
                'success': False,
                'error': "Qarz muddati noto'g'ri formatda (YYYY-MM-DD).",
            })

        status = 'active'
        today = timezone.now().date()
        if due_date < today:
            status = 'overdue'

        # Mijozni yaratish yoki topish (telefon bo'yicha unikal)
        customer, _ = Customer.objects.get_or_create(
            phone=customer_phone,
            defaults={'name': customer_name},
        )
        # Agar ism o'zgargan bo'lsa, yangilab qo'yamiz
        if customer.name != customer_name and customer_name:
            customer.name = customer_name
            customer.save(update_fields=['name'])

        Debt.objects.create(
            sale=sale,
            customer=customer,
            customer_name=customer_name,
            customer_phone=customer_phone,
            total_amount=sale.total_amount,
            paid_amount=amount_paid,
            remaining_amount=debt_amount,
            due_date=due_date,
            status=status,
        )

    # Clear cart
    request.session['cart'] = {}
    request.session.modified = True

    return JsonResponse({'success': True, 'sale_id': sale.id, 'receipt_number': sale.receipt_number})


# ─── Receipt ───────────────────────────────────────────────────────────────────
@login_required
def receipt_view(request, sale_id):
    sale = get_object_or_404(Sale, id=sale_id)
    return render(request, 'pos/receipt.html', {'sale': sale})


@login_required
def receipt_print(request, sale_id):
    sale = get_object_or_404(Sale, id=sale_id)
    return render(request, 'pos/receipt_print.html', {'sale': sale})


# ─── Sales List ────────────────────────────────────────────────────────────────
@login_required
def sales_list(request):
    sales = Sale.objects.all().select_related('seller').prefetch_related('items__product')
    if request.user.is_seller():
        sales = sales.filter(seller=request.user)

    # Filters
    q = request.GET.get('q', '').strip()
    if q:
        sales = sales.filter(
            Q(receipt_number__icontains=q) |
            Q(seller__username__icontains=q) |
            Q(seller__first_name__icontains=q) |
            Q(seller__last_name__icontains=q)
        )
    date_filter = request.GET.get('date', '')
    if date_filter:
        sales = sales.filter(created_at__date=date_filter)
    payment = request.GET.get('payment', '')
    if payment:
        sales = sales.filter(payment_method=payment)

    sales = sales.order_by('-created_at')
    paginator = Paginator(sales, 20)
    page = paginator.get_page(request.GET.get('page', 1))
    return render(request, 'pos/sales_list.html', {'page_obj': page})


# ─── Products (Manager only) ───────────────────────────────────────────────────
@login_required
def product_list(request):
    if not request.user.is_manager_or_above():
        messages.error(request, "Ruxsat yo'q!")
        return redirect('dashboard')
    products = Product.objects.all().select_related('category').order_by('category__name', 'name')
    categories = Category.objects.all()
    return render(request, 'pos/products.html', {'products': products, 'categories': categories})


@login_required
def product_create(request):
    if not request.user.is_manager_or_above():
        return JsonResponse({'success': False, 'error': "Ruxsat yo'q!"})
    if request.method != 'POST':
        return JsonResponse({'success': False, 'error': 'POST kerak'})
    try:
        category = get_object_or_404(Category, id=request.POST.get('category'))
        product = Product(
            name=request.POST.get('name'),
            category=category,
            cost_price=Decimal(request.POST.get('cost_price', '0')),
            sale_price=Decimal(request.POST.get('sale_price', '0')),
            stock=int(request.POST.get('stock', 0)),
            unit=request.POST.get('unit', 'dona'),
            barcode=request.POST.get('barcode') or None,
        )
        # Rasm yuklash (enctype="multipart/form-data" kerak)
        if 'image' in request.FILES:
            product.image = request.FILES['image']
        product.save()  # save() ichida _compress_image() chaqiriladi
        return JsonResponse({
            'success': True,
            'id': product.id,
            'image_url': product.image_url or '',
        })
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_POST
def product_update(request, product_id):
    if not request.user.is_manager_or_above():
        return JsonResponse({'success': False, 'error': "Ruxsat yo'q!"})
    product = get_object_or_404(Product, id=product_id)
    try:
        old_stock = product.stock
        product.name       = request.POST.get('name', product.name)
        product.cost_price = Decimal(request.POST.get('cost_price', str(product.cost_price)))
        product.sale_price = Decimal(request.POST.get('sale_price', str(product.sale_price)))
        product.unit       = request.POST.get('unit', product.unit)
        new_stock = int(request.POST.get('stock', product.stock))
        if new_stock != old_stock:
            diff = new_stock - old_stock
            StockMovement.objects.create(
                product=product,
                movement_type='in' if diff > 0 else 'adjustment',
                quantity=abs(diff),
                reason="Menejer tomonidan o'zgartirildi",
                created_by=request.user,
            )
        product.stock = new_stock
        # Rasm yangilash
        if 'image' in request.FILES:
            product.image = request.FILES['image']
        product.save()
        return JsonResponse({'success': True, 'image_url': product.image_url or ''})
    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)})


@login_required
@require_POST
def add_stock(request, product_id):
    if not request.user.is_manager_or_above():
        return JsonResponse({'success': False, 'error': 'Ruxsat yo\'q!'})
    product = get_object_or_404(Product, id=product_id)
    qty = int(request.POST.get('quantity', 0))
    if qty > 0:
        product.stock += qty
        product.save()
        StockMovement.objects.create(
            product=product,
            movement_type='in',
            quantity=qty,
            reason=request.POST.get('reason', 'Yangi kirim'),
            created_by=request.user,
        )
    return render(request, 'pos/partials/product_row.html', {'product': product})


@login_required
@require_POST
def category_create(request):
    if not request.user.is_manager_or_above():
        return JsonResponse({'success': False, 'error': 'Ruxsat yo\'q!'})
    name = request.POST.get('name', '').strip()
    if not name:
        return JsonResponse({'success': False, 'error': 'Nom kiritilmadi!'})
    cat, created = Category.objects.get_or_create(name=name, defaults={'description': request.POST.get('description', '')})
    return JsonResponse({'success': True, 'id': cat.id, 'name': cat.name})


# ─── Debts list (manager/admin) ────────────────────────────────────────────────
@login_required
def debt_list(request):
    if not request.user.is_manager_or_above():
        messages.error(request, "Ruxsat yo'q!")
        return redirect('dashboard')

    debts = Debt.objects.select_related('sale', 'sale__seller').all()

    status = request.GET.get('status', '').strip()
    if status:
        debts = debts.filter(status=status)

    q = request.GET.get('q', '').strip()
    if q:
        debts = debts.filter(
            Q(customer_name__icontains=q)
            | Q(customer_phone__icontains=q)
            | Q(sale__receipt_number__icontains=q)
        )

    debts = debts.order_by('-created_at')
    paginator = Paginator(debts, 20)
    page = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'pos/debts.html', {'page_obj': page, 'status': status, 'q': q})