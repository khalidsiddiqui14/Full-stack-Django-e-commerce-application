from django.urls import path
from .api_views import (
    AddToCartAPI,
    ViewCartAPI,
    UpdateCartAPI,
    RemoveFromCartAPI,
    ToggleWishlistAPI,
    WishlistListAPI
)

urlpatterns = [
    path('cart/add/<int:product_id>/', AddToCartAPI.as_view()),
    path('cart/', ViewCartAPI.as_view()),
    path('cart/update/<int:product_id>/', UpdateCartAPI.as_view()),
    path('cart/remove/<int:product_id>/', RemoveFromCartAPI.as_view()),
    path('wishlist/', WishlistListAPI.as_view()),
    path('wishlist/toggle/<int:product_id>/', ToggleWishlistAPI.as_view()),
]
