from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.db import transaction
from django.core.paginator import Paginator
from django.contrib import messages
from django.conf import settings

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.renderers import JSONRenderer

# ✅ Razorpay SDK REMOVED
# import razorpay  ❌

# ✅ Built-in / compatible imports
import requests
import base64
import hmac
import hashlib

from .models import Product, Order, OrderItem, Wishlist
from .serializers import ProductSerializer


# ================= PRODUCT LIST =================
def product_list(request):
    try:
        query = request.GET.get('q', '')
        sort = request.GET.get('sort', '')
        products = Product.objects.filter(is_available=True)

        if query:
            products = products.filter(name__icontains=query)

        if sort == 'price_low':
            products = products.order_by('price')
        elif sort == 'price_high':
            products = products.order_by('-price')
        else:
            products = products.order_by('-created_at')

        paginator = Paginator(products, 8)
        page_obj = paginator.get_page(request.GET.get('page'))

        return render(request, 'products/product_list.html', {
            'page_obj': page_obj,
            'query': query,
            'sort': sort
        })
    except Exception:
        messages.error(request, "Unable to load products")
        return redirect('/')


# ================= PRODUCT DETAIL =================
def product_detail(request, slug):
    try:
        product = get_object_or_404(Product, slug=slug, is_available=True)
        return render(request, 'products/product_detail.html', {'product': product})
    except Exception:
        messages.error(request, "Product not found")
        return redirect('product_list')


# ================= CART HELPERS =================
def _get_cart(request):
    return request.session.setdefault('cart', {})


def _save_cart(request, cart):
    request.session['cart'] = cart
    request.session.modified = True


# ================= CART ACTIONS =================
@require_POST
def add_to_cart(request, product_id):
    try:
        cart = _get_cart(request)
        product = get_object_or_404(Product, id=product_id, is_available=True)
        pid = str(product.id)

        if cart.get(pid, 0) < product.stock:
            cart[pid] = cart.get(pid, 0) + 1
            messages.success(request, "Product added to cart")
        else:
            messages.warning(request, "Stock limit reached")

        _save_cart(request, cart)
        return redirect(request.META.get('HTTP_REFERER', 'product_list'))
    except Exception:
        messages.error(request, "Unable to add product to cart")
        return redirect('product_list')


def view_cart(request):
    try:
        cart = _get_cart(request)
        products = []
        total = 0

        db_products = Product.objects.filter(id__in=cart.keys())
        for product in db_products:
            qty = cart.get(str(product.id), 0)
            subtotal = product.price * qty
            product.quantity = qty
            product.subtotal = subtotal
            total += subtotal
            products.append(product)

        return render(request, 'products/product_cart.html', {
            'products': products,
            'total': total
        })
    except Exception:
        messages.error(request, "Unable to load cart")
        return redirect('product_list')


@require_POST
def increase_quantity(request, product_id):
    try:
        cart = _get_cart(request)
        product = get_object_or_404(Product, id=product_id)
        pid = str(product.id)

        if pid in cart and cart[pid] < product.stock:
            cart[pid] += 1
        else:
            messages.warning(request, "No more stock available")

        _save_cart(request, cart)
        return redirect('view_cart')
    except Exception:
        messages.error(request, "Error updating cart")
        return redirect('view_cart')


@require_POST
def decrease_quantity(request, product_id):
    try:
        cart = _get_cart(request)
        pid = str(product_id)

        if pid in cart:
            cart[pid] -= 1
            if cart[pid] <= 0:
                cart.pop(pid)

        _save_cart(request, cart)
        return redirect('view_cart')
    except Exception:
        messages.error(request, "Error updating cart")
        return redirect('view_cart')


@require_POST
def remove_from_cart(request, product_id):
    try:
        cart = _get_cart(request)
        cart.pop(str(product_id), None)
        _save_cart(request, cart)
        return redirect('view_cart')
    except Exception:
        messages.error(request, "Unable to remove item")
        return redirect('view_cart')


# ================= CHECKOUT =================
@login_required
@transaction.atomic
def checkout(request):
    try:
        cart = _get_cart(request)
        if not cart:
            messages.warning(request, "Your cart is empty")
            return redirect('view_cart')

        cart_items = []
        total = 0
        products = Product.objects.select_for_update().filter(id__in=cart.keys())

        for product in products:
            qty = cart.get(str(product.id), 0)
            if qty > product.stock:
                messages.error(request, f"{product.name} is out of stock")
                return redirect('view_cart')

            subtotal = product.price * qty
            total += subtotal
            cart_items.append({
                'product': product,
                'quantity': qty,
                'subtotal': subtotal
            })

        if request.method == 'POST':
            payment_method = request.POST.get('payment_method', 'cod')

            order = Order.objects.create(
                user=request.user,
                full_name=request.POST.get('full_name'),
                address=request.POST.get('address'),
                city=request.POST.get('city'),
                phone=request.POST.get('phone'),
                total_amount=total,
                payment_method=payment_method,
                status='PENDING'
            )

            OrderItem.objects.bulk_create([
                OrderItem(
                    order=order,
                    product=item['product'],
                    quantity=item['quantity'],
                    price=item['product'].price
                ) for item in cart_items
            ])

            # COD
            if payment_method == 'cod':
                for item in cart_items:
                    product = item['product']
                    product.stock -= item['quantity']
                    product.save()

                request.session['cart'] = {}
                request.session.modified = True

                order.status = 'CONFIRMED'
                order.save()

                messages.success(request, "Order placed successfully (COD)")
                return redirect('order_success')

            # ONLINE
            return redirect('create_razorpay_order', order.id)

        return render(request, 'products/checkout.html', {
            'cart_items': cart_items,
            'total': total
        })
    except Exception:
        messages.error(request, "Checkout failed. Please try again.")
        return redirect('view_cart')


