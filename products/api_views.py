from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404

from .models import Product, Wishlist


# =======================
# CART APIs
# =======================

class AddToCartAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, product_id):
        cart = request.session.setdefault('cart', {})
        product = get_object_or_404(Product, id=product_id, is_available=True)

        pid = str(product.id)

        if cart.get(pid, 0) >= product.stock:
            return Response(
                {"error": "Out of stock"},
                status=status.HTTP_400_BAD_REQUEST
            )

        cart[pid] = cart.get(pid, 0) + 1
        request.session.modified = True

        return Response(
            {"message": "Product added to cart"},
            status=status.HTTP_200_OK
        )


class ViewCartAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart = request.session.get('cart', {})
        products = Product.objects.filter(id__in=cart.keys())

        data = []
        total = 0

        for product in products:
            qty = cart.get(str(product.id), 0)
            subtotal = product.price * qty
            total += subtotal

            data.append({
                "id": product.id,
                "name": product.name,
                "price": product.price,
                "quantity": qty,
                "subtotal": subtotal
            })

        return Response({
            "items": data,
            "total": total
        }, status=status.HTTP_200_OK)


class UpdateCartAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, product_id):
        action = request.data.get("action")
        cart = request.session.get('cart', {})
        product = get_object_or_404(Product, id=product_id)

        pid = str(product_id)

        if pid not in cart:
            return Response(
                {"error": "Product not in cart"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if action == "increase" and cart[pid] < product.stock:
            cart[pid] += 1

        elif action == "decrease":
            cart[pid] -= 1
            if cart[pid] <= 0:
                cart.pop(pid)

        request.session.modified = True
        return Response(
            {"message": "Cart updated"},
            status=status.HTTP_200_OK
        )


class RemoveFromCartAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, product_id):
        cart = request.session.get('cart', {})
        cart.pop(str(product_id), None)
        request.session.modified = True

        return Response(
            {"message": "Item removed"},
            status=status.HTTP_200_OK
        )


# =======================
# WISHLIST APIs
# =======================

class ToggleWishlistAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, product_id):
        product = get_object_or_404(Product, id=product_id)

        obj, created = Wishlist.objects.get_or_create(
            user=request.user,
            product=product
        )

        if not created:
            obj.delete()
            return Response(
                {"message": "Removed from wishlist"},
                status=status.HTTP_200_OK
            )

        return Response(
            {"message": "Added to wishlist"},
            status=status.HTTP_201_CREATED
        )


class WishlistListAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        items = Wishlist.objects.filter(user=request.user).select_related('product')

        data = []
        for item in items:
            data.append({
                "id": item.product.id,
                "name": item.product.name,
                "price": item.product.price,
            })

        return Response(data, status=status.HTTP_200_OK)
