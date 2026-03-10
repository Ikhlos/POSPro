from rest_framework.views     import APIView
from rest_framework.response  import Response
from rest_framework           import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from django.db.models import Sum, Count, Avg, F, Q
from django.utils     import timezone
from datetime         import datetime, timedelta
from django.contrib.auth import get_user_model

from .models      import Product, Category, Sale, SaleItem, Debt
from .serializers import (
    UserSerializer, ProductSerializer, CategorySerializer,
    SaleSerializer, CreateSaleSerializer, DebtSerializer,
)

User = get_user_model()


# ── Auth ────────────────────────────────────────────────────────
class MeView(APIView):
    """Joriy foydalanuvchi ma'lumoti"""
    def get(self, request):
        return Response(UserSerializer(request.user).data)


# ── Dashboard ───────────────────────────────────────────────────
class DashboardView(APIView):
    def get(self, request):
        date_from = request.query_params.get('date_from', str(timezone.now().date()))
        date_to   = request.query_params.get('date_to',   str(timezone.now().date()))

        try:
            d_from = datetime.strptime(date_from, '%Y-%m-%d').date()
            d_to   = datetime.strptime(date_to,   '%Y-%m-%d').date()
        except ValueError:
            d_from = d_to = timezone.now().date()

        qs = Sale.objects.filter(created_at__date__gte=d_from, created_at__date__lte=d_to)
        if not request.user.is_manager_or_above:
            qs = qs.filter(seller=request.user)

        agg = qs.aggregate(
            revenue  = Sum('total_amount'),
            profit   = Sum('total_amount'),
            avg_sale = Avg('total_amount'),
            count    = Count('id'),
            items    = Sum('items__quantity'),
            discount = Sum('discount'),
        )

        # Chart data: har kun uchun
        chart_data = []
        current = d_from
        while current <= d_to:
            day_qs  = qs.filter(created_at__date=current)
            day_agg = day_qs.aggregate(revenue=Sum('total_amount'), profit=Sum('total_amount'))
            chart_data.append({
                'date':    current.strftime('%d.%m'),
                'revenue': float(day_agg['revenue'] or 0),
                'profit':  float(day_agg['profit']  or 0),
            })
            current += timedelta(days=1)

        # Top 5 mahsulot
        top_products = (
            SaleItem.objects
            .filter(sale__in=qs)
            .values('product__name')
            .annotate(
                total_qty    = Sum('quantity'),
                total_profit = Sum(F('quantity') * (F('unit_price') - F('product__cost_price'))),
            )
            .order_by('-total_qty')[:5]
        )

        # So'nggi sotuvlar
        recent_sales = SaleSerializer(
            qs.order_by('-created_at')[:10],
            many=True, context={'request': request}
        ).data

        # Ombor
        low_stock_count   = Product.objects.filter(stock__gt=0, stock__lt=5).count()
        out_of_stock_count = Product.objects.filter(stock=0).count()
        total_products    = Product.objects.filter(is_active=True).count()

        return Response({
            'period_revenue':    float(agg['revenue']  or 0),
            'period_profit':     float(agg['profit']   or 0),
            'period_avg_sale':   float(agg['avg_sale'] or 0),
            'period_count':      agg['count'] or 0,
            'period_items_count': agg['items'] or 0,
            'period_discount':   float(agg['discount'] or 0),
            'low_stock_count':   low_stock_count,
            'out_of_stock_count': out_of_stock_count,
            'total_products':    total_products,
            'chart_data':        list(chart_data),
            'top_products':      list(top_products),
            'recent_sales':      recent_sales,
        })


# ── Products ─────────────────────────────────────────────────
class ProductListCreateView(generics.ListCreateAPIView):
    serializer_class = ProductSerializer

    def get_queryset(self):
        qs = Product.objects.filter(is_active=True).select_related('category')
        q  = self.request.query_params.get('q', '')
        cat = self.request.query_params.get('category', '')
        if q:   qs = qs.filter(name__icontains=q)
        if cat: qs = qs.filter(category_id=cat)
        return qs.order_by('name')


class ProductDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProductSerializer
    queryset         = Product.objects.all()

    def perform_destroy(self, instance):
        # Soft delete
        instance.is_active = False
        instance.save()


class CategoryListView(generics.ListAPIView):
    serializer_class = CategorySerializer
    queryset         = Category.objects.all().order_by('name')


# ── POS ──────────────────────────────────────────────────────
class PosProductsView(generics.ListAPIView):
    """POS uchun mahsulotlar (qisqaroq, tezroq)"""
    serializer_class = ProductSerializer

    def get_queryset(self):
        qs  = Product.objects.filter(is_active=True, stock__gt=0).select_related('category')
        q   = self.request.query_params.get('q',        '')
        cat = self.request.query_params.get('category', '')
        if q:   qs = qs.filter(name__icontains=q)
        if cat: qs = qs.filter(category_id=cat)
        return qs.order_by('category__name', 'name')


class CreateSaleView(APIView):
    """Yangi sotuv yaratish"""
    def post(self, request):
        ser = CreateSaleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data

        import uuid
        sale = Sale.objects.create(
            seller         = request.user,
            receipt_number = f"CHK-{uuid.uuid4().hex[:8].upper()}",
            payment_method = d['payment_method'],
            customer_name  = d.get('customer_name', ''),
        )

        total_amount = 0
        total_profit = 0

        for item in d['items']:
            product = Product.objects.get(id=item['product_id'])
            qty     = item['quantity']
            price   = item['price']
            disc    = item.get('discount', 0)
            total   = price * qty - disc

            SaleItem.objects.create(
                sale=sale, product=product,
                quantity=qty, price=price,
                discount=disc, total=total,
            )
            product.stock -= qty
            product.save()

            total_amount += total
            total_profit += (price - product.cost_price) * qty - disc

        sale.total_amount = total_amount
        sale.total_amount = total_profit
        sale.save()

        # Qarz bo'lsa
        if d.get('is_debt'):
            Debt.objects.create(sale=sale, paid_amount=0)

        return Response(SaleSerializer(sale, context={'request': request}).data, status=201)


# ── Sales ─────────────────────────────────────────────────────
class SaleListView(generics.ListAPIView):
    serializer_class = SaleSerializer

    def get_queryset(self):
        qs = Sale.objects.select_related('seller').prefetch_related('items__product')
        if not self.request.user.is_manager_or_above:
            qs = qs.filter(seller=self.request.user)
        # Filters
        date_from = self.request.query_params.get('date_from', '')
        date_to   = self.request.query_params.get('date_to',   '')
        payment   = self.request.query_params.get('payment',   '')
        if date_from: qs = qs.filter(created_at__date__gte=date_from)
        if date_to:   qs = qs.filter(created_at__date__lte=date_to)
        if payment:   qs = qs.filter(payment_method=payment)
        return qs.order_by('-created_at')


class SaleDetailView(generics.RetrieveAPIView):
    serializer_class = SaleSerializer
    queryset         = Sale.objects.prefetch_related('items__product')


# ── Debts ─────────────────────────────────────────────────────
class DebtListView(generics.ListAPIView):
    serializer_class = DebtSerializer
    queryset         = Debt.objects.select_related('sale').filter(is_paid=False).order_by('-created_at')


class DebtPayView(APIView):
    def post(self, request, pk):
        try:
            debt = Debt.objects.get(pk=pk)
        except Debt.DoesNotExist:
            return Response({'detail': 'Topilmadi'}, status=404)

        amount = request.data.get('amount', 0)
        debt.paid_amount += float(amount)
        if debt.paid_amount >= float(debt.sale.total_amount):
            debt.is_paid = True
        debt.save()
        return Response(DebtSerializer(debt).data)