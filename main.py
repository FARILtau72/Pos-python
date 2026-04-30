from flask import Flask, render_template, request, redirect, url_for, session, jsonify, g
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import config
import uuid

app = Flask(__name__)
app.secret_key = "pos-system-secret-key-change-in-production"

# Custom template filter for initials
@app.template_filter('initials')
def initials_filter(name):
    if not name:
        return '??'
    return ''.join([n[0] for n in name.split()])[:2].upper()

# ==================== Middleware & Decorators ====================

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'user_role' not in session or session['user_role'] != role:
                return jsonify({'error': 'Access denied'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.before_request
def before_request():
    g.db = None

@app.teardown_request
def teardown_request(exception):
    if hasattr(g, 'db') and g.db:
        g.db.close()

def get_db():
    """Get database connection for request context."""
    if not hasattr(g, 'db') or g.db is None:
        from config import get_db_connection
        g._db_conn = get_db_connection()
        g.db = g._db_conn.__enter__()
    return g.db

# ==================== Auth Routes ====================

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json() or request.form
    username = data.get('username')
    password = data.get('password')
    
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    
    if user and check_password_hash(user['password_hash'], password):
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['user_role'] = user['role']
        session['full_name'] = user['full_name']
        
        if request.is_json:
            return jsonify({'success': True, 'redirect': url_for('dashboard')})
        return redirect(url_for('dashboard'))
    
    if request.is_json:
        return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    return render_template('index.html', error='Invalid credentials')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ==================== Dashboard Routes ====================

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/admin')
@login_required
@role_required('ADMIN')
def admin():
    return render_template('admin.html')

@app.route('/bos')
@login_required
@role_required('BOS')
def bos():
    return render_template('bos.html')

# ==================== Product CRUD Routes ====================

@app.route('/api/products', methods=['GET'])
@login_required
def get_products():
    db = get_db()
    cursor = db.cursor()
    
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    
    query = """
        SELECT p.*, c.name as category_name 
        FROM products p 
        LEFT JOIN categories c ON p.category_id = c.id 
        WHERE 1=1
    """
    params = []
    
    if search:
        query += " AND (p.name LIKE ? OR p.barcode LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    
    if category:
        query += " AND p.category_id = ?"
        params.append(category)
    
    query += " ORDER BY p.created_at DESC"
    
    cursor.execute(query, params)
    products = cursor.fetchall()
    
    return jsonify(products)

@app.route('/api/products', methods=['POST'])
@login_required
@role_required('ADMIN')
def create_product():
    data = request.get_json()
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO products (barcode, name, category_id, buy_price, sell_price, stock, image_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get('barcode'),
            data.get('name'),
            data.get('category_id'),
            data.get('buy_price', 0),
            data.get('sell_price'),
            data.get('stock', 0),
            data.get('image_url')
        ))
        db.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/products/<int:id>', methods=['PUT'])
@login_required
@role_required('ADMIN')
def update_product(id):
    data = request.get_json()
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE products SET 
                barcode = ?, name = ?, category_id = ?, 
                buy_price = ?, sell_price = ?, stock = ?, image_url = ?
            WHERE id = ?
        """, (
            data.get('barcode'),
            data.get('name'),
            data.get('category_id'),
            data.get('buy_price', 0),
            data.get('sell_price'),
            data.get('stock', 0),
            data.get('image_url'),
            id
        ))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/products/<int:id>', methods=['DELETE'])
@login_required
@role_required('ADMIN')
def delete_product(id):
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute("DELETE FROM products WHERE id = ?", (id,))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/products/barcode/<code>', methods=['GET'])
@login_required
def get_product_by_barcode(code):
    db = get_db()
    cursor = db.cursor()
    cursor.execute("""
        SELECT p.*, c.name as category_name 
        FROM products p 
        LEFT JOIN categories c ON p.category_id = c.id 
        WHERE p.barcode = ?
    """, (code,))
    product = cursor.fetchone()
    
    if product:
        return jsonify(product)
    return jsonify({'error': 'Product not found'}), 404

# ==================== Category CRUD Routes ====================

@app.route('/api/categories', methods=['GET'])
@login_required
def get_categories():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("SELECT * FROM categories ORDER BY name")
    categories = cursor.fetchall()
    return jsonify(categories)

@app.route('/api/categories', methods=['POST'])
@login_required
@role_required('ADMIN')
def create_category():
    data = request.get_json()
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO categories (name, description) VALUES (?, ?)
        """, (data.get('name'), data.get('description')))
        db.commit()
        return jsonify({'success': True, 'id': cursor.lastrowid})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/categories/<int:id>', methods=['PUT'])
@login_required
@role_required('ADMIN')
def update_category(id):
    data = request.get_json()
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute("""
            UPDATE categories SET name = ?, description = ? WHERE id = ?
        """, (data.get('name'), data.get('description'), id))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/categories/<int:id>', methods=['DELETE'])
@login_required
@role_required('ADMIN')
def delete_category(id):
    db = get_db()
    cursor = db.cursor()
    
    try:
        cursor.execute("DELETE FROM categories WHERE id = ?", (id,))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

