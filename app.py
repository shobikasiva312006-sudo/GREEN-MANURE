
import sqlite3, random, string, io, base64, urllib.parse, urllib.request, threading
from datetime import datetime, timedelta
import qrcode
from flask import Flask, request, session, redirect, render_template_string

app = Flask(__name__)
app.secret_key = "greenmanure123"
DB_NAME = "greenmanure.db"

OWNER_NAME = "Shobika"
OWNER_PHONE = "9962131384"
OWNER_EMAIL = "shobikasiva312006@gmail.com"
OWNER_ADDRESS = "Tamil Nadu"
OWNER_UPI = "9962131384@axl"
NTFY_TOPIC = "greenmanure-shobika-9962131384-order"

def notify_owner(title, message):
    def send():
        try:
            req = urllib.request.Request(
                "https://ntfy.sh/" + NTFY_TOPIC,
                data=message.encode("utf-8"),
                headers={"Title": title, "Priority": "urgent", "Tags": "bell,moneybag"},
                method="POST")
            urllib.request.urlopen(req, timeout=10)
        except Exception as e:
            print("Notification error:", e)
    threading.Thread(target=send, daemon=True).start()

def db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT,
        weight TEXT, price INTEGER, mrp INTEGER, stock INTEGER,
        description TEXT, emoji TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, customer TEXT,
        phone TEXT, address TEXT, pincode TEXT, items TEXT, total INTEGER,
        payment TEXT, status TEXT, date TEXT, utr TEXT,
        packed_date TEXT, shipped_date TEXT, delivered_date TEXT,
        cancelled_date TEXT, expected_delivery TEXT)""")
    cols = [r[1] for r in c.execute("PRAGMA table_info(orders)")]
    for col in ["utr", "packed_date", "shipped_date", "delivered_date", "cancelled_date", "expected_delivery"]:
        if col not in cols:
            c.execute(f"ALTER TABLE orders ADD COLUMN {col} TEXT")
    conn.commit()
    return conn

def setup_products():
    conn = db()
    conn.execute("DELETE FROM products")
    products = [
        ("Cow Dung Manure","Cow Dung","10 kg",399,650,50,"Sun dried powdered cow dung manure. All crops ku best.","COW"),
        ("Goat Manure","Goat Manure","10 kg",449,699,50,"High nitrogen goat manure. Fast growth ku best.","GOAT"),
        ("Hen Manure","Hen Manure","10 kg",429,679,50,"Chicken manure, phosphorus rich. Flower and fruit ku best.","HEN"),
    ]
    conn.executemany("INSERT INTO products(name,category,weight,price,mrp,stock,description,emoji) VALUES(?,?,?,?,?,?,?,?)", products)
    conn.commit()
    conn.close()

def today():
    return datetime.now().strftime("%d-%m-%Y %I:%M %p")

def expected_delivery_date():
    return (datetime.now() + timedelta(days=14)).strftime("%d-%m-%Y %I:%M %p")

def owner_message(o):
    msg = "NEW ORDER - GREENMANURE\n"
    msg += "Order ID: " + o["order_id"] + "\n"
    msg += "Ordered Date: " + o["date"] + "\n"
    msg += "Expected Delivery: " + (o["expected_delivery"] or "-") + "\n"
    msg += "Customer: " + o["customer"] + "\n"
    msg += "Phone: " + o["phone"] + "\n"
    msg += "Address: " + o["address"] + "\n"
    msg += "Pincode: " + o["pincode"] + "\n"
    msg += "Products: " + o["items"] + "\n"
    msg += "Total: Rs." + str(o["total"]) + "\n"
    msg += "Payment: " + o["payment"] + "\n"
    msg += "UTR: " + (o["utr"] or "-")
    whatsapp = "https://wa.me/91" + OWNER_PHONE + "?text=" + urllib.parse.quote(msg)
    email = "mailto:" + OWNER_EMAIL + "?subject=" + urllib.parse.quote("New Order " + o["order_id"]) + "&body=" + urllib.parse.quote(msg)
    return whatsapp, email

def cart_items():
    cart = session.get("cart", {})
    conn = db()
    items = []
    total = 0
    for pid, qty in cart.items():
        p = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
        if p:
            items.append({"p": p, "qty": qty, "subtotal": p["price"] * qty})
            total += p["price"] * qty
    conn.close()
    delivery = 0 if total >= 999 or total == 0 else 79
    return items, total, delivery

def tracking_html(status, o=None):
    o = o or {}
    if status == "Cancelled":
        when = o.get("cancelled_date") or ""
        return f'<div class="cancel-box">Order Cancelled<br><small>{when}</small></div>'
    delivered_text = o.get("delivered_date") or ("Expected: " + o["expected_delivery"] if o.get("expected_delivery") else "")
    steps = [
        ("Ordered", o.get("date") or ""),
        ("Packed", o.get("packed_date") or ""),
        ("Shipped", o.get("shipped_date") or ""),
        ("Delivered", delivered_text),
    ]
    level = {"Pending":0, "Paid - Verify":0, "Packed":1, "Shipped":2, "Delivered":3}.get(status, 0)
    html = '<div class="timeline">'
    for i, (name, when) in enumerate(steps):
        cls = "done" if i < level else "current" if i == level else ""
        mark = "OK" if i < level else str(i + 1)
        if status == "Delivered":
            cls = "done"
            mark = "OK"
        date_html = f'<br><small>{when}</small>' if when else ""
        html += f'<div class="step {cls}"><div class="dot">{mark}</div><p>{name}{date_html}</p></div>'
    html += "</div>"
    return html

STYLE = """
<!DOCTYPE html><html><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>GREENMANURE</title><style>
*{box-sizing:border-box}body{font-family:Arial;background:#f0fdf4;margin:0;color:#14532d}
.top{background:#166534;color:white;padding:15px 20px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:10px;position:sticky;top:0}
.top a{color:white;text-decoration:none;margin:0 8px;font-weight:bold}
.wrap{padding:20px;max-width:1200px;margin:auto}
.hero{background:linear-gradient(120deg,#bbf7d0,#fef9c3);padding:30px;border-radius:15px;text-align:center}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:15px;margin-top:15px}
.card{background:white;padding:18px;border-radius:15px;box-shadow:0 3px 10px #0002;margin:12px 0}
.emoji{font-size:40px;font-weight:bold;text-align:center;background:#dcfce7;border-radius:12px;padding:35px;color:#166534}
.price{font-size:26px;font-weight:bold;color:#166534}
.mrp{text-decoration:line-through;color:gray}.off{color:green;font-weight:bold}
.btn{display:inline-block;background:#16a34a;color:white;padding:10px 15px;border:0;border-radius:8px;cursor:pointer;text-decoration:none;margin:3px}
.orange{background:#f97316}.red{background:#dc2626}.blue{background:#2563eb}.purple{background:#9333ea}
input,select,textarea{padding:11px;margin:5px;width:250px;max-width:95%;border:1px solid #ccc;border-radius:8px}
textarea{width:95%;min-height:80px}
table{width:100%;border-collapse:collapse;background:white}
th,td{padding:12px;border-bottom:1px solid #ddd;text-align:left}
.center{max-width:650px;margin:30px auto;text-align:center}
.info{background:#dcfce7;padding:15px;border-radius:10px;margin:10px 0}
.delivery{background:#fef9c3;padding:15px;border-radius:10px;margin:10px 0;font-weight:bold}
.badge{background:#fef08a;padding:5px 10px;border-radius:20px}
.footer{background:#14532d;color:white;text-align:center;padding:25px;margin-top:30px}
.footer a{color:#bbf7d0}
.timeline{display:flex;justify-content:space-between;margin:25px 0;position:relative}
.timeline:before{content:"";position:absolute;top:15px;left:10%;right:10%;height:4px;background:#ddd}
.step{text-align:center;width:25%;position:relative;z-index:1}
.dot{width:32px;height:32px;border-radius:50%;background:#ddd;color:white;line-height:32px;margin:auto;font-weight:bold;font-size:12px}
.step.done .dot{background:#16a34a}
.step.current .dot{background:#f97316;box-shadow:0 0 0 6px #ffedd5}
.step p{font-size:13px;margin:6px 0}
.step small{color:#555;font-size:11px}
.badge-status{color:white;padding:6px 12px;border-radius:20px;font-weight:bold;display:inline-block}
.st-Pending{background:#2563eb}.st-Packed{background:#f97316}
.st-Shipped{background:#9333ea}.st-Delivered{background:#16a34a}
.st-Cancelled{background:#dc2626}.st-Paid{background:#0891b2}
.cancel-box{background:#fee2e2;color:#991b1b;padding:15px;border-radius:10px;text-align:center;font-weight:bold;margin:15px 0}
</style><script>
let audioCtx = null;
function beep(){
  if(!audioCtx){ audioCtx = new (window.AudioContext || window.webkitAudioContext)(); }
  if(audioCtx.state === "suspended"){ audioCtx.resume(); }
  for(let i=0;i<3;i++){
    setTimeout(function(){
      let o = audioCtx.createOscillator();
      let g = audioCtx.createGain();
      o.type = "sine";
      o.frequency.value = 880;
      g.gain.value = 0.3;
      o.connect(g); g.connect(audioCtx.destination);
      o.start(); o.stop(audioCtx.currentTime + 0.3);
    }, i*450);
  }
}
function orderBeep(form){
  beep();
  let btn = form.querySelector("button");
  if(btn){ btn.disabled = true; btn.innerText = "Order Placing..."; }
  setTimeout(function(){ form.submit(); }, 1500);
  return false;
}
window.onload = function(){
  if(window.location.pathname.startsWith("/success/")){
    beep();
    document.body.addEventListener("click", beep, {once:true});
  }
};
</script></head><body>
<div class="top"><div><a href="/">GREENMANURE</a></div>
<div><a href="/">Home</a><a href="/cart">Cart ({{cart_count}})</a>
<a href="/my_orders">My Orders</a><a href="/contact">Owner</a>
<a href="/admin">Admin</a></div></div><div class="wrap">
"""

FOOTER = """
</div><div class="footer"><h3>GREENMANURE</h3>
<p>Owner: {{owner_name}}<br>
Phone: <a href="tel:{{owner_phone}}">{{owner_phone}}</a> |
<a href="https://wa.me/91{{owner_phone}}">WhatsApp</a><br>
Email: {{owner_email}}<br>{{owner_address}}</p></div></body></html>
"""

def page(html, **kw):
    kw.update(cart_count=sum(session.get("cart", {}).values()),
        owner_name=OWNER_NAME, owner_phone=OWNER_PHONE,
        owner_email=OWNER_EMAIL, owner_address=OWNER_ADDRESS)
    return render_template_string(STYLE + html + FOOTER, **kw)

@app.route("/")
def home():
    conn = db()
    products = conn.execute("SELECT * FROM products").fetchall()
    conn.close()
    return page("""
    <div class="hero"><h1>Natural Manure</h1>
    <p>Cow Dung | Goat Manure | Hen Manure</p>
    <div class="info">Owner: <b>{{owner_name}}</b> | {{owner_phone}} | {{owner_email}}</div>
    <button class="btn orange" onclick="beep()">Test Beep Sound</button>
    <a class="btn blue" href="/test_notify">Test Mobile Notification</a></div>
    <div class="grid">{% for p in products %}
    <div class="card"><div class="emoji">{{p.emoji}}</div>
    <span class="badge">{{p.category}}</span><h2>{{p.name}}</h2>
    <p><b>{{p.weight}}</b> | {{p.description}}</p>
    <p>Seller: {{owner_name}} - {{owner_phone}}</p>
    <p><span class="price">Rs.{{p.price}}</span> <span class="mrp">Rs.{{p.mrp}}</span>
    <span class="off">{{((p.mrp-p.price)*100//p.mrp)}}% OFF</span></p>
    <p><b>Delivery: 2 Weeks</b></p>
    <a class="btn" href="/product/{{p.id}}">View</a>
    <a class="btn orange" href="/add_cart/{{p.id}}">Add to Cart</a>
    <a class="btn blue" href="/buy_now/{{p.id}}">Buy Now</a></div>
    {% endfor %}</div>""", products=products)

@app.route("/test_notify")
def test_notify():
    notify_owner("GREENMANURE Test", "Shobika, mobile notification work aagudhu! Order vandha ippadi dhaan sound varum.")
    return page("""<div class="card center"><h1>Notification Anupiyachu</h1>
    <p>Un mobile la ntfy app la sound oda notification vandhudha paaru.</p>
    <p>Varalana ntfy app la topic correct-a subscribe panniya nu check pannu:<br>
    <b>greenmanure-shobika-9962131384-order</b></p>
    <a class="btn" href="/">Home</a></div>""")

@app.route("/contact")
def contact():
    return page("""<div class="card center"><div class="emoji">OWNER</div>
    <h1>Owner Details</h1><div class="info"><h2>{{owner_name}}</h2>
    <p>Phone: {{owner_phone}}</p><p>Email: {{owner_email}}</p>
    <p>{{owner_address}}</p><p>UPI: {{owner_upi}}</p></div>
    <a class="btn" href="tel:{{owner_phone}}">Call</a>
    <a class="btn" href="https://wa.me/91{{owner_phone}}">WhatsApp</a>
    <a class="btn orange" href="mailto:{{owner_email}}">Email</a></div>""", owner_upi=OWNER_UPI)

@app.route("/product/<int:pid>")
def product(pid):
    conn = db()
    p = conn.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    conn.close()
    if not p:
        return "Product not found"
    return page("""<div class="card center"><div class="emoji">{{p.emoji}}</div>
    <h1>{{p.name}}</h1><p>{{p.weight}} | {{p.description}}</p>
    <p class="price">Rs.{{p.price}} <span class="mrp">Rs.{{p.mrp}}</span></p>
    <div class="delivery">Order pannina 2 weeks la delivery<br>
    Expected Delivery: {{expected}}</div>
    <div class="info">Owner: <b>{{owner_name}}</b> | {{owner_phone}}</div>
    <a class="btn orange" href="/add_cart/{{p.id}}">Add to Cart</a>
    <a class="btn blue" href="/buy_now/{{p.id}}">Buy Now</a></div>""",
    p=p, expected=expected_delivery_date())

@app.route("/add_cart/<int:pid>")
def add_cart(pid):
    cart = session.get("cart", {})
    cart[str(pid)] = cart.get(str(pid), 0) + 1
    session["cart"] = cart
    return redirect("/cart")

@app.route("/buy_now/<int:pid>")
def buy_now(pid):
    session["cart"] = {str(pid): 1}
    return redirect("/checkout")

@app.route("/cart")
def cart():
    items, total, delivery = cart_items()
    return page("""<h1>My Cart</h1>
    {% if items %}<table><tr><th>Product</th><th>Price</th><th>Qty</th><th>Total</th><th></th></tr>
    {% for i in items %}<tr><td>{{i.p.name}}</td><td>Rs.{{i.p.price}}</td>
    <td><a href="/qty/{{i.p.id}}/-1">-</a> {{i.qty}} <a href="/qty/{{i.p.id}}/1">+</a></td>
    <td>Rs.{{i.subtotal}}</td><td><a href="/remove/{{i.p.id}}">Remove</a></td></tr>{% endfor %}</table>
    <div class="info"><h2>Total: Rs.{{total+delivery}}</h2></div>
    <div class="delivery">Expected Delivery: {{expected}}</div>
    <a class="btn orange" href="/checkout">Place Order</a>
    {% else %}<div class="card center"><h2>Cart Empty</h2>
    <a class="btn" href="/">Shop Now</a></div>{% endif %}""",
    items=items, total=total, delivery=delivery, expected=expected_delivery_date())

@app.route("/qty/<int:pid>/<int:change>")
def qty(pid, change):
    cart = session.get("cart", {})
    cart[str(pid)] = cart.get(str(pid), 0) + change
    if cart[str(pid)] <= 0:
        del cart[str(pid)]
    session["cart"] = cart
    return redirect("/cart")

@app.route("/remove/<int:pid>")
def remove(pid):
    cart = session.get("cart", {})
    cart.pop(str(pid), None)
    session["cart"] = cart
    return redirect("/cart")

@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    items, total, delivery = cart_items()
    if not items:
        return redirect("/")
    grand = total + delivery
    if request.method == "POST":
        order_id = "GM" + "".join(random.choices(string.digits, k=8))
        item_text = ", ".join([i["p"]["name"] + " " + i["p"]["weight"] + " x" + str(i["qty"]) for i in items])
        ordered = today()
        expected = expected_delivery_date()
        conn = db()
        conn.execute("INSERT INTO orders(order_id,customer,phone,address,pincode,items,total,payment,status,date,utr,expected_delivery) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (order_id, request.form["name"], request.form["phone"], request.form["address"],
             request.form["pincode"], item_text, grand, request.form["payment"],
             "Pending", ordered, "", expected))
        conn.commit()
        conn.close()
        notify_owner("NEW ORDER - GREENMANURE",
            f"Order ID: {order_id}\nCustomer: {request.form['name']}\nPhone: {request.form['phone']}\n"
            f"Products: {item_text}\nTotal: Rs.{grand}\nPayment: {request.form['payment']}\n"
            f"Ordered: {ordered}\nExpected Delivery: {expected}")
        session["cart"] = {}
        if request.form["payment"] == "UPI":
            return redirect("/pay/" + order_id)
        return redirect("/success/" + order_id)
    return page("""<div class="card center"><h1>Checkout</h1>
    <div class="info">{% for i in items %}<p>{{i.p.name}} x{{i.qty}} = Rs.{{i.subtotal}}</p>{% endfor %}
    <h2>Total: Rs.{{grand}}</h2><p>Owner: {{owner_name}} - {{owner_phone}}</p></div>
    <div class="delivery">Ordered Date: {{ordered}}<br>
    Expected Delivery: {{expected}}<br>(2 Weeks)</div>
    <form method="post" onsubmit="return orderBeep(this)">
    <input name="name" placeholder="Your Name" required><br>
    <input name="phone" placeholder="Phone 10 digits" pattern="[0-9]{10}" required><br>
    <textarea name="address" placeholder="Full Address" required></textarea><br>
    <input name="pincode" placeholder="Pincode 6 digits" pattern="[0-9]{6}" required><br>
    <select name="payment"><option>COD</option><option>UPI</option></select><br>
    <button class="btn orange" type="submit">Confirm Order</button></form></div>""",
    items=items, grand=grand, ordered=today(), expected=expected_delivery_date())

@app.route("/pay/<order_id>", methods=["GET", "POST"])
def pay(order_id):
    conn = db()
    o = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    if not o:
        conn.close()
        return "Order not found"
    if request.method == "POST":
        utr = request.form.get("utr", "").strip()
        if len(utr) < 8:
            conn.close()
            return "Correct UTR podu"
        conn.execute("UPDATE orders SET utr=?, status='Paid - Verify' WHERE order_id=?", (utr, order_id))
        conn.commit()
        conn.close()
        notify_owner("UPI PAYMENT - GREENMANURE",
            f"Order ID: {order_id}\nCustomer: {o['customer']}\nPhone: {o['phone']}\n"
            f"Total: Rs.{o['total']}\nUTR: {utr}\nPayment check pannu Shobika!")
        return redirect("/success/" + order_id)
    conn.close()
    upi_link = "upi://pay?" + urllib.parse.urlencode({
        "pa": OWNER_UPI, "pn": OWNER_NAME, "am": "%.2f" % o["total"],
        "cu": "INR", "tn": "Manure Order " + order_id, "tr": order_id})
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(upi_link)
    qr.make(fit=True)
    buf = io.BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buf, format="PNG")
    img = "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    return page("""<div class="card center"><h1>UPI QR Payment</h1>
    <div class="info"><p>Pay to: <b>{{owner_name}}</b></p>
    <p>UPI: <b>{{owner_upi}}</b></p><h1>Rs.{{o.total}}</h1></div>
    <div class="delivery">Ordered: {{o.date}}<br>
    Expected Delivery: {{o.expected_delivery}}</div>
    <img src="{{img}}" width="300"><p>GPay / PhonePe / Paytm scan pannu</p>
    <a class="btn" href="{{upi_link}}">Open UPI App</a><hr>
    <form method="post" onsubmit="return orderBeep(this)">
    <input name="utr" placeholder="UTR / Transaction ID" required><br>
    <button class="btn orange">Payment Done</button></form></div>""",
    o=o, img=img, upi_link=upi_link, owner_upi=OWNER_UPI)

@app.route("/success/<order_id>")
def success(order_id):
    conn = db()
    o = conn.execute("SELECT * FROM orders WHERE order_id=?", (order_id,)).fetchone()
    conn.close()
    whatsapp, email = owner_message(o)
    return page("""<div class="card center"><h1 style="color:green">Order Placed!</h1>
    <div class="info"><p>Order ID: <b>{{o.order_id}}</b></p>
    <p>Ordered Date: <b>{{o.date}}</b></p>
    <p>{{o.customer}} | {{o.phone}}</p><p>{{o.address}} - {{o.pincode}}</p>
    <p>{{o.items}}</p><h2>Rs.{{o.total}} ({{o.payment}})</h2></div>
    <div class="delivery">Expected Delivery Date:<br>{{o.expected_delivery}}<br>(2 Weeks)</div>
    {{track|safe}}
    <button class="btn orange" onclick="beep()">Beep Sound</button><br>
    <h3>Owner-ku order details anupu</h3>
    <a class="btn" href="{{whatsapp}}" target="_blank">WhatsApp la Shobika-ku Anupu</a><br>
    <a class="btn orange" href="{{email}}">Email la Shobika-ku Anupu</a><br>
    <a class="btn blue" href="/my_orders">Track Order</a>
    <a class="btn blue" href="/">Continue Shopping</a></div>""",
    o=o, whatsapp=whatsapp, email=email, track=tracking_html(o["status"], dict(o)))

@app.route("/my_orders")
def my_orders():
    phone = request.args.get("phone", "")
    conn = db()
    orders = conn.execute("SELECT * FROM orders WHERE phone=? ORDER BY id DESC", (phone,)).fetchall() if phone else []
    conn.close()
    orders = [dict(o) | {"track": tracking_html(o["status"], dict(o)),
        "cls": "Paid" if o["status"] == "Paid - Verify" else o["status"]} for o in orders]
    return page("""<h1>My Orders</h1><form>
    <input name="phone" placeholder="Phone number"><button class="btn">Track</button></form>
    {% for o in orders %}<div class="card">
    <b>{{o.order_id}}</b><br>
    Ordered: {{o.date}}<br>{{o.items}}<br>
    <b>Rs.{{o.total}}</b> | {{o.payment}}<br>
    <div class="delivery">Expected Delivery: {{o.expected_delivery or '-'}}</div>
    <span class="badge-status st-{{o.cls}}">{{o.status}}</span>
    {{o.track|safe}}
    {% if o.delivered_date %}<p><b>Delivered: {{o.delivered_date}}</b></p>{% endif %}
    </div>{% endfor %}""", orders=orders)

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST" and request.form.get("password"):
        if request.form["password"] == "admin123":
            session["admin"] = True
        else:
            return "Wrong password"
    if not session.get("admin"):
        return page("""<div class="card center"><h1>Owner Login - Shobika</h1>
        <form method="post"><input name="password" type="password" placeholder="admin123">
        <button class="btn">Login</button></form></div>""")
    conn = db()
    orders = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
    conn.close()
    orders = [dict(o) | {"track": tracking_html(o["status"], dict(o)),
        "cls": "Paid" if o["status"] == "Paid - Verify" else o["status"]} for o in orders]
    pending = sum(1 for o in orders if o["status"] == "Pending")
    return page("""<h1>Owner Dashboard</h1>
    <div class="info"><b>{{owner_name}}</b> | {{owner_phone}} | {{owner_email}}<br>
    Orders: {{orders|length}} | Pending: {{pending}} | Sales: Rs.{{sales}}
    <button class="btn orange" onclick="beep()">Beep</button>
    <a class="btn blue" href="/test_notify">Test Mobile Notification</a>
    <a class="btn red" href="/admin_logout">Logout</a></div>
    {% for o in orders %}<div class="card"><b>{{o.order_id}}</b><br>
    Ordered: {{o.date}}<br>
    <div class="delivery">Expected Delivery: {{o.expected_delivery or '-'}}</div>
    {{o.customer}} | {{o.phone}}<br>{{o.address}} - {{o.pincode}}<br>{{o.items}}<br>
    <b>Rs.{{o.total}}</b> | {{o.payment}} | UTR: {{o.utr or '-'}}<br><br>
    <span class="badge-status st-{{o.cls}}">{{o.status}}</span>
    {{o.track|safe}}
    <a class="btn" href="https://wa.me/91{{o.phone}}">Customer WhatsApp</a>
    <a class="btn blue" href="tel:{{o.phone}}">Call</a><br>
    <a class="btn blue" href="/status/{{o.id}}/Pending">Pending</a>
    <a class="btn orange" href="/status/{{o.id}}/Packed">Packed</a>
    <a class="btn purple" href="/status/{{o.id}}/Shipped">Shipped</a>
    <a class="btn" href="/status/{{o.id}}/Delivered">Delivered</a>
    <a class="btn red" href="/status/{{o.id}}/Cancelled">Cancelled</a>
    </div>{% endfor %}""",
    orders=orders, pending=pending,
    sales=sum(o["total"] for o in orders if o["status"] != "Cancelled"))

@app.route("/admin_logout")
def admin_logout():
    session.pop("admin", None)
    return redirect("/")

@app.route("/status/<int:oid>/<status>")
def status(oid, status):
    if not session.get("admin"):
        return redirect("/admin")
    col = {"Packed":"packed_date", "Shipped":"shipped_date",
           "Delivered":"delivered_date", "Cancelled":"cancelled_date"}.get(status)
    conn = db()
    if col:
        conn.execute(f"UPDATE orders SET status=?, {col}=? WHERE id=?", (status, today(), oid))
    else:
        conn.execute("UPDATE orders SET status=? WHERE id=?", (status, oid))
    conn.commit()
    conn.close()
    return redirect("/admin")
setup_products()
if __name__ == "__main__":
    setup_products()
    print("GREENMANURE - http://127.0.0.1:5000")
    print("Owner: Shobika | 9962131384 | shobikasiva312006@gmail.com")
    app.run(host="127.0.0.1", port=5000, debug=True)
