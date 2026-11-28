"""Populate the SmartGrocery database with demo data.
Usage:  python seed.py
"""
from datetime import date, timedelta
import models
from database import SessionLocal, engine

models.Base.metadata.create_all(bind=engine)

TODAY = date.today()

demo_items = [
    # --- Original 7 Items ---
    {"name": "Milk",      "quantity": 1,   "unit": "L",    "category": "dairy",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=2)},
    {"name": "Spinach",   "quantity": 200, "unit": "g",    "category": "vegetable", "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=3)},
    {"name": "Tomatoes",  "quantity": 4,   "unit": "pcs",  "category": "vegetable", "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=4)},
    {"name": "Eggs",      "quantity": 6,   "unit": "pcs",  "category": "poultry",   "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=5)},
    {"name": "Bread",     "quantity": 1,   "unit": "loaf", "category": "bakery",    "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=7)},
    {"name": "Butter",    "quantity": 200, "unit": "g",    "category": "dairy",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=45)},
    {"name": "Rice",      "quantity": 2,   "unit": "kg",   "category": "grain",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=180)},
    
    # --- 10 Additional Everyday Items ---
    {"name": "Chicken",   "quantity": 500, "unit": "g",    "category": "meat",      "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=1)},  # Urgent
    {"name": "Yogurt",    "quantity": 1,   "unit": "cup",  "category": "dairy",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=6)},  # Fresh
    {"name": "Onions",    "quantity": 3,   "unit": "pcs",  "category": "vegetable", "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=14)}, # Fresh
    {"name": "Garlic",    "quantity": 1,   "unit": "bulb", "category": "vegetable", "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=30)}, # Fresh
    {"name": "Cheese",    "quantity": 150, "unit": "g",    "category": "dairy",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=12)}, # Fresh
    {"name": "Apples",    "quantity": 4,   "unit": "pcs",  "category": "fruit",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=8)},  # Fresh
    {"name": "Bananas",   "quantity": 6,   "unit": "pcs",  "category": "fruit",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=4)},  # Soon
    {"name": "Pasta",     "quantity": 1,   "unit": "box",  "category": "grain",     "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=365)},# Fresh
    {"name": "Olive Oil", "quantity": 1,   "unit": "bottle","category": "pantry",   "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=400)},# Fresh
    {"name": "Carrots",   "quantity": 5,   "unit": "pcs",  "category": "vegetable", "purchase_date": TODAY, "expiry_date": TODAY + timedelta(days=10)}, # Fresh
]

db = SessionLocal()
try:
    if db.query(models.Grocery).count() > 0:
        print("DB already has items — skipping seed.")
    else:
        for item in demo_items:
            db.add(models.Grocery(**item))
        db.commit()
        print(f"Successfully seeded {len(demo_items)} demo items.")
finally:
    db.close()