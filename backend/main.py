from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
import httpx
from datetime import date, timedelta
from typing import Optional
import models
import json
import re # Added for the safety net
from database import SessionLocal, engine

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="SmartGrocery AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ---------- Pydantic schemas ----------
class GroceryCreate(BaseModel):
    name: str
    quantity: float
    unit: str = "pcs"
    category: Optional[str] = ""
    purchase_date: Optional[date] = None
    expiry_date: date

class ChatMessage(BaseModel):
    role: str
    text: str

class ChatRequest(BaseModel):
    message: str
    history: list[ChatMessage] = []

# ---------- Helpers ----------
def classify_expiry(quantity: float, expiry_date: date) -> str:
    if quantity <= 0:
        return "out_of_stock"
        
    delta = (expiry_date - date.today()).days
    if delta < 0:
        return "expired"
    elif delta <= 2:
        return "urgent"
    elif delta <= 5:
        return "soon"
    return "fresh"

def to_response(g: models.Grocery) -> dict:
    return {
        "id": g.id,
        "name": g.name,
        "quantity": g.quantity,
        "unit": g.unit,
        "category": g.category,
        "purchase_date": g.purchase_date,
        "expiry_date": g.expiry_date,
        "status": classify_expiry(g.quantity, g.expiry_date),
    }

# ---------- Routes ----------
@app.get("/")
def root():
    return {"message": "SmartGrocery AI backend is running"}

@app.post("/groceries/")
def add_grocery(item: GroceryCreate, db: Session = Depends(get_db)):
    existing_item = db.query(models.Grocery).filter(
        models.Grocery.name.ilike(item.name)
    ).first()

    if existing_item:
        existing_item.quantity += item.quantity
        existing_item.expiry_date = item.expiry_date
        existing_item.unit = item.unit
        db.commit()
        db.refresh(existing_item)
        return to_response(existing_item)
    
    db_item = models.Grocery(**item.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return to_response(db_item)

@app.get("/groceries/")
def list_groceries(db: Session = Depends(get_db)):
    items = db.query(models.Grocery).all()
    return [to_response(i) for i in items]

@app.put("/groceries/{item_id}/empty")
def empty_grocery(item_id: int, db: Session = Depends(get_db)):
    item = db.query(models.Grocery).filter(models.Grocery.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    item.quantity = 0.0
    db.commit()
    return to_response(item)

# ---------- Consume Endpoint ----------
class ConsumeItem(BaseModel):
    name: str
    quantity: float

class ConsumeRequest(BaseModel):
    items: list[ConsumeItem]

@app.post("/groceries/consume/")
def consume_groceries(req: ConsumeRequest, db: Session = Depends(get_db)):
    updated_items = []
    for req_item in req.items:
        db_item = db.query(models.Grocery).filter(
            models.Grocery.name.ilike(f"%{req_item.name}%")
        ).first()
        
        if db_item:
            new_qty = max(0.0, db_item.quantity - req_item.quantity)
            db_item.quantity = new_qty
            updated_items.append({"name": db_item.name, "new_quantity": new_qty})
            
    db.commit()
    return {"status": "success", "updated": updated_items}

# ---------- AI Chat ----------
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b-instruct"

def build_inventory_context(db: Session) -> str:
    # Only show items that are actually in stock
    items = db.query(models.Grocery).filter(models.Grocery.quantity > 0).all()
    if not items:
        return "The pantry is currently empty (all items are out of stock)."
    lines = []
    for g in items:
        status = classify_expiry(g.quantity, g.expiry_date)
        lines.append(
            f"- {g.name}: {g.quantity}{g.unit}, "
            f"expires {g.expiry_date} ({status})"
        )
    return "\n".join(lines)

def get_expiring_items(db: Session, within_days: int = 5) -> list:
    threshold = date.today() + timedelta(days=within_days)
    items = (
        db.query(models.Grocery)
        .filter(models.Grocery.expiry_date <= threshold)
        .filter(models.Grocery.expiry_date >= date.today() - timedelta(days=1))
        .filter(models.Grocery.quantity > 0) 
        .order_by(models.Grocery.expiry_date.asc())
        .all()
    )
    return [
        {
            "name": g.name,
            "quantity": g.quantity,
            "unit": g.unit,
            "expiry_date": g.expiry_date.isoformat(),
            "status": classify_expiry(g.quantity, g.expiry_date),
        }
        for g in items
    ]

@app.post("/ai/chat/")
async def ai_chat(req: ChatRequest, db: Session = Depends(get_db)):
    inventory = build_inventory_context(db)
    expiring = get_expiring_items(db, within_days=5)
    expiring_text = (
        "\n".join(
            [f"- {e['name']} ({e['quantity']}{e['unit']}), expires {e['expiry_date']} [{e['status']}]" for e in expiring]
        )
        or "No items are expiring in the next 5 days."
    )

    # Format history
    history_text = ""
    if req.history:
        history_text = "\nPREVIOUS CONVERSATION:\n" + "\n".join(
            [f"{msg.role.upper()}: {msg.text}" for msg in req.history]
        )

    prompt = f"""You are SmartGrocery, a helpful pantry chef.
You MUST answer using the inventory data below.

FULL INVENTORY:
{inventory}

ITEMS EXPIRING WITHIN 5 DAYS:
{expiring_text}

USER QUESTION: {req.message}
{history_text}

STRICT RULES:
1. If the user asks what to cook, suggest ONE specific recipe (e.g., "Spinach and Tomato Frittata").
2. The recipe MUST use the expiring items. You may also assume the user has basic pantry staples (salt, pepper, oil, water, flour, sugar, pasta, rice) even if they aren't listed. DO NOT assume they have specialty items (meat, cheese, specific vegetables) unless listed.
3. Provide a brief 3-step preparation guide for the recipe.
4. If the user asks about an item not in the inventory, say "You are out of [item]."
5. If the user says "how to prepare that" or asks a follow-up, use the context of your previous suggestion.
6. Return a JSON object with two keys: "suggestion" (your response with the recipe and steps) and "consumed_items" (a list of the main inventory items used). The "quantity" MUST be a pure number (float/int). Do NOT include units like 'cup' or 'pcs' in the quantity field.

Example JSON format:
{{
  "suggestion": "You can make a Spinach and Tomato Frittata! Here is how to prepare it:\\n1. Whisk 6 eggs with salt and pepper.\\n2. Sauté the spinach and tomatoes in a pan with oil.\\n3. Pour the eggs over the vegetables and cook until set.",
  "consumed_items": [
    {{"name": "Eggs", "quantity": 6}},
    {{"name": "Spinach", "quantity": 100}},
    {{"name": "Tomatoes", "quantity": 2}}
  ]
}}
"""

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                OLLAMA_URL,
                json={
                    "model": OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                },
            )
            resp.raise_for_status()
            
        data = resp.json()
        raw_response = data.get("response", "").strip()
        
        if raw_response.startswith("```json"):
            raw_response = raw_response[7:-3].strip()
        elif raw_response.startswith("```"):
            raw_response = raw_response[3:-3].strip()

        try:
            parsed = json.loads(raw_response)
            suggestion = parsed.get("suggestion", raw_response)
            raw_consumed = parsed.get("consumed_items", [])
            
            # --- PYTHON SAFETY NET ---
            # Force the quantity to be a float, stripping out any text units like "1.0cup"
            cleaned_consumed = []
            for item in raw_consumed:
                try:
                    qty_str = str(item.get("quantity", 0))
                    qty_match = re.findall(r"[-+]?(?:\d*\.*\d+)", qty_str)
                    qty_float = float(qty_match[0]) if qty_match else 0.0
                    
                    cleaned_consumed.append({
                        "name": item.get("name", "Unknown"),
                        "quantity": qty_float
                    })
                except Exception:
                    pass # Skip invalid items
            consumed = cleaned_consumed
            
        except json.JSONDecodeError:
            suggestion = raw_response
            consumed = []

        return {
            "expiring_items": expiring,
            "ai_suggestion": suggestion,
            "consumed_items": consumed,
            "model": OLLAMA_MODEL,
        }
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="Ollama timed out (try a shorter question).")
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"Ollama error: {e}")

