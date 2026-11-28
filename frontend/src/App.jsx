import { useState, useEffect } from "react";
import axios from "axios";
import { Chart as ChartJS, ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement } from 'chart.js';
import { Pie, Bar } from 'react-chartjs-2';

ChartJS.register(ArcElement, Tooltip, Legend, CategoryScale, LinearScale, BarElement);

const API = "http://127.0.0.1:8000";

// ---- status → colour map ----
const STATUS_STYLE = {
  urgent:       { bg: "#fde2e1", border: "#e53935", text: "#b71c1c", label: "🔴 URGENT"  },
  soon:         { bg: "#fff3e0", border: "#fb8c00", text: "#e65100", label: "🟠 SOON"    },
  fresh:        { bg: "#e8f5e9", border: "#43a047", text: "#1b5e20", label: "🟢 FRESH"   },
  expired:      { bg: "#eceff1", border: "#546e7a", text: "#263238", label: "⚫ EXPIRED" },
  out_of_stock: { bg: "#f5f5f5", border: "#9e9e9e", text: "#616161", label: "⚪ OUT OF STOCK" },
};

function StatusBadge({ status }) {
  const s = STATUS_STYLE[status] || STATUS_STYLE.fresh;
  return (
    <span style={{
      background: s.bg, color: s.text, border: `1px solid ${s.border}`,
      padding: "2px 8px", borderRadius: 10, fontSize: 12, fontWeight: 600,
    }}>{s.label}</span>
  );
}

