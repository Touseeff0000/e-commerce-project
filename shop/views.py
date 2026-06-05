from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q
from django.core.paginator import Paginator
from django.contrib.auth import authenticate, login as auth_login, logout as auth_logout
from django.contrib.auth.models import User
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Product, ProductVariant, Order, OrderItem, Address, Payment, Category, Wishlist
from .cart import Cart
import uuid
try:
    import stripe
    from django.conf import settings
    stripe.api_key = settings.STRIPE_SECRET_KEY
    STRIPE_AVAILABLE = True
except ImportError:
    STRIPE_AVAILABLE = False

from django.core.paginator import Paginator
from django.db.models import Q

stripe.api_key = settings.STRIPE_SECRET_KEY

from django.http import HttpResponse
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

def home(request):
    products = list(Product.objects.all().order_by('-created_at')[:15])
    # Group products into chunks of 4 for the carousel slides
    featured_slides = [products[i:i + 4] for i in range(0, len(products), 4)]
    return render(request, 'home.html', {'featured_slides': featured_slides})

def products(request):
    products = Product.objects.all().order_by('-created_at')

    # Filtering
    categories = request.GET.getlist('category')
    if categories:
        query = Q()
        for cat in categories:
            if '-' in cat:
                parent_slug, sub_cat = cat.split('-', 1)
                # Map 'ties' to 'tie' for database query compatibility (e.g. "Men's Wear Tie")
                search_term = 'tie' if sub_cat in ['ties', 'tie'] else sub_cat
                item_query = Q(category__slug=parent_slug, name__icontains=search_term)
                # Avoid overlap between 'shirts' and 't-shirts'
                if sub_cat == 'shirts':
                    item_query &= ~Q(name__icontains='t-shirts')
                query |= item_query
            else:
                query |= Q(category__slug=cat)
        products = products.filter(query).distinct()

    sizes = request.GET.getlist('size')
    if sizes:
        products = products.filter(variants__size__in=sizes).distinct()

    # Sorting
    sort = request.GET.get('sort', 'newest')
    if sort == 'price_asc':
        products = products.order_by('base_price')
    elif sort == 'price_desc':
        products = products.order_by('-base_price')
    # fallback to newest already applied

    # Pagination
    paginator = Paginator(products, 9) # 9 products per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    # Pass current filters to context to retain state in template
    context = {
        'page_obj': page_obj,
        'selected_categories': categories,
        'selected_sizes': sizes,
        'current_sort': sort,
        'total_products': paginator.count,
    }
    return render(request, 'products.html', context)

