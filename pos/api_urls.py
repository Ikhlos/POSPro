from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from . import api_views

urlpatterns = [
    # Auth
    path('auth/token/',         TokenObtainPairView.as_view(),  name='token_obtain'),
    path('auth/token/refresh/', TokenRefreshView.as_view(),     name='token_refresh'),
    path('auth/me/',            api_views.MeView.as_view(),     name='api_me'),

    # Dashboard
    path('dashboard/',          api_views.DashboardView.as_view(), name='api_dashboard'),

    # POS
    path('pos/products/',       api_views.PosProductsView.as_view(),  name='api_pos_products'),
    path('pos/categories/',     api_views.CategoryListView.as_view(), name='api_pos_categories'),
    path('pos/sales/',          api_views.CreateSaleView.as_view(),   name='api_create_sale'),

    # Products (manager)
    path('products/',           api_views.ProductListCreateView.as_view(), name='api_products'),
    path('products/<int:pk>/',  api_views.ProductDetailView.as_view(),     name='api_product_detail'),
    path('products/categories/', api_views.CategoryListView.as_view(),     name='api_categories'),

    # Sales
    path('sales/',              api_views.SaleListView.as_view(),   name='api_sales'),
    path('sales/<int:pk>/',     api_views.SaleDetailView.as_view(), name='api_sale_detail'),

    # Debts
    path('debts/',              api_views.DebtListView.as_view(),       name='api_debts'),
    path('debts/<int:pk>/pay/', api_views.DebtPayView.as_view(),        name='api_debt_pay'),
]