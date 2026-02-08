from django.urls import path, include
from . import views

urlpatterns = [

    # Product pages
    path('', views.product_list, name='product_list'),
    path('products/<slug:slug>/', views.product_detail, name='product_detail'),

    # Cart actions
    path('cart/', views.view_cart, name='view_cart'),
    path('cart/add/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/increase/<int:product_id>/', views.increase_quantity, name='increase_quantity'),
    path('cart/decrease/<int:product_id>/', views.decrease_quantity, name='decrease_quantity'),
    path('cart/remove/<int:product_id>/', views.remove_from_cart, name='remove_from_cart'),

    # Checkout & orders
    path('checkout/', views.checkout, name='checkout'),
    path('orders/', views.my_orders, name='my_orders'),
    path('orders/<int:order_id>/', views.order_detail, name='order_detail'),
    path('order/success/', views.order_success, name='order_success'),

    # 🔥 RAZORPAY (THIS WAS MISSING)
    path('payment/<int:order_id>/', views.create_razorpay_order, name='create_razorpay_order'),
    path('payment/verify/', views.verify_payment, name='verify_payment'),

    # User profile & wishlist
    path('profile/', views.profile, name='profile'),
    path('signup/', views.profile, name='signup'),
    path('wishlist/', views.wishlist, name='wishlist'),
    path('wishlist/toggle/<int:product_id>/', views.toggle_wishlist, name='toggle_wishlist'),

    # API endpoints
    path('api/products/', views.ProductListAPI.as_view(), name='api_product_list'),
    path('api/products/<slug:slug>/', views.ProductDetailAPI.as_view(), name='api_product_detail'),
    path('api/', include('products.api_urls')),
]
