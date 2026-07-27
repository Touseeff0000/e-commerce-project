import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from shop.models import Product, Category, ProductVariant

def seed_local_data():
    base_path = "static/data"
    categories_map = {
        "men": "Men's Wear",
        "women": "Women's Wear",
        "children": "Kids",
        "accessories": "Accessories"
    }

    # First, ensure categories exist
    for slug, name in categories_map.items():   
        Category.objects.get_or_create(slug=slug, defaults={'name': name})

    # Clear existing products to avoid duplicates if desired
    # Product.objects.all().delete()

    for gender_slug, gender_name in categories_map.items():
        gender_dir = os.path.join(base_path, gender_slug)
        if not os.path.exists(gender_dir):
            continue
            
        category_obj = Category.objects.get(slug=gender_slug)
        
        for sub_cat in os.listdir(gender_dir):
            sub_dir = os.path.join(gender_dir, sub_cat)
            if not os.path.isdir(sub_dir):
                continue
            
            # Sub-categories (shirts, pants, etc.)
            # For simplicity, we assign everything to the main category (Men/Women/Kids)
            # but we can use sub_cat for the name
            
            for img_file in os.listdir(sub_dir):
                if img_file.lower().endswith(('.jpeg', '.jpg', '.png', '.jfif')):
                    name = f"{gender_name} {sub_cat.capitalize()} - {img_file.split('.')[0]}"
                    price = 1500 if gender_slug == "children" else 2500
                    
                    # Use relative path for static files
                    img_relative_path = f"/static/data/{gender_slug}/{sub_cat}/{img_file}"
                    
                    product, created = Product.objects.get_or_create(
                        name=name,
                        category=category_obj,
                        defaults={
                            'description': f"Premium quality {sub_cat} for {gender_name}. Comfortable and stylish.",
                            'base_price': price,
                            'image_url': img_relative_path
                        }
                    )
                    
                    if created:
                        # Add some variants
                        for size in ['S', 'M', 'L', 'XL']:
                            sku = f"{gender_slug[:1].upper()}-{sub_cat[:2].upper()}-{product.id}-{size}"
                            ProductVariant.objects.get_or_create(
                                sku=sku,
                                defaults={
                                    'product': product,
                                    'size': size,
                                    'color': 'Default',
                                    'stock': 50
                                }
                            )
                        print(f"Created Product: {name}")

if __name__ == "__main__":
    seed_local_data()
    print("Seeding complete!")