# ==================== Transaction Routes ====================

@app.route('/pos')
@login_required
def pos():
    return render_template('checkout.html')

@app.route('/api/transactions', methods=['POST'])
@login_required
def create_transaction():
    data = request.get_json()
    db = get_db()
    cursor = db.cursor()
    
    invoice_number = f"INV-{datetime.now().strftime('%Y%m?%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    
    try:
        # Create transaction
        cursor.execute("""
            INSERT INTO transactions (invoice_number, user_id, total_amount, payment_method, amount_paid, change_amount)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            invoice_number,
            session['user_id'],
            data.get('total_amount'),
            data.get('payment_method'),
            data.get('amount_paid'),
            data.get('change_amount', 0)
        ))
        transaction_id = cursor.lastrowid
        
        # Create transaction items
        for item in data.get('items', []):
            cursor.execute("""
                INSERT INTO transaction_items (transaction_id, product_id, quantity, unit_price, subtotal)
                VALUES (?, ?, ?, ?, ?)
            """, (
                transaction_id,
                item['product_id'],
                item['quantity'],
                item['unit_price'],
                item['subtotal']
            ))
            
            # Update product stock
            cursor.execute("""
                UPDATE products SET stock = stock - ? WHERE id = ?
            """, (item['quantity'], item['product_id']))
        
        db.commit()
        return jsonify({'success': True, 'transaction_id': transaction_id, 'invoice_number': invoice_number})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'error': str(e)}), 400

@app.route('/api/transactions', methods=['GET'])
@login_required
def get_transactions():
    db = get_db()
    cursor = db.cursor()
    
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    
    query = """
        SELECT t.*, u.username as cashier_name 
        FROM transactions t 
        JOIN users u ON t.user_id = u.id 
        WHERE 1=1
    """
    params = []
    
    if start_date:
        query += " AND DATE(t.created_at) >= ?"
        params.append(start_date)
    
    if end_date:
        query += " AND DATE(t.created_at) <= ?"
        params.append(end_date)
    
    query += " ORDER BY t.created_at DESC LIMIT 100"
    
    cursor.execute(query, params)
    transactions = cursor.fetchall()
    
    return jsonify(transactions)

@app.route('/api/transactions/<int:id>', methods=['GET'])
@login_required
def get_transaction_detail(id):
    db = get_db()
    cursor = db.cursor()
    
    cursor.execute("""
        SELECT t.*, u.username as cashier_name 
        FROM transactions t 
        JOIN users u ON t.user_id = u.id 
        WHERE t.id = ?
    """, (id,))
    transaction = cursor.fetchone()
    
    if not transaction:
        return jsonify({'error': 'Transaction not found'}), 404
    
    cursor.execute("""
        SELECT ti.*, p.name as product_name, p.barcode 
        FROM transaction_items ti 
        JOIN products p ON ti.product_id = p.id 
        WHERE ti.transaction_id = ?
    """, (id,))
    items = cursor.fetchall()
    
    return jsonify({**transaction, 'items': items})

# ==================== Analytics API ====================

@app.route('/api/analytics/summary', methods=['GET'])
@login_required
def get_analytics_summary():
    db = get_db()
    cursor = db.cursor()
    
    today = datetime.now().date()
    
    # Today's sales
    cursor.execute("""
        SELECT COUNT(*) as count, COALESCE(SUM(total_amount), 0) as total 
        FROM transactions 
        WHERE DATE(created_at) = ?
    """, (today,))
    today_stats = cursor.fetchone()
    
    # Total products
    cursor.execute("SELECT COUNT(*) as count, COALESCE(SUM(stock), 0) as stock_value FROM products")
    product_stats = cursor.fetchone()
    
    # Total revenue (all time)
    cursor.execute("SELECT COALESCE(SUM(total_amount), 0) as total FROM transactions")
    revenue_stats = cursor.fetchone()
    
    return jsonify({
        'today_sales': today_stats['count'],
        'today_revenue': float(today_stats['total']),
        'total_products': product_stats['count'],
        'total_stock': product_stats['stock_value'],
        'total_revenue': float(revenue_stats['total'])
    })

@app.route('/api/analytics/chart', methods=['GET'])
@login_required
def get_analytics_chart():
    db = get_db()
    cursor = db.cursor()
    
    days = request.args.get('days', '7')
    days = int(days)
    
    start_date = datetime.now() - timedelta(days=days)
    
    cursor.execute("""
        SELECT DATE(created_at) as date, COUNT(*) as count, SUM(total_amount) as revenue 
        FROM transactions 
        WHERE created_at >= ? 
        GROUP BY DATE(created_at) 
        ORDER BY date
    """, (start_date,))
    
    chart_data = cursor.fetchall()
    
    return jsonify(chart_data)

# ==================== Main ====================

if __name__ == '__main__':
    # Initialize database
    config.provision_tidb_instance()
    config.init_db()
    
    app.run(host='0.0.0.0', port=5000, debug=True)
