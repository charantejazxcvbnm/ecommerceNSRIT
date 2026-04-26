from flask import Flask, render_template, request, redirect, url_for, session, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from werkzeug.utils import secure_filename
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///database.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = "uploads"
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024

db = SQLAlchemy(app)

ADMIN_EMAIL = "admin@shop.local"
ADMIN_PASSWORD = "admin123"


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    price = db.Column(db.Float, nullable=False)
    original_price = db.Column(db.Float, nullable=True)
    stock = db.Column(db.Integer, default=0)
    image = db.Column(db.String(255), nullable=False, default="https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=900&q=80")
    description = db.Column(db.Text, nullable=False, default="")
    rating = db.Column(db.Float, default=4.5)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    address = db.Column(db.Text, nullable=False)
    coupon = db.Column(db.String(40), nullable=True)
    subtotal = db.Column(db.Float, nullable=False)
    discount = db.Column(db.Float, nullable=False, default=0)
    total = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(50), default="Placed")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class OrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("order.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Float, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)


def seed_data():
    if Product.query.count() > 0:
        return

    products = [
        Product(
            name="MacBook Pro 14",
            category="Laptops",
            price=149999,
            original_price=169999,
            stock=12,
            image="https://images.unsplash.com/photo-1517336714731-489689fd1ca8?auto=format&fit=crop&w=900&q=80",
            description="Powerful premium laptop for design, coding, and productivity.",
            rating=4.9,
        ),
        Product(
            name="Sony WH-1000XM5",
            category="Audio",
            price=29999,
            original_price=34999,
            stock=20,
            image="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=900&q=80",
            description="Noise cancelling headphones with rich sound and long battery life.",
            rating=4.8,
        ),
        Product(
            name="iPhone 15 Pro",
            category="Mobiles",
            price=129999,
            original_price=139999,
            stock=15,
            image="https://images.unsplash.com/photo-1592750475338-74b7b21085ab?auto=format&fit=crop&w=900&q=80",
            description="Flagship phone with premium build and advanced camera system.",
            rating=4.9,
        ),
        Product(
            name="Nike Air Max",
            category="Fashion",
            price=12999,
            original_price=14999,
            stock=30,
            image="https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=900&q=80",
            description="Stylish sneakers for everyday comfort and sporty looks.",
            rating=4.6,
        ),
        Product(
            name="Canon EOS R10",
            category="Cameras",
            price=79999,
            original_price=89999,
            stock=7,
            image="https://images.unsplash.com/photo-1516035069371-29a1b244cc32?auto=format&fit=crop&w=900&q=80",
            description="Mirrorless camera for creators, travel, and professional content.",
            rating=4.7,
        ),
        Product(
            name="Samsung Smart TV",
            category="Home",
            price=54999,
            original_price=62999,
            stock=8,
            image="https://images.unsplash.com/photo-1593359677879-a4bb92f829d1?auto=format&fit=crop&w=900&q=80",
            description="Big-screen entertainment with vibrant visuals and smart apps.",
            rating=4.7,
        ),
    ]
    db.session.add_all(products)
    db.session.commit()


def get_cart():
    return session.get("cart", {})


def cart_items_and_total():
    cart = get_cart()
    items = []
    subtotal = 0.0

    for pid, qty in cart.items():
        product = db.session.get(Product, int(pid))
        if not product:
            continue
        qty = int(qty)
        line_total = product.price * qty
        subtotal += line_total
        items.append({
            "product": product,
            "qty": qty,
            "line_total": line_total
        })

    discount = 0.0
    coupon = session.get("coupon")
    if coupon == "SAVE10" and subtotal >= 1000:
        discount = round(subtotal * 0.10, 2)

    total = max(subtotal - discount, 0)
    return items, subtotal, discount, total


@app.context_processor
def inject_globals():
    cart = get_cart()
    cart_count = sum(int(q) for q in cart.values()) if cart else 0
    return dict(cart_count=cart_count)


@app.route("/")
def index():
    featured = Product.query.order_by(Product.created_at.desc()).limit(4).all()
    categories = [c[0] for c in db.session.query(Product.category).distinct().order_by(Product.category.asc()).all()]
    return render_template("index.html", featured=featured, categories=categories)


@app.route("/shop")
def shop():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sort = request.args.get("sort", "featured")

    query = Product.query

    if q:
        like = f"%{q}%"
        query = query.filter(
            (Product.name.ilike(like)) |
            (Product.description.ilike(like)) |
            (Product.category.ilike(like))
        )

    if category:
        query = query.filter_by(category=category)

    if sort == "price_asc":
        query = query.order_by(Product.price.asc())
    elif sort == "price_desc":
        query = query.order_by(Product.price.desc())
    elif sort == "stock":
        query = query.order_by(Product.stock.desc())
    else:
        query = query.order_by(Product.created_at.desc())

    products = query.all()
    categories = [c[0] for c in db.session.query(Product.category).distinct().order_by(Product.category.asc()).all()]
    return render_template("shop.html", products=products, categories=categories, q=q, category=category, sort=sort)


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("shop"))
    related = Product.query.filter(Product.category == product.category, Product.id != product.id).limit(3).all()
    return render_template("product.html", product=product, related=related)


@app.route("/cart/add/<int:product_id>")
def cart_add(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("shop"))

    cart = get_cart()
    current_qty = int(cart.get(str(product_id), 0))
    cart[str(product_id)] = min(current_qty + 1, product.stock)
    session["cart"] = cart
    flash(f"{product.name} added to cart.", "success")
    return redirect(request.referrer or url_for("shop"))


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def cart_update(product_id):
    product = db.session.get(Product, product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("cart"))

    qty = int(request.form.get("qty", 1) or 1)
    cart = get_cart()

    if qty <= 0:
        cart.pop(str(product_id), None)
    else:
        cart[str(product_id)] = min(qty, product.stock)

    session["cart"] = cart
    flash("Cart updated.", "info")
    return redirect(url_for("cart"))