// ---- 1. INVENTORY PAGE ----
function InventoryPage({ items, onDelete, onAdd, form, setForm }) {
  return (
    <div>
      <h2>📦 Inventory</h2>
      <form onSubmit={onAdd} style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 16 }}>
        <input required placeholder="Name" value={form.name}
          onChange={e => setForm({ ...form, name: e.target.value })} />
        <input required type="number" step="0.1" placeholder="Qty" value={form.quantity}
          onChange={e => setForm({ ...form, quantity: e.target.value })} style={{ width: 80 }} />
        <input placeholder="Unit" value={form.unit}
          onChange={e => setForm({ ...form, unit: e.target.value })} style={{ width: 70 }} />
        <input required type="date" value={form.expiry_date}
          onChange={e => setForm({ ...form, expiry_date: e.target.value })} />
        <button type="submit">+ Add</button>
      </form>
      <table style={{ width: "100%", borderCollapse: "collapse" }}>
        <thead>
          <tr style={{ background: "#f5f5f5", textAlign: "left" }}>
            <th style={th}>Name</th><th style={th}>Qty</th><th style={th}>Unit</th>
            <th style={th}>Expiry</th><th style={th}>Status</th><th style={th}></th>
          </tr>
        </thead>
        <tbody>
          {items.length === 0 && (
            <tr><td colSpan={6} style={{ padding: 16, textAlign: "center", color: "#888" }}>
              No items yet — add one above.
            </td></tr>
          )}
          {items.map(i => (
            <tr key={i.id} style={{ borderBottom: "1px solid #eee" }}>
              <td style={td}>{i.name}</td>
              <td style={td}>{i.quantity}</td>
              <td style={td}>{i.unit}</td>
              <td style={td}>{i.expiry_date}</td>
              <td style={td}><StatusBadge status={i.status} /></td>
              <td style={td}>
                <button onClick={() => onDelete(i.id)}
                  style={{ color: "#c62828", background: "none", border: "none", cursor: "pointer" }}>
                  🗑
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// ---- 2. CHAT PAGE ----
function ChatPage() {
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [thread, setThread] = useState([]);

  const send = async (e) => {
    e?.preventDefault();
    if (!message.trim() || loading) return;
    const userMsg = message.trim();
    setMessage("");
    
    const newThread = [...thread, { role: "user", text: userMsg }];
    setThread(newThread);
    setLoading(true);

    try {
      const history = newThread.slice(-5).map(m => ({ role: m.role, text: m.text }));

      const res = await axios.post(`${API}/ai/chat/`, { 
        message: userMsg, history: history 
      }, { timeout: 120000 });

      setThread(t => [...t, {
        role: "ai",
        text: res.data.ai_suggestion,
        expiring: res.data.expiring_items,
        consumed: res.data.consumed_items,
      }]);
    } catch (err) {
      setThread(t => [...t, { role: "ai", text: "⚠️ Error: " + (err.response?.data?.detail || err.message) }]);
    } finally {
      setLoading(false);
    }
  };

  const consumeRecipe = async (items, index) => {
    try {
      await axios.post(`${API}/groceries/consume/`, { items: items });
      alert("✅ Inventory updated! You can check the Inventory tab.");
      setThread(t => t.map((msg, i) => i === index ? { ...msg, consumed: [] } : msg));
    } catch (err) {
      alert("Error updating inventory: " + err.message);
    }
  };

  return (
    <div>
      <h2>🤖 Smart Assistant</h2>
      <div style={{ display: "flex", gap: 8, marginBottom: 12, flexWrap: "wrap" }}>
        {["What is expiring soon?", "What can I cook tonight?", "Do I have broccoli?"].map(q => (
          <button key={q} onClick={() => setMessage(q)} style={{ fontSize: 12 }}>{q}</button>
        ))}
      </div>
      <div style={{ minHeight: 300, border: "1px solid #ddd", borderRadius: 8, padding: 12, marginBottom: 12 }}>
        {thread.length === 0 && <p style={{ color: "#888" }}>Ask the AI anything about your pantry…</p>}
        {thread.map((m, i) => (
          <div key={i} style={{ textAlign: m.role === "user" ? "right" : "left", margin: "8px 0" }}>
            <div style={{
              display: "inline-block", background: m.role === "user" ? "#d1f2d1" : "#f5f5f5",
              padding: 10, borderRadius: 8, maxWidth: "80%", textAlign: "left",
            }}>
              {m.role === "ai" && m.expiring && m.expiring.length > 0 && (
                <div style={{ marginBottom: 8, fontSize: 12 }}>
                  <strong>Expiring items:</strong>
                  <table style={{ borderCollapse: "collapse", marginTop: 4 }}>
                    <tbody>
                      {m.expiring.map((e, j) => (
                        <tr key={j}>
                          <td style={{ paddingRight: 8 }}>{e.name}</td>
                          <td style={{ paddingRight: 8 }}>{e.quantity}{e.unit}</td>
                          <td style={{ paddingRight: 8 }}>{e.expiry_date}</td>
                          <td><StatusBadge status={e.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <hr style={{ margin: "8px 0", border: "none", borderTop: "1px dashed #ccc" }} />
                </div>
              )}
              <div style={{ whiteSpace: "pre-wrap" }}>{m.text}</div>
              {m.role === "ai" && m.consumed && m.consumed.length > 0 && (
                <button 
                  onClick={() => consumeRecipe(m.consumed, i)}
                  style={{
                    marginTop: 12, padding: "8px 16px", background: "#2e7d32", 
                    color: "white", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: "bold"
                  }}
                >
                  ✅ I Made This
                </button>
              )}
            </div>
          </div>
        ))}
        {loading && <p style={{ color: "#888", fontStyle: "italic" }}>💭 AI is thinking… (first call can take 10–20 s)</p>}
      </div>
      <form onSubmit={send} style={{ display: "flex", gap: 8 }}>
        <input style={{ flex: 1 }} value={message}
          onChange={e => setMessage(e.target.value)}
          placeholder="e.g. What can I cook with spinach and eggs?" />
        <button type="submit" disabled={loading || !message.trim()}>
          {loading ? "…" : "Send ➤"}
        </button>
      </form>
    </div>
  );
}

// ---- 3. SHOPPING LIST PAGE ----
function ShoppingPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  const fetchList = async () => {
    setLoading(true);
    try {
      const res = await axios.get(`${API}/ai/shopping-list/`);
      setData(res.data);
    } catch (err) {
      alert("Error fetching shopping list: " + err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <h2>🛒 Smart Shopping List</h2>
      <p style={{ color: "#666" }}>Items that are currently out of stock or running low (quantity ≤ 1).</p>
      <button onClick={fetchList} disabled={loading} style={{ padding: "10px 20px", marginBottom: 20, cursor: "pointer", background: "#2e7d32", color: "white", border: "none", borderRadius: 8, fontWeight: "bold" }}>
        {loading ? "🤖 AI is generating list..." : "✨ Generate Shopping List"}
      </button>
      {data && (
        <div style={{ background: "#fff", padding: 20, borderRadius: 12, border: "1px solid #ddd" }}>
          <p style={{ fontSize: 16, fontStyle: "italic", color: "#1b5e20", marginBottom: 20 }}>
            "{data.shopping_list}"
          </p>
          {data.items.length === 0 ? (
            <p style={{ color: "#888" }}>Nothing to buy right now!</p>
          ) : (
            <table style={{ width: "100%", borderCollapse: "collapse" }}>
              <thead>
                <tr style={{ background: "#f5f5f5", textAlign: "left" }}>
                  <th style={{ padding: 8 }}>Buy</th>
                  <th style={{ padding: 8 }}>Item</th>
                  <th style={{ padding: 8 }}>Current Stock</th>
                  <th style={{ padding: 8 }}>Status</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item, i) => (
                  <tr key={i} style={{ borderBottom: "1px solid #eee" }}>
                    <td style={{ padding: 8 }}><input type="checkbox" defaultChecked /></td>
                    <td style={{ padding: 8, fontWeight: "bold" }}>{item.name}</td>
                    <td style={{ padding: 8 }}>{item.current_quantity} {item.unit}</td>
                    <td style={{ padding: 8 }}><StatusBadge status={item.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
}

// ---- 4. DASHBOARD ----
function Dashboard({ items }) {
  const urgent = items.filter(i => i.status === "urgent").length;
  const soon = items.filter(i => i.status === "soon").length;
  const fresh = items.filter(i => i.status === "fresh").length;
  const expired = items.filter(i => i.status === "expired").length;
  const outOfStock = items.filter(i => i.status === "out_of_stock").length;

  // Pie Chart Data
  const pieData = {
    labels: ['🔴 Urgent', '🟠 Soon', '🟢 Fresh', '⚫ Expired', '⚪ Out of Stock'],
    datasets: [{
      data: [urgent, soon, fresh, expired, outOfStock],
      backgroundColor: ['#e53935', '#fb8c00', '#43a047', '#546e7a', '#9e9e9e'],
      borderWidth: 1,
    }],
  };

  // Bar Chart Data
  const sortedItems = [...items].sort((a, b) => b.quantity - a.quantity).slice(0, 8);
  const barData = {
    labels: sortedItems.map(i => i.name),
    datasets: [{
      label: 'Quantity in Stock',
      data: sortedItems.map(i => i.quantity),
      backgroundColor: '#1e88e5',
      borderRadius: 6,
    }],
  };

  const pieOptions = { plugins: { legend: { position: 'bottom' } }, maintainAspectRatio: false };
  const barOptions = { plugins: { legend: { display: false } }, maintainAspectRatio: false, scales: { y: { beginAtZero: true } } };

  return (
    <div>
      <h2>📊 Dashboard</h2>
      
      {/* Stat Cards */}
      <div style={{ display: "flex", gap: 16, flexWrap: "wrap", marginBottom: 30 }}>
        {[
          { label: "Urgent",  count: urgent, color: "#e53935" },
          { label: "Soon",    count: soon,   color: "#fb8c00" },
          { label: "Fresh",   count: fresh,  color: "#43a047" },
          { label: "Total",   count: items.length, color: "#1e88e5" },
        ].map(s => (
          <div key={s.label} style={{
            background: "#fff", border: `2px solid ${s.color}`, borderRadius: 12,
            padding: "16px 24px", minWidth: 140, boxShadow: "0 2px 4px rgba(0,0,0,0.05)"
          }}>
            <div style={{ fontSize: 32, fontWeight: 700, color: s.color }}>{s.count}</div>
            <div style={{ color: "#555" }}>{s.label} items</div>
          </div>
        ))}
      </div>

      {/* Charts */}
      <div style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
        {/* Pie Chart */}
        <div style={{ flex: 1, minWidth: 300, background: "#fff", padding: 24, borderRadius: 12, border: "1px solid #ddd", height: 400, boxShadow: "0 2px 4px rgba(0,0,0,0.05)" }}>
          <h3 style={{ marginTop: 0, textAlign: "center", color: "#333" }}>Expiry Status</h3>
          {items.length > 0 ? (
            <Pie data={pieData} options={pieOptions} />
          ) : (
            <p style={{ textAlign: "center", color: "#888", marginTop: 100 }}>Add items to see chart</p>
          )}
        </div>

        {/* Bar Chart */}
        <div style={{ flex: 1, minWidth: 300, background: "#fff", padding: 24, borderRadius: 12, border: "1px solid #ddd", height: 400, boxShadow: "0 2px 4px rgba(0,0,0,0.05)" }}>
          <h3 style={{ marginTop: 0, textAlign: "center", color: "#333" }}>Top Stock Quantities</h3>
          {items.length > 0 ? (
            <Bar data={barData} options={barOptions} />
          ) : (
            <p style={{ textAlign: "center", color: "#888", marginTop: 100 }}>Add items to see chart</p>
          )}
        </div>
      </div>
    </div>
  );
}

// ---- MAIN APP ----
export default function App() {
  const [page, setPage] = useState("inventory");
  const [items, setItems] = useState([]);
  const [form, setForm] = useState({ name: "", quantity: "", unit: "pcs", expiry_date: "" });

  const PAGE_NAMES = {
    inventory: "Inventory",
    chat: "Assistant",
    shopping: "Shopping List",
    dashboard: "Dashboard",
  };

  const loadItems = async () => {
    const res = await axios.get(`${API}/groceries/`);
    setItems(res.data);
  };

  useEffect(() => { loadItems(); }, []);

  const addItem = async (e) => {
    e.preventDefault();
    await axios.post(`${API}/groceries/`, {
      ...form,
      quantity: parseFloat(form.quantity),
    });
    setForm({ name: "", quantity: "", unit: "pcs", expiry_date: "" });
    await loadItems();
  };

  const deleteItem = async (id) => {
    if (!window.confirm("Mark this item as 'Out of Stock'?")) return;
    await axios.put(`${API}/groceries/${id}/empty`); 
    await loadItems();
  };

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", maxWidth: 1000, margin: "0 auto", padding: 20 }}>
      <header style={{ display: "flex", alignItems: "center", gap: 24, borderBottom: "2px solid #eee", paddingBottom: 12, marginBottom: 20 }}>
        <h1 style={{ margin: 0 }}>🛒 SmartGrocery</h1>
        <nav style={{ display: "flex", gap: 8 }}>
          {["inventory", "chat", "shopping", "dashboard"].map(p => (
            <button key={p} onClick={() => setPage(p)}
              style={{
                padding: "6px 14px", borderRadius: 8, cursor: "pointer",
                border: "1px solid #ccc",
                background: page === p ? "#2e7d32" : "#fff",
                color: page === p ? "#fff" : "#333",
              }}>
              {PAGE_NAMES[p]}
            </button>
          ))}
        </nav>
        <span style={{ marginLeft: "auto", color: "#888", fontSize: 12 }}>AI: qwen2.5:3b-instruct</span>
      </header>

      {page === "inventory" && (
        <InventoryPage items={items} onDelete={deleteItem} onAdd={addItem} form={form} setForm={setForm} />
      )}
      {page === "chat" && <ChatPage />}
      {page === "shopping" && <ShoppingPage />}
      {page === "dashboard" && <Dashboard items={items} />}
    </div>
  );
}

// ---- shared cell styles ----
const th = { padding: 8 };
const td = { padding: 8 };