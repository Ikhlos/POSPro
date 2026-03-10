from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # POS
    path('pos/', views.pos_view, name='pos'),
    path('pos/search/', views.search_products, name='search_products'),
    path('pos/cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('pos/cart/update/<int:product_id>/', views.update_cart_item, name='update_cart_item'),
    path('pos/cart/remove/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('pos/cart/clear/', views.clear_cart, name='clear_cart'),
    path('pos/checkout/', views.checkout, name='checkout'),

    # Receipt
    path('receipt/<int:sale_id>/', views.receipt_view, name='receipt'),
    path('receipt/<int:sale_id>/print/', views.receipt_print, name='receipt_print'),

    # Sales
    path('sales/', views.sales_list, name='sales_list'),

    # Debts (manager/admin)
    path('debts/', views.debt_list, name='debt_list'),

    # Products (manager)
    path('products/', views.product_list, name='product_list'),
    path('products/create/', views.product_create, name='product_create'),
    path('products/<int:product_id>/update/', views.product_update, name='product_update'),
    path('products/<int:product_id>/stock/', views.add_stock, name='add_stock'),

    # Categories
    path('categories/create/', views.category_create, name='category_create'),
]