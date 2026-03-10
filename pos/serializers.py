from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Product, Category, Sale, SaleItem, Debt

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    full_name    = serializers.SerializerMethodField()
    role_display = serializers.SerializerMethodField()

    class Meta:
        model  = User
        fields = ['id', 'username', 'full_name', 'role', 'role_display']

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

    def get_role_display(self, obj):
        return getattr(obj.role, 'name', str(obj.role)) if hasattr(obj, 'role') else '—'


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model  = Category
        fields = ['id', 'name']


class ProductSerializer(serializers.ModelSerializer):
    category_name  = serializers.CharField(source='category.name', read_only=True, default='—')
    profit_per_item = serializers.SerializerMethodField()
    image_url      = serializers.SerializerMethodField()

    class Meta:
        model  = Product
        fields = [
            'id', 'name', 'category', 'category_name',
            'cost_price', 'sale_price', 'profit_per_item',
            'stock', 'image', 'image_url', 'is_active',
        ]

    def get_profit_per_item(self, obj):
        return obj.sale_price - obj.cost_price

    def get_image_url(self, obj):
        request = self.context.get('request')
        if obj.image and request:
            return request.build_absolute_uri(obj.image.url)
        return None


class SaleItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model  = SaleItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price']


class SaleSerializer(serializers.ModelSerializer):
    seller_name = serializers.SerializerMethodField()
    items       = SaleItemSerializer(many=True, read_only=True)

    class Meta:
        model  = Sale
        fields = [
            'id', 'receipt_number', 'seller', 'seller_name',
            'total_amount', 'total_profit', 'payment_method',
            'created_at', 'items',
        ]

    def get_seller_name(self, obj):
        return obj.seller.get_full_name() or obj.seller.username


class CreateSaleItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    quantity   = serializers.IntegerField(min_value=1)
    price      = serializers.DecimalField(max_digits=12, decimal_places=2)
    discount   = serializers.DecimalField(max_digits=12, decimal_places=2, default=0)


class CreateSaleSerializer(serializers.Serializer):
    items          = CreateSaleItemSerializer(many=True)
    payment_method = serializers.ChoiceField(choices=['cash', 'card', 'transfer'])
    customer_name  = serializers.CharField(required=False, allow_blank=True)
    is_debt        = serializers.BooleanField(default=False)


class DebtSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='sale.customer_name', read_only=True)
    total_amount  = serializers.DecimalField(source='sale.total_amount', max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model  = Debt
        fields = ['id', 'customer_name', 'total_amount', 'paid_amount', 'remaining', 'created_at', 'is_paid']