@app.route("/cart/remove/<int:product_id>")
def cart_remove(product_id):
    cart = get_cart()
    cart.pop(str(product_id), None)
    session["cart"] = cart
    flash("Item removed.", "warning")
    return redirect(url_for("cart"))


@app.route("/cart")
def cart():
    items, subtotal, discount, total = cart_items_and_total()
    return render_template(
        "cart.html",
        items=items,
        subtotal=subtotal,
        discount=discount,
        total=total,
        coupon=session.get("coupon")
    )


@app.route("/coupon/apply", methods=["POST"])
def coupon_apply():
    coupon = request.form.get("coupon", "").strip().upper()
    if coupon == "SAVE10":
        session["coupon"] = coupon
        flash("Coupon applied: SAVE10", "success")
    else:
        session.pop("coupon", None)
        flash("Invalid coupon.", "danger")
    return redirect(url_for("cart"))


@app.route("/coupon/remove")
def coupon_remove():
    session.pop("coupon", None)
    flash("Coupon removed.", "info")
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    items, subtotal, discount, total = cart_items_and_total()
    if not items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("shop"))

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        email = request.form.get("email", "").strip()
        address = request.form.get("address", "").strip()

        if not customer_name or not email or not address:
            flash("Please fill all checkout fields.", "danger")
            return render_template("checkout.html", items=items, subtotal=subtotal, discount=discount, total=total)

        order = Order(
            customer_name=customer_name,
            email=email,
            address=address,
            coupon=session.get("coupon"),
            subtotal=subtotal,
            discount=discount,
            total=total,
            status="Placed",
        )
        db.session.add(order)
        db.session.flush()

        for item in items:
            product = item["product"]
            qty = item["qty"]
            product.stock = max(product.stock - qty, 0)
            db.session.add(OrderItem(
                order_id=order.id,
                product_id=product.id,
                name=product.name,
                price=product.price,
                quantity=qty,
            ))

        db.session.commit()
        session.pop("cart", None)
        session.pop("coupon", None)
        flash("Order placed successfully!", "success")
        return redirect(url_for("orders"))

    return render_template("checkout.html", items=items, subtotal=subtotal, discount=discount, total=total)


@app.route("/orders")
def orders():
    all_orders = Order.query.order_by(Order.created_at.desc()).all()
    order_map = {order.id: OrderItem.query.filter_by(order_id=order.id).all() for order in all_orders}
    return render_template("orders.html", orders=all_orders, order_map=order_map)


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("is_admin"):
        if request.method == "POST":
            email = request.form.get("email", "")
            password = request.form.get("password", "")
            if email == ADMIN_EMAIL and password == ADMIN_PASSWORD:
                session["is_admin"] = True
                flash("Welcome admin.", "success")
                return redirect(url_for("admin"))
            flash("Invalid admin credentials.", "danger")
        return render_template("admin.html", login_only=True)

    if request.method == "POST":
        action = request.form.get("action", "")

        if action == "add_product":
            image_file = request.files.get("image_file")
            image_url = request.form.get("image_url", "").strip()
            image_path = None

            if image_file and image_file.filename:
                filename = secure_filename(image_file.filename)
                os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
                save_path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                image_file.save(save_path)
                image_path = "/" + save_path.replace("\\", "/")

            name = request.form.get("name", "").strip()
            category = request.form.get("category", "").strip()
            price = float(request.form.get("price", 0) or 0)
            original_price_raw = request.form.get("original_price", "").strip()
            stock = int(request.form.get("stock", 0) or 0)
            description = request.form.get("description", "").strip()
            rating = float(request.form.get("rating", 4.5) or 4.5)

            product = Product(
                name=name,
                category=category,
                price=price,
                original_price=float(original_price_raw) if original_price_raw else None,
                stock=stock,
                image=image_path or image_url or "https://images.unsplash.com/photo-1523275335684-37898b6baf30?auto=format&fit=crop&w=900&q=80",
                description=description,
                rating=rating,
            )
            db.session.add(product)
            db.session.commit()
            flash("Product added.", "success")
            return redirect(url_for("admin"))

        if action == "update_status":
            order_id = int(request.form.get("order_id", 0) or 0)
            status = request.form.get("status", "Placed")
            order = db.session.get(Order, order_id)
            if order:
                order.status = status
                db.session.commit()
                flash("Order status updated.", "success")
            return redirect(url_for("admin"))

        if action == "delete_product":
            product_id = int(request.form.get("product_id", 0) or 0)
            product = db.session.get(Product, product_id)
            if product:
                db.session.delete(product)
                db.session.commit()
                flash("Product deleted.", "warning")
            return redirect(url_for("admin"))

    products = Product.query.order_by(Product.created_at.desc()).all()
    orders = Order.query.order_by(Order.created_at.desc()).all()
    order_map = {order.id: OrderItem.query.filter_by(order_id=order.id).all() for order in orders}
    low_stock = Product.query.filter(Product.stock <= 5).order_by(Product.stock.asc()).all()
    return render_template(
        "admin.html",
        products=products,
        orders=orders,
        order_map=order_map,
        low_stock=low_stock,
        login_only=False
    )


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for("index"))


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


def init_db():
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db.create_all()
    seed_data()


if __name__ == "__main__":
    with app.app_context():
        init_db()
    app.run(debug=True)