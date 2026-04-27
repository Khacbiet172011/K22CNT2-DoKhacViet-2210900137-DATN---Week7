import os
import mysql.connector
from flask import Flask, render_template, jsonify, request, redirect, session
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "secret123"
app.config['UPLOAD_FOLDER'] = 'static/image'

# ======================
# CẤU HÌNH DATABASE
# ======================
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '123456', 
    'database': 'Vietauto'
}

def get_db_connection():
    return mysql.connector.connect(**db_config)

# ======================
# PAGE ROUTES
# ======================
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/detail")
def detail():
    return render_template("detail.html")

@app.route("/cart")
def cart():
    return render_template("cart.html")

# ======================
# API QUẢN LÝ XE
# ======================
@app.route("/api/cars")
def get_cars():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT c.id, c.name, c.price, c.description,
               b.name as brand, 
               MIN(i.image_url) as image
        FROM cars c
        JOIN brands b ON c.brand_id = b.id
        LEFT JOIN car_images i ON c.id = i.car_id AND i.is_primary = 1
        GROUP BY c.id
    """
    cursor.execute(query)
    cars = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    for car in cars:
        car["year"] = 2023
        car["fuel"] = "Xăng"

    return jsonify(cars)

# ======================
# LOGIN
# ======================
@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM users WHERE username=%s AND password=%s", (username, password))
        user = cursor.fetchone()
        
        cursor.close()
        conn.close()

        if user:
            session["user"] = user["username"]
            session["user_id"] = user["id"]
            return redirect("/")

        return render_template("login.html", error="Sai tài khoản hoặc mật khẩu!")

    return render_template("login.html")

# ======================
# REGISTER
# ======================
@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        email = request.form.get("email", f"{username}@gmail.com")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        try:
            # Kiểm tra trùng lặp
            cursor.execute("SELECT id FROM users WHERE username=%s OR email=%s", (username, email))
            if cursor.fetchone():
                return render_template("register.html", error="Tài khoản hoặc email đã tồn tại!")

            # Thêm user mới
            cursor.execute(
                "INSERT INTO users (username, email, password, role) VALUES (%s, %s, %s, 'customer')",
                (username, email, password)
            )
            conn.commit()
            return redirect("/login")
        except Exception as e:
            conn.rollback()
            return render_template("register.html", error=f"Lỗi: {str(e)}")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")

# ======================
# CHECKOUT 
# ======================
@app.route("/checkout", methods=["POST"])
def checkout():
    if "user_id" not in session:
        return jsonify({"message": "Vui lòng đăng nhập để thanh toán"}), 401

    data = request.get_json()
    if not data or "cart" not in data or len(data["cart"]) == 0:
        return jsonify({"message": "Giỏ hàng trống"}), 400

    user_id = session["user_id"]
    cart_items = data["cart"]
    customer_info = data.get('customer_info', {})
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
        if not cursor.fetchone():
            session.clear()
            return jsonify({"message": "Phiên đăng nhập hết hạn, vui lòng đăng nhập lại"}), 403

        total_calculated = 0
        processed_items = []

        for item in cart_items:
            cursor.execute("SELECT id, price FROM cars WHERE id = %s", (item['id'],))
            car = cursor.fetchone()
            if car:
                qty = int(item.get('quantity', 1))
                price = float(car['price'])
                total_calculated += price * qty
                processed_items.append({'car_id': car['id'], 'price': price, 'quantity': qty})

        if not processed_items:
            return jsonify({"message": "Sản phẩm không tồn tại"}), 400

        cursor.execute(
            """INSERT INTO orders (user_id, total, status, fullname, phone, address) 
               VALUES (%s, %s, 'pending', %s, %s, %s)""",
            (user_id, total_calculated, 
             customer_info.get('fullname'), 
             customer_info.get('phone'), 
             customer_info.get('address'))
        )
        order_id = cursor.lastrowid 

        for p_item in processed_items:
            cursor.execute(
                "INSERT INTO order_items (order_id, car_id, price, quantity) VALUES (%s, %s, %s, %s)",
                (order_id, p_item['car_id'], p_item['price'], p_item['quantity'])
            )
        
        payment_method = customer_info.get('payment', 'cash')
        cursor.execute(
            "INSERT INTO payments (order_id, amount, method, status) VALUES (%s, %s, %s, 'pending')",
            (order_id, total_calculated, payment_method)
        )

        conn.commit()
        return jsonify({"message": "Thanh toán thành công!", "order_id": order_id}), 200

    except Exception as e:
        conn.rollback()
        print("Lỗi server:", str(e))
        return jsonify({"message": f"Lỗi hệ thống: {str(e)}"}), 500
    finally:
        cursor.close()
        conn.close()

# ======================
# LOGOUT
# ======================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

@app.route("/checkout-page")
def checkout_page():
    if "user_id" not in session:
        return redirect("/login")
    return render_template("checkout_page.html")

# ======================
# PROFILE (Thông tin người dùng)
# ======================
@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect("/login")

    user_id = session["user_id"]
    
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT username, email, role, created_at 
        FROM users 
        WHERE id = %s
    """, (user_id,))
    
    user_info = cursor.fetchone()
    
    cursor.close()
    conn.close()

    if user_info:
        return render_template("profile.html", user=user_info)
    
    session.clear()
    return redirect("/login")

