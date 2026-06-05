from django.test import TestCase, Client
from shop.models import Category, Product

class CategoryFilterTestCase(TestCase):
    def setUp(self):
        # Create a category
        self.men_category = Category.objects.create(name="Men's Wear", slug="men")
        
        # Create some products
        Product.objects.create(
            category=self.men_category,
            name="Men's Wear Tie - 1",
            description="A premium tie",
            base_price=1500
        )
        Product.objects.create(
            category=self.men_category,
            name="Men's Wear Shirts - 1",
            description="A premium shirt",
            base_price=2500
        )

    def test_tie_category_filter(self):
        c = Client()
        # Query for ties using the ties query parameter
        response = c.get('/products', {'category': 'men-ties'})
        self.assertEqual(response.status_code, 200)
        
        # Verify only the tie is returned
        products = list(response.context['page_obj'])
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0].name, "Men's Wear Tie - 1")