def product_detail(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    return render(request, 'product_detail.html', {'product': product})

# --- CART VIEWS ---
def cart(request):
    cart = Cart(request)
    return render(request, 'cart.html', {'cart': cart})

def cart_add(request, product_id):
    cart = Cart(request)
    product = get_object_or_404(Product, id=product_id)
    # Get first variant for simplicity in this demo, or handle via form
    variant = product.variants.first() 
    if not variant:
        messages.error(request, "This product has no variants available.")
        return redirect('products')
        
    cart.add(variant=variant, quantity=1)
    messages.success(request, f"Added {product.name} to your cart.")
    return redirect('cart')

def cart_remove(request, variant_id):
    cart = Cart(request)
    variant = get_object_or_404(ProductVariant, id=variant_id)
    cart.remove(variant)
    messages.success(request, f"Removed {variant.product.name} from your cart.")
    return redirect('cart')

# --- CHECKOUT & PAYMENT VIEWS ---
@login_required
def checkout(request):
    cart = Cart(request)
    if len(cart) == 0:
        messages.error(request, "Your cart is empty.")
        return redirect('cart')

    if request.method == 'POST':
        # Get shipping info
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        phone = request.POST.get('phone')
        address_text = request.POST.get('address')
        city = request.POST.get('city')
        postal_code = request.POST.get('postal_code')
        payment_method = request.POST.get('paymentMethod')

        # Create Address
        address = Address.objects.create(
            user=request.user,
            phone=phone,
            city=city,
            area=postal_code,
            full_address=address_text
        )

        # Create Order
        order = Order.objects.create(
            user=request.user,
            address=address,
            total_amount=cart.get_total_price(),
            status='Pending'
        )

        # Create Order Items
        for item in cart:
            OrderItem.objects.create(
                order=order,
                variant=item['variant'],
                quantity=item['quantity'],
                price=item['price']
            )

        # Clear the cart
        cart.clear()

        # Handle Payment Routing
        if payment_method == 'cod':
            Payment.objects.create(
                order=order, method='COD', transaction_id=str(uuid.uuid4()), status='Pending', amount=order.total_amount
            )
            messages.success(request, "Your order has been placed successfully via Cash on Delivery!")
            return redirect('profile')
        elif payment_method == 'stripe':
            if not STRIPE_AVAILABLE:
                messages.error(request, "Stripe payment is currently unavailable. Please install the 'stripe' library.")
                return redirect('checkout')
            try:
                line_items = []
                for item in order.items.all():
                    line_items.append({
                        'price_data': {
                            'currency': 'pkr',
                            'product_data': {
                                'name': item.variant.product.name,
                            },
                            'unit_amount': int(item.price * 100), # Amount in paisas
                        },
                        'quantity': item.quantity,
                    })

                checkout_session = stripe.checkout.Session.create(
                    payment_method_types=['card'],
                    line_items=line_items,
                    mode='payment',
                    success_url=request.build_absolute_uri('/payment/success/') + '?session_id={CHECKOUT_SESSION_ID}',
                    cancel_url=request.build_absolute_uri('/payment/cancel/'),
                    metadata={
                        'order_id': order.id,
                        'user_id': request.user.id,
                    }
                )
                return redirect(checkout_session.url, code=303)
            except Exception as e:
                messages.error(request, f"Stripe error: {str(e)}")
                return redirect('checkout')
        else:
            # Route to simulated gateway for other methods
            return redirect('payment_process', order_id=order.id, method=payment_method)

    return render(request, 'checkout.html', {'cart': cart})

@login_required
def payment_success(request):
    session_id = request.GET.get('session_id')
    if session_id and STRIPE_AVAILABLE:
        session = stripe.checkout.Session.retrieve(session_id)
        order_id = session.metadata.get('order_id')
        order = get_object_or_404(Order, id=order_id)
        
        # Create Payment record
        Payment.objects.get_or_create(
            order=order,
            defaults={
                'method': 'STRIPE',
                'transaction_id': session.payment_intent,
                'status': 'Completed',
                'amount': order.total_amount
            }
        )
        order.status = 'Pending' # Or 'Paid' if you have that status
        order.save()
        messages.success(request, "Payment successful! Your order is being processed.")
    return redirect('profile')

@login_required
def payment_cancel(request):
    messages.warning(request, "Payment was cancelled.")
    return redirect('cart')

@login_required
def payment_process(request, order_id, method):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    if request.method == 'POST':
        # Simulate payment success
        transaction_id = f"TXN-{uuid.uuid4().hex[:10].upper()}"
        Payment.objects.create(
            order=order, method=method.upper(), transaction_id=transaction_id, status='Completed', amount=order.total_amount
        )
        # Update order status to Processing/Paid
        order.status = 'Pending' # Or 'Paid' depending on your flow
        order.save()
        
        messages.success(request, f"Payment successful! Transaction ID: {transaction_id}")
        return redirect('profile')

    return render(request, 'payment.html', {'order': order, 'method': method})

# --- AUTH & USER VIEWS ---
def login(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        try:
            user_obj = User.objects.get(email=email)
            user = authenticate(request, username=user_obj.username, password=password)
            if user is not None:
                auth_login(request, user)
                messages.success(request, f"Welcome back, {user.username}!")
                return redirect('home')
            else:
                messages.error(request, "Invalid email or password.")
        except User.DoesNotExist:
            messages.error(request, "User with this email does not exist.")
    return render(request, 'login.html')

def register(request):
    if request.method == 'POST':
        full_name = request.POST.get('full_name')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        
        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return render(request, 'register.html')
            
        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already registered.")
            return render(request, 'register.html')
            
        username = email.split('@')[0]
        if User.objects.filter(username=username).exists():
            username = f"{username}_{User.objects.count()}"
            
        user = User.objects.create_user(username=username, email=email, password=password)
        user.first_name = full_name
        user.save()
        
        auth_login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        messages.success(request, "Registration successful!")
        return redirect('home')
    return render(request, 'register.html')

def logout(request):
    auth_logout(request)
    messages.info(request, "You have been logged out.")
    return redirect('home')

@login_required
def profile(request):
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'update_profile':
            user = request.user
            user.first_name = request.POST.get('first_name')
            user.last_name = request.POST.get('last_name')
            user.email = request.POST.get('email')
            user.save()
            messages.success(request, 'Profile updated successfully!')
        elif action == 'add_address':
            Address.objects.create(
                user=request.user,
                phone=request.POST.get('phone'),
                city=request.POST.get('city'),
                area=request.POST.get('area'),
                full_address=request.POST.get('full_address')
            )
            messages.success(request, 'Address added successfully!')
        elif action == 'delete_address':
            address_id = request.POST.get('address_id')
            Address.objects.filter(id=address_id, user=request.user).delete()
            messages.success(request, 'Address deleted!')
        return redirect('profile')

    orders = request.user.orders.all().order_by('-created_at')
    addresses = request.user.addresses.all()
    wishlist_items = Wishlist.objects.filter(user=request.user)
    context = {
        'orders': orders,
        'addresses': addresses,
        'wishlist_items': wishlist_items
    }
    return render(request, 'profile.html', context)

@login_required
def generate_invoice(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    
    # Create a file-like buffer to receive PDF data.
    buffer = io.BytesIO()
    
    # Create the PDF object, using the buffer as its "file."
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    elements = []
    
    styles = getSampleStyleSheet()
    title_style = styles['Heading1']
    normal_style = styles['Normal']
    
    # Header
    elements.append(Paragraph(f"INVOICE - Order #{order.id}", title_style))
    elements.append(Spacer(1, 12))
    
    # Customer Info
    elements.append(Paragraph(f"Customer: {order.user.get_full_name() or order.user.username}", normal_style))
    elements.append(Paragraph(f"Email: {order.user.email}", normal_style))
    elements.append(Paragraph(f"Date: {order.created_at.strftime('%B %d, %Y')}", normal_style))
    elements.append(Paragraph(f"Status: {order.status}", normal_style))
    elements.append(Spacer(1, 12))
    
    # Shipping Address
    elements.append(Paragraph("<b>Shipping Address:</b>", normal_style))
    elements.append(Paragraph(f"{order.address.full_address}", normal_style))
    elements.append(Paragraph(f"{order.address.city}, {order.address.area}", normal_style))
    elements.append(Spacer(1, 24))
    
    # Table Header
    data = [['Product', 'Size/Color', 'Qty', 'Price', 'Total']]
    
    for item in order.items.all():
        data.append([
            item.variant.product.name,
            f"{item.variant.size} / {item.variant.color}",
            str(item.quantity),
            f"Rs. {item.price}",
            f"Rs. {item.quantity * item.price}"
        ])
    
    data.append(['', '', '', '<b>Grand Total</b>', f'<b>Rs. {order.total_amount}</b>'])
    
    # Table Styling
    table = Table(data, colWidths=[200, 100, 50, 80, 80])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.black),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -2), colors.whitesmoke),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    
    elements.append(table)
    elements.append(Spacer(1, 48))
    elements.append(Paragraph("Thank you for shopping with Cloth Shop!", styles['Italic']))
    
    # Build PDF
    doc.build(elements)
    
    # FileResponse sets the Content-Disposition header so that browsers
    # present the option to save the file.
    buffer.seek(0)
    return HttpResponse(buffer, content_type='application/pdf')

@login_required
def wishlist_toggle(request, product_id):
    product = get_object_or_404(Product, id=product_id)
    wishlist_item, created = Wishlist.objects.get_or_create(user=request.user, product=product)
    if not created:
        wishlist_item.delete()
        messages.info(request, f"{product.name} removed from wishlist.")
    else:
        messages.success(request, f"{product.name} added to wishlist!")
    return redirect(request.META.get('HTTP_REFERER', 'home'))

@login_required
def wishlist(request):
    items = Wishlist.objects.filter(user=request.user)
    return render(request, 'wishlist.html', {'wishlist_items': items})

@login_required
def orders(request):
    user_orders = request.user.orders.all().order_by('-created_at')
    return render(request, 'orders.html', {'orders': user_orders})

def about(request):
    return render(request, 'about.html')

def contact(request):
    return render(request, 'contact.html')

def faq(request):
    return render(request, 'faq.html')

def size_guide(request):
    return render(request, 'size_guide.html')

def shipping(request):
    return render(request, 'shipping.html')

def returns(request):
    return render(request, 'returns.html')

def admin_dashboard(request):
    if not request.user.is_staff:
        return redirect('home')
    return render(request, 'admin_dashboard.html')
