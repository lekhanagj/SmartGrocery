from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from pydantic import BaseModel
import httpx
from datetime import date, timedelta
from typing import Optional
import models
import json
from database import SessionLocal, engine

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="SmartGrocery AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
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

class ChatRequest(BaseModel):
    message: str    

# ---------- Helpers ----------
def classify_expiry(expiry_date: date) -> str:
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
        "status": classify_expiry(g.expiry_date),
    }

# ---------- Routes ----------
@app.get("/")
def root():
    return {"message": "SmartGrocery AI backend is running"}

@app.post("/groceries/")
def add_grocery(item: GroceryCreate, db: Session = Depends(get_db)):
    db_item = models.Grocery(**item.model_dump())
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return to_response(db_item)

@app.get("/groceries/")
def list_groceries(db: Session = Depends(get_db)):
    items = db.query(models.Grocery).all()
    return [to_response(i) for i in items]

@app.delete("/groceries/{item_id}")
def delete_grocery(item_id: int, db: Session = Depends(get_db)):
    item = db.query(models.Grocery).filter(models.Grocery.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    db.delete(item)
    db.commit()
    return {"deleted": item_id}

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

# ---------- AI Chat (Ollama + Qwen2.5) ----------
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:3b-instruct"

def build_inventory_context(db: Session) -> str:
    items = db.query(models.Grocery).all()
    if not items:
        return "The pantry is currently empty."
    lines = []
    for g in items:
        status = classify_expiry(g.expiry_date)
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
            "status": classify_expiry(g.expiry_date),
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

    prompt = f"""You are SmartGrocery, a helpful pantry assistant.
You MUST answer using ONLY the inventory data below. Do not invent items.

FULL INVENTORY:
{inventory}

ITEMS EXPIRING WITHIN 5 DAYS:
{expiring_text}

USER QUESTION: {req.message}

Rules for your answer:
1. Answer in 3-6 short sentences.
2. Do NOT re-list the expiring items — they are already displayed in a table.
3. Focus on cooking suggestions and practical advice.
4. You MUST return a JSON object with two keys: "suggestion" (your text response) and "consumed_items" (a list of items and quantities needed for the recipe). If no recipe is suggested, "consumed_items" should be [].

Example JSON format:
{{
  "suggestion": "You can make a spinach omelet using 2 eggs and 100g of spinach.",
  "consumed_items": [
    {{"name": "Eggs", "quantity": 2}},
    {{"name": "Spinach", "quantity": 100}}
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
            consumed = parsed.get("consumed_items", [])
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

    prompt = f"""You are SmartGrocery, a helpful pantry assistant.
The user needs to go grocery shopping. Here are the items that are currently out of stock or running very low:
{items_text}

Write a short, encouraging 2-sentence message to the user about their shopping list.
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
                {"name": i.name, "current_quantity": i.quantity, "unit": i.unit, "status": classify_expiry(i.expiry_date)}
                for i in low_stock_items
            ]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))