# ======================
# PHÂN HỆ ADMIN (QUẢN TRỊ)
# ======================
def check_admin():
    """Hàm hỗ trợ kiểm tra quyền admin"""
    if "user_id" not in session:
        return False
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT role FROM users WHERE id = %s", (session["user_id"],))
    user = cursor.fetchone()
    cursor.close()
    conn.close()
    return user and user['role'] == 'admin'

@app.route("/admin")
def admin_dashboard():
    if not check_admin():
        return "Bạn không có quyền truy cập trang này!", 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) as total_cars FROM cars")
    total_cars = cursor.fetchone()['total_cars']

    cursor.execute("SELECT COUNT(*) as total_users FROM users WHERE role = 'customer'")
    total_users = cursor.fetchone()['total_users']

    cursor.execute("SELECT COUNT(*) as total_orders FROM orders")
    total_orders = cursor.fetchone()['total_orders']

    cursor.execute("SELECT SUM(total) as revenue FROM orders WHERE status = 'delivered'")
    revenue_result = cursor.fetchone()['revenue']
    revenue = float(revenue_result) if revenue_result else 0.0

    cursor.execute("""
        SELECT id, fullname, phone, total, status, created_at 
        FROM orders 
        ORDER BY created_at DESC
    """)
    orders = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("admin.html", 
                           total_cars=total_cars, 
                           total_users=total_users, 
                           total_orders=total_orders, 
                           revenue=revenue,
                           orders=orders)

@app.route("/admin/update_order", methods=["POST"])
def update_order():
    if not check_admin():
        return "Từ chối truy cập!", 403

    order_id = request.form.get("order_id")
    new_status = request.form.get("status")

    if order_id and new_status:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))
        conn.commit()
        cursor.close()
        conn.close()

    return redirect("/admin")

@app.route("/admin/order/<int:order_id>")
def admin_order_detail(order_id):
    if not check_admin():
        return "Từ chối truy cập!", 403

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
    order = cursor.fetchone()
    
    if not order:
        return "Không tìm thấy đơn hàng!", 404

    cursor.execute("""
        SELECT oi.*, c.name, c.price as unit_price
        FROM order_items oi
        JOIN cars c ON oi.car_id = c.id
        WHERE oi.order_id = %s
    """, (order_id,))
    items = cursor.fetchall()
    
    cursor.close()
    conn.close()

    return render_template("admin_order_detail.html", order=order, items=items)

