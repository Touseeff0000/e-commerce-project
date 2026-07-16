# E-Commerce Clothing Platform

A Django-based e-commerce web application with product catalog, cart, wishlist, and checkout flow, including JazzCash/EasyPaisa payment gateway integration.

## Features

- Product catalog with categories and product detail pages
- Shopping cart and wishlist functionality
- Checkout flow with JazzCash/EasyPaisa payment gateway integration, handling success and failure states
- Admin-side dashboard for managing products, orders, and stock

## Tech Stack

Python · Django · JavaScript · Bootstrap · SQLite

## Project Structure

- `core/` — project settings and configuration
- `shop/` — main app: products, cart, orders, checkout
- `templates/` — HTML templates
- `static/` — CSS, JS, and static assets
- `seed_data.py` — script to populate sample product data

## Getting Started

1. Clone the repo and create a virtual environment
2. Install dependencies: `pip install -r requirements.txt`
3. Run migrations: `python manage.py migrate`
4. Seed sample data (optional): `python manage.py runscript seed_data` (or `python seed_data.py`, depending on how it's wired up)
5. Start the server: `python manage.py runserver`
