from django.contrib import admin
from .models import Category, Product, Order, OrderItem


# ==========================
# 📂 CATEGORY ADMIN
# ==========================
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'created_at')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)
    ordering = ('name',)


# ==========================
# 🛍 PRODUCT ADMIN
# ==========================
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'category',
        'price',
        'stock',
        'is_available',
        'created_at',
    )
    list_filter = ('is_available', 'category')
    list_editable = ('price', 'stock', 'is_available')
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    ordering = ('-created_at',)
    list_per_page = 20


# ==========================
# 🧾 ORDER ITEM INLINE
# ==========================
class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('product', 'quantity', 'price')
    can_delete = False


# ==========================
# 📦 ORDER ADMIN
# ==========================
@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'full_name',
        'phone',
        'total_amount',
        'status',
        'created_at',
    )
    list_filter = ('status', 'created_at')
    search_fields = ('full_name', 'phone')
    ordering = ('-created_at',)
    inlines = [OrderItemInline]

    # 👇 CUSTOMER DETAILS READ-ONLY
    readonly_fields = (
        'full_name',
        'phone',
        'address',
        'city',
        'total_amount',
        'created_at',
    )

    fieldsets = (
        ('Customer Info', {
            'fields': ('full_name', 'phone', 'address', 'city')
        }),
        ('Order Details', {
            'fields': ('status', 'total_amount', 'created_at')
        }),
    )

    actions = ['mark_as_shipped', 'mark_as_delivered']

    @admin.action(description='Mark selected orders as Shipped')
    def mark_as_shipped(self, request, queryset):
        queryset.update(status='shipped')

    @admin.action(description='Mark selected orders as Delivered')
    def mark_as_delivered(self, request, queryset):
        queryset.update(status='delivered')