# ======================
# QUẢN LÝ KHO XE (ADMIN)
# ======================
@app.route("/admin/cars")
def admin_cars():
    if not check_admin():
        return redirect("/login")
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("""
        SELECT c.id, c.name, c.price, b.name as brand, cat.name as category, i.image_url
        FROM cars c
        JOIN brands b ON c.brand_id = b.id
        JOIN categories cat ON c.category_id = cat.id
        LEFT JOIN car_images i ON c.id = i.car_id AND i.is_primary = 1
        ORDER BY c.id DESC
    """)
    cars = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template("admin_cars.html", cars=cars)

@app.route("/admin/add_car", methods=["GET", "POST"])
def admin_add_car():
    if not check_admin():
        return redirect("/login")
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        brand_id = request.form.get("brand_id")
        category_id = request.form.get("category_id")
        description = request.form.get("description")

        cursor.execute("""
            INSERT INTO cars (name, price, brand_id, category_id, description)
            VALUES (%s, %s, %s, %s, %s)
        """, (name, price, brand_id, category_id, description))
        car_id = cursor.lastrowid 

        image = request.files.get("image")
        if image and image.filename != '':
            filename = secure_filename(image.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image.save(filepath) 
            
            image_url = f"/static/image/{filename}"
            cursor.execute("""
                INSERT INTO car_images (car_id, image_url, is_primary)
                VALUES (%s, %s, 1)
            """, (car_id, image_url))

        conn.commit()
        cursor.close()
        conn.close()
        return redirect("/admin/cars")

    cursor.execute("SELECT * FROM brands")
    brands = cursor.fetchall()
    
    cursor.execute("SELECT * FROM categories")
    categories = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return render_template("admin_add_car.html", brands=brands, categories=categories)

@app.route("/admin/delete_car/<int:car_id>", methods=["POST"])
def admin_delete_car(car_id):
    if not check_admin():
        return redirect("/login")
        
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("DELETE FROM car_images WHERE car_id = %s", (car_id,))
        cursor.execute("DELETE FROM cars WHERE id = %s", (car_id,))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("Lỗi xóa xe:", str(e))
    finally:
        cursor.close()
        conn.close()
        
    return redirect("/admin/cars")
# 4. Sửa thông tin xe
@app.route("/admin/edit_car/<int:car_id>", methods=["GET", "POST"])
def admin_edit_car(car_id):
    if not check_admin():
        return redirect("/login")
        
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        brand_id = request.form.get("brand_id")
        category_id = request.form.get("category_id")
        description = request.form.get("description")

        # Cập nhật thông tin chữ vào bảng cars
        cursor.execute("""
            UPDATE cars 
            SET name=%s, price=%s, brand_id=%s, category_id=%s, description=%s
            WHERE id=%s
        """, (name, price, brand_id, category_id, description, car_id))

        # Xử lý nếu Admin upload ảnh mới (nếu không up ảnh mới thì giữ nguyên ảnh cũ)
        image = request.files.get("image")
        if image and image.filename != '':
            # Xóa link ảnh cũ trong DB
            cursor.execute("DELETE FROM car_images WHERE car_id = %s", (car_id,))
            
            # Lưu ảnh mới
            filename = secure_filename(image.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image.save(filepath) 
            
            image_url = f"/static/image/{filename}"
            # Insert ảnh mới
            cursor.execute("""
                INSERT INTO car_images (car_id, image_url, is_primary)
                VALUES (%s, %s, 1)
            """, (car_id, image_url))

        conn.commit()
        cursor.close()
        conn.close()
        return redirect("/admin/cars")

    # Nếu là GET (Mở trang để xem form sửa), lấy dữ liệu cũ đắp lên form
    cursor.execute("SELECT * FROM cars WHERE id = %s", (car_id,))
    car = cursor.fetchone()
    
    if not car:
        return "Không tìm thấy xe!", 404

    cursor.execute("SELECT * FROM brands")
    brands = cursor.fetchall()
    
    cursor.execute("SELECT * FROM categories")
    categories = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template("admin_edit_car.html", car=car, brands=brands, categories=categories)
if __name__ == "__main__":
    app.run(debug=True)