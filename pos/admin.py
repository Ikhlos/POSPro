"""
pos/admin.py
------------
POS tizimi uchun to'liq admin panel sozlamasi.
"""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.db.models import Sum, F, Count
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.utils import timezone

from .models import (
    Category,
    Product,
    Sale,
    SaleItem,
    StockMovement,
    Customer,
    Debt,
)



# ─────────────────────────────────────────────────────────────
# CATEGORY
# ─────────────────────────────────────────────────────────────
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display  = ['name', 'product_count', 'description', 'created_at']
    search_fields = ['name']
    ordering      = ['name']

    @admin.display(description='Mahsulotlar soni')
    def product_count(self, obj):
        count = obj.products.filter(is_active=True).count()
        return format_html(
            '<span style="font-weight:700;color:{}">{} ta</span>',
            '#10b981' if count > 0 else '#ef4444', count,
        )


# ─────────────────────────────────────────────────────────────
# PRODUCT
# ─────────────────────────────────────────────────────────────
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display   = [
        'image_thumb', 'name', 'category', 'cost_price',
        'sale_price', 'profit_display', 'stock_display', 'is_active',
    ]
    list_filter    = ['category', 'is_active']
    search_fields  = ['name', 'barcode']
    ordering       = ['category__name', 'name']
    list_per_page  = 30
    list_editable  = ['is_active']
    readonly_fields = ['image_preview', 'created_at', 'updated_at', 'profit_margin']

    fieldsets = (
        ('Asosiy', {
            'fields': ('name', 'category', 'barcode', 'is_active'),
        }),
        ('Narxlar', {
            'fields': ('cost_price', 'sale_price', 'profit_margin'),
        }),
        ('Ombor', {
            'fields': ('stock',),
        }),
        ('Rasm', {
            'fields': ('image', 'image_preview'),
        }),
        ('Vaqt', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    # ── Thumbnail list uchun ──────────────────────────────
    @admin.display(description='')
    def image_thumb(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="width:40px;height:40px;'
                'object-fit:cover;border-radius:8px;">',
                obj.image.url,
            )
        return format_html(
            '<div style="width:40px;height:40px;border-radius:8px;'
            'background:#1e2433;display:flex;align-items:center;'
            'justify-content:center;font-size:18px">📦</div>'
        )

    # ── Katta preview detail sahifada ──────────────────────
    @admin.display(description='Rasm preview')
    def image_preview(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" style="max-width:200px;max-height:200px;'
                'object-fit:cover;border-radius:12px;border:1px solid #2d3548;">',
                obj.image.url,
            )
        return '— Rasm yo\'q'

    @admin.display(description='Foyda')
    def profit_display(self, obj):
        profit = obj.sale_price - obj.cost_price
        color  = '#10b981' if profit >= 0 else '#ef4444'
        return format_html(
            '<span style="color:{};font-weight:700;font-family:monospace">+{}</span>',
            color, f'{float(profit):,.0f}',
        )

    @admin.display(description='Ombor')
    def stock_display(self, obj):
        if obj.stock == 0:
            return format_html(
                '<span style="color:#ef4444;font-weight:700">'
                '⛔ 0 ta</span>'
            )
        elif obj.stock < 5:
            return format_html(
                '<span style="color:#f59e0b;font-weight:700">'
                '⚠ {} ta</span>', obj.stock,
            )
        return format_html(
            '<span style="color:#10b981;font-weight:600">'
            '✓ {} ta</span>', obj.stock,
        )


# ─────────────────────────────────────────────────────────────
# SALE ITEM  (inline)
# ─────────────────────────────────────────────────────────────
class SaleItemInline(admin.TabularInline):
    model         = SaleItem
    extra         = 0
    can_delete    = False
    readonly_fields = ['product', 'quantity', 'unit_price', 'unit_cost', 'subtotal_display', 'profit_display']
    fields          = ['product', 'quantity', 'unit_price', 'unit_cost', 'subtotal_display', 'profit_display']

    def has_add_permission(self, request, obj=None):
        return False

    @admin.display(description='Jami')
    def subtotal_display(self, obj):
        return format_html(
            '<span style="font-family:monospace;font-weight:700">{}</span>',
            f'{float(obj.subtotal):,.0f}',
        )

    @admin.display(description='Foyda')
    def profit_display(self, obj):
        return format_html(
            '<span style="color:#10b981;font-family:monospace">+{}</span>',
            f'{float(obj.profit):,.0f}',
        )


# ─────────────────────────────────────────────────────────────
# SALE
# ─────────────────────────────────────────────────────────────
@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display   = [
        'receipt_number', 'seller', 'total_amount_display',
        'profit_display', 'payment_badge', 'status_badge',
        'items_count', 'created_at',
    ]
    list_filter    = ['status', 'payment_method', 'created_at', 'seller']
    search_fields  = ['receipt_number', 'seller__username', 'seller__first_name']
    ordering       = ['-created_at']
    date_hierarchy = 'created_at'
    readonly_fields = [
        'receipt_number', 'seller', 'total_amount', 'discount',
        'payment_method', 'status', 'notes', 'created_at',
        'total_profit_display',
    ]
    inlines        = [SaleItemInline]
    list_per_page  = 25

    fieldsets = (
        ('Chek ma\'lumotlari', {
            'fields': ('receipt_number', 'seller', 'created_at'),
        }),
        ('To\'lov', {
            'fields': ('total_amount', 'discount', 'payment_method', 'status'),
        }),
        ('Foyda', {
            'fields': ('total_profit_display',),
        }),
        ('Izoh', {
            'fields': ('notes',),
            'classes': ('collapse',),
        }),
    )

    def has_add_permission(self, request):
        return False   # Sotuv faqat POS orqali yaratiladi

    def has_change_permission(self, request, obj=None):
        # Faqat status va notes o'zgartirish mumkin
        return request.user.is_superuser

    # ── Display metodlari ─────────────────────────────────

    @admin.display(description='Summa', ordering='total_amount')
    def total_amount_display(self, obj):
        return format_html(
            '<span style="font-family:monospace;font-weight:700">{} so\'m</span>',
            f'{float(obj.total_amount):,.0f}',
        )

    @admin.display(description='Foyda')
    def profit_display(self, obj):
        profit = obj.total_profit
        return format_html(
            '<span style="color:#10b981;font-family:monospace;font-weight:700">+{}</span>',
            f'{float(profit):,.0f}',
        )

    @admin.display(description='Foyda (detail)')
    def total_profit_display(self, obj):
        profit = obj.total_profit
        color = '#10b981' if profit >= 0 else '#ef4444'
        return format_html(
            '<strong style="color:{};font-size:16px;font-family:monospace">{} so\'m</strong>',
            color, f'{float(profit):,.0f}',
        )

    @admin.display(description="To'lov")
    def payment_badge(self, obj):
        styles = {
            'cash':     ('💵', '#10b981'),
            'card':     ('💳', '#4f46e5'),
            'transfer': ('📲', '#0ea5e9'),
        }
        icon, color = styles.get(obj.payment_method, ('?', '#64748b'))
        return format_html(
            '<span style="color:{};font-weight:700">{} {}</span>',
            color, icon, obj.get_payment_method_display(),
        )

    @admin.display(description='Holat')
    def status_badge(self, obj):
        styles = {
            'completed': ('#10b981', '✓'),
            'cancelled': ('#ef4444', '✕'),
            'refunded':  ('#f59e0b', '↩'),
        }
        color, icon = styles.get(obj.status, ('#64748b', '?'))
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:10px;font-size:11px;font-weight:700">{} {}</span>',
            color, icon, obj.get_status_display(),
        )

    @admin.display(description='Mahsulotlar')
    def items_count(self, obj):
        return format_html(
            '<span style="color:#94a3b8">{} ta</span>',
            obj.items.count(),
        )


# ─────────────────────────────────────────────────────────────
# STOCK MOVEMENT
# ─────────────────────────────────────────────────────────────
@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display   = ['created_at', 'product', 'movement_badge', 'quantity', 'reason', 'created_by']
    list_filter    = ['movement_type', 'created_at', 'created_by']
    search_fields  = ['product__name', 'reason', 'created_by__username']
    ordering       = ['-created_at']
    date_hierarchy = 'created_at'
    readonly_fields = ['product', 'movement_type', 'quantity', 'reason', 'created_by', 'created_at']
    list_per_page  = 40

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(description='Tur')
    def movement_badge(self, obj):
        styles = {
            'in':         ('#10b981', '⬆ Kirim'),
            'out':        ('#ef4444', '⬇ Chiqim'),
            'adjustment': ('#f59e0b', '✎ Tuzatish'),
        }
        color, label = styles.get(obj.movement_type, ('#64748b', obj.movement_type))
        return format_html(
            '<span style="color:{};font-weight:700">{}</span>',
            color, label,
        )


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'active_debt_amount', 'created_at']
    search_fields = ['name', 'phone']
    ordering = ['name']

    @admin.display(description='Aktiv qarz')
    def active_debt_amount(self, obj):
        total = sum(
            d.remaining_amount for d in obj.debts.filter(status__in=['active', 'overdue'])
        )
        if not total:
            return format_html('<span style="color:#10b981">0</span>')
        return format_html(
            '<span style="color:#ef4444;font-family:monospace;font-weight:700">{}</span>',
            f'{float(total):,.0f} so\'m',
        )