# ---------- Smart Shopping List ----------
@app.get("/ai/shopping-list/")
async def generate_shopping_list(db: Session = Depends(get_db)):
    low_stock_items = db.query(models.Grocery).filter(models.Grocery.quantity <= 1.0).all()
    
    if not low_stock_items:
        return {
            "shopping_list": "You are fully stocked! Nothing to buy right now.",
            "items": []
        }

    items_text = "\n".join([f"- {i.name} (currently {i.quantity} {i.unit})" for i in low_stock_items])

    prompt = f"""You are SmartGrocery, a strict pantry assistant.
The user needs to go grocery shopping. Here are the items that are currently out of stock or running very low:
{items_text}

Write a short, encouraging 2-sentence message to the user about their shopping list.
STRICT RULE: Do NOT invent any items that are not on the list above.
Return ONLY a raw JSON object with one key: "message".
Example:
{{"message": "Looks like you're almost out of milk! Grab some on your next trip to the store."}}
"""

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                OLLAMA_URL,
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            )
            resp.raise_for_status()
            
        data = resp.json()
        raw_response = data.get("response", "").strip()
        
        if raw_response.startswith("```json"):
            raw_response = raw_response[7:-3].strip()
        elif raw_response.startswith("```"):
            raw_response = raw_response[3:-3].strip()

        try:
            parsed = json.loads(raw_response)
            ai_message = parsed.get("message", "Here is your shopping list.")
        except json.JSONDecodeError:
            ai_message = "Here is your shopping list based on your current inventory."

        return {
            "shopping_list": ai_message,
            "items": [
                {"name": i.name, "current_quantity": i.quantity, "unit": i.unit, "status": classify_expiry(i.quantity, i.expiry_date)}
                for i in low_stock_items
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))