# ================= RAZORPAY (NO SDK) =================
@login_required
def create_razorpay_order(request, order_id):
    try:
        order = Order.objects.get(id=order_id, user=request.user)

        key_id = settings.RAZORPAY_KEY_ID
        key_secret = settings.RAZORPAY_KEY_SECRET

        auth = base64.b64encode(
            f"{key_id}:{key_secret}".encode()
        ).decode()

        url = "https://api.razorpay.com/v1/orders"
        payload = {
            "amount": int(order.total_amount * 100),
            "currency": "INR",
            "payment_capture": 1
        }
        headers = {
            "Authorization": f"Basic {auth}",
            "Content-Type": "application/json"
        }

        response = requests.post(url, json=payload, headers=headers)
        data = response.json()

        if response.status_code != 200:
            raise Exception(data)

        order.razorpay_order_id = data["id"]
        order.save()
        return render(request, 'products/razorpay_payment.html', {
       'order': order,
       'razorpay_key': key_id,
       'amount_paisa': int(order.total_amount * 100)
    })
        
    except Exception:
        messages.error(request, "Unable to initiate payment")
        return redirect('checkout')


@require_POST
@login_required
@transaction.atomic
def verify_payment(request):
    try:
        order_id = request.POST.get("order_id")
        rp_payment_id = request.POST.get("razorpay_payment_id")
        rp_order_id = request.POST.get("razorpay_order_id")
        rp_signature = request.POST.get("razorpay_signature")

        order = Order.objects.select_for_update().get(
            id=order_id,
            user=request.user,
            razorpay_order_id=rp_order_id
        )

        generated_signature = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode(),
            f"{rp_order_id}|{rp_payment_id}".encode(),
            hashlib.sha256
        ).hexdigest()

        if generated_signature != rp_signature:
            order.status = "FAILED"
            order.save()
            messages.error(request, "Payment verification failed")
            return redirect("checkout")

        order.status = "PAID"
        order.razorpay_payment_id = rp_payment_id
        order.razorpay_signature = rp_signature
        order.save()

        for item in order.items.all():
            product = item.product
            product.stock -= item.quantity
            product.save()

        request.session["cart"] = {}
        request.session.modified = True

        messages.success(request, "Payment successful")
        return redirect("order_success")
    except Exception:
        messages.error(request, "Payment failed")
        return redirect("checkout")


# ================= ORDERS =================
@login_required
def my_orders(request):
    try:
        orders = request.user.orders.prefetch_related('items__product')
        return render(request, 'products/my_orders.html', {'orders': orders})
    except Exception:
        messages.error(request, "Unable to load orders")
        return redirect('profile')


@login_required
def order_detail(request, order_id):
    try:
        order = get_object_or_404(Order, id=order_id, user=request.user)
        return render(request, 'products/order_detail.html', {'order': order})
    except Exception:
        messages.error(request, "Order not found")
        return redirect('my_orders')


@login_required
def order_success(request):
    return render(request, 'products/order_success.html')


# ================= WISHLIST =================
@login_required
def toggle_wishlist(request, product_id):
    try:
        product = get_object_or_404(Product, id=product_id)
        obj, created = Wishlist.objects.get_or_create(user=request.user, product=product)
        if not created:
            obj.delete()
        return redirect(request.META.get('HTTP_REFERER', '/'))
    except Exception:
        messages.error(request, "Wishlist error")
        return redirect('product_list')


@login_required
def wishlist(request):
    try:
        items = Wishlist.objects.filter(user=request.user).select_related('product')
        return render(request, 'products/wishlist.html', {'items': items})
    except Exception:
        messages.error(request, "Unable to load wishlist")
        return redirect('profile')


# ================= APIs =================
class ProductListAPI(APIView):
    renderer_classes = [JSONRenderer]

    def get(self, request):
        try:
            products = Product.objects.filter(is_available=True)
            serializer = ProductSerializer(products, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception:
            return Response(
                {"error": "Unable to fetch products"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ProductDetailAPI(APIView):
    renderer_classes = [JSONRenderer]

    def get(self, request, slug):
        try:
            product = get_object_or_404(Product, slug=slug, is_available=True)
            serializer = ProductSerializer(product)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Exception:
            return Response(
                {"error": "Product not found"},
                status=status.HTTP_404_NOT_FOUND
            )


@login_required
def profile(request):
    return render(request, 'products/profile.html')