@admin.register(Debt)
class DebtAdmin(admin.ModelAdmin):
    list_display = [
        'customer',
        'customer_name',
        'customer_phone',
        'remaining_display',
        'due_date',
        'status_badge',
        'sale',
        'created_at',
    ]
    list_filter = ['status', 'due_date', 'created_at', 'customer']
    search_fields = ['customer__name', 'customer__phone', 'customer_name', 'customer_phone', 'sale__receipt_number']
    ordering = ['-created_at']
    readonly_fields = [
        'sale',
        'customer',
        'customer_name',
        'customer_phone',
        'total_amount',
        'paid_amount',
        'remaining_amount',
        'due_date',
        'status',
        'created_at',
        'updated_at',
    ]

    @admin.display(description='Qolgan qarz', ordering='remaining_amount')
    def remaining_display(self, obj):
        return format_html(
            '<span style="font-family:monospace;font-weight:700">{}</span>',
            f'{float(obj.remaining_amount):,.0f} so\'m',
        )

    @admin.display(description='Holat')
    def status_badge(self, obj):
        colors = {
            'active': '#f59e0b',
            'paid': '#10b981',
            'overdue': '#ef4444',
        }
        color = colors.get(obj.status, '#64748b')
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;'
            'border-radius:10px;font-size:11px;font-weight:700">{}</span>',
            color,
            obj.get_status_display(),
        )


# ─────────────────────────────────────────────────────────────
# ADMIN SITE SOZLAMALARI
# ─────────────────────────────────────────────────────────────
admin.site.site_header  = '🛒 POS Pro — Admin Panel'
admin.site.site_title   = 'POS Pro'
admin.site.index_title  = 'Boshqaruv paneli'