from flask import Flask, render_template, request, redirect, session, flash
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'sport@secretkey'

# DB setup
def init_db():
    conn = sqlite3.connect('sports_store.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, email TEXT UNIQUE,
            phone TEXT, password TEXT, role TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, price INTEGER
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    item_id INTEGER,
    address TEXT,
    quantity INTEGER,
    status TEXT,
    order_time TEXT
);

    ''')
#    c.execute('''DELETE from orders where id=8''')
#    c.execute(''' DROP TABLE orders
#    ''')


    conn.commit()
    # Insert default items if not present
    c.execute("SELECT COUNT(*) FROM items")
    if c.fetchone()[0] == 0:
        default_items = [('Football', 500), ('Cricket Bat', 1200), ('Tennis Racket', 800), ('Basketball', 600)]
        c.executemany("INSERT INTO items (name, price) VALUES (?, ?)", default_items)
    conn.commit()
    conn.close()

@app.route('/')
def main():
    return render_template('main.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        password = request.form['password']
        role = request.form['role']

        conn = sqlite3.connect('sports_store.db')
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (name, email, phone, password, role) VALUES (?, ?, ?, ?, ?)",
                      (name, email, phone, password, role))
            conn.commit()
            flash("Signup successful. Please log in.", "success")
            return redirect('/login')
        except sqlite3.IntegrityError:
            flash("Email already exists. Try logging in.", "danger")
            return redirect('/signup')
        finally:
            conn.close()
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = sqlite3.connect('sports_store.db')
        cursor = conn.cursor()

        # Fetch user based on email and password
        cursor.execute("SELECT id, name, role FROM users WHERE email=? AND password=?", (email, password))
        user = cursor.fetchone()
        conn.close()

        if user:
            user_id = user[0]
            user_name = user[1]
            role = user[2]

            # ✅ Save to session
            session['user_id'] = user_id
            session['user_name'] = user_name
            session['email'] = email
            session['role'] = role

            if role == 'admin':
                return redirect('/admin_dashboard')
            else:
                return redirect('/customer_dashboard')
        else:
            flash('Invalid email or password!', 'danger')
            return redirect('/login')

    return render_template('login.html')
@app.route('/customer_dashboard')
def customer_dashboard():
    if 'user_name' in session:
        name = session['user_name']
        return render_template('customer_dashboard.html', name=name)
    else:
        return redirect('/login')

@app.route('/admin_dashboard')
def admin_dashboard():
    if 'user_name' in session:
        admin_name = session['user_name']
        return render_template('admin_dashboard.html', name=admin_name)
    else:
        return redirect('/login')

@app.route('/admin_orders')
def admin_orders():
    if session.get('role') != 'admin':
        return redirect('/')

    conn = sqlite3.connect('sports_store.db')
    c = conn.cursor()
    c.execute('''
        SELECT orders.id, users.name, items.name, orders.quantity, orders.address, orders.status, orders.order_time
        FROM orders
        JOIN users ON orders.user_id = users.id
        JOIN items ON orders.item_id = items.id
        ORDER BY orders.order_time DESC
    ''')
    orders = c.fetchall()
    conn.close()
    return render_template('admin_orders.html', orders=orders)


@app.route('/admin/delete_order/<int:order_id>', methods=['POST'])
def delete_order(order_id):
    conn = sqlite3.connect('sports_store.db')
    cursor = conn.cursor()

    # Delete the specific order
    cursor.execute('DELETE FROM orders WHERE id = ?', (order_id,))

    # Check if the orders table is now empty
    cursor.execute('SELECT COUNT(*) FROM orders')
    count = cursor.fetchone()[0]

    # If empty, reset the auto-increment ID sequence
    if count == 0:
        cursor.execute('DELETE FROM sqlite_sequence WHERE name="orders"')

    conn.commit()
    conn.close()

    flash(f'Order {order_id} deleted successfully!', 'info')
    return redirect('/admin_orders')


@app.route('/sports_items')
def sports_items():
    if 'cart' not in session:
        session['cart'] = []
    conn = sqlite3.connect('sports_store.db')
    c = conn.cursor()
    c.execute("SELECT * FROM items")
    items = c.fetchall()
    conn.close()
    return render_template('sports_items.html', items=items)

@app.route('/add_to_cart/<int:item_id>', methods=['POST'])
def add_to_cart(item_id):
    quantity = int(request.form['quantity'])
    if 'cart' not in session:
        session['cart'] = []
    # Append to session cart
    cart = session['cart']
    cart.append({'item_id': item_id, 'quantity': quantity})
    session['cart'] = cart
    flash("Item added to cart!", "success")
    return redirect('/sports_items')

@app.route('/cart')
def cart():
    cart_items = []
    total = 0
    conn = sqlite3.connect('sports_store.db')
    c = conn.cursor()
    for entry in session.get('cart', []):
        c.execute("SELECT * FROM items WHERE id = ?", (entry['item_id'],))
        item = c.fetchone()
        if item:
            subtotal = item[2] * entry['quantity']
            cart_items.append({
                'id': item[0],
                'name': item[1],
                'price': item[2],
                'quantity': entry['quantity'],
                'subtotal': subtotal
            })
            total += subtotal
    conn.close()
    return render_template('cart.html', cart_items=cart_items, total=total)



@app.route('/delivery_address/<int:item_id>', methods=['GET', 'POST'])
def delivery_address(item_id):
    if request.method == 'POST':
        address = request.form['address']
        session['selected_item'] = item_id
        session['delivery_address'] = address
        return redirect('/confirm_purchase')
    return render_template('delivery_address.html')

@app.route('/confirm_purchase')
def confirm_purchase():
    conn = sqlite3.connect('sports_store.db')
    c = conn.cursor()
    c.execute("SELECT * FROM items WHERE id = ?", (session['selected_item'],))
    item = c.fetchone()
    conn.close()
    return render_template('confirm_purchase.html', item=item, address=session['delivery_address'])

@app.route('/payment', methods=['GET', 'POST'])
def payment():    
    if request.method == 'POST':
        payment_mode = request.form.get('payment_mode')
        address = request.form.get('address')
        order_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = sqlite3.connect('sports_store.db')
        c = conn.cursor()
        for entry in session.get('cart', []):
            c.execute("INSERT INTO orders (user_id, item_id, address, quantity, status, order_time) VALUES (?, ?, ?, ?, ?, ?)",
                      (session['user_id'], entry['item_id'], address, entry['quantity'], "Paid", order_time))
        conn.commit()
        conn.close()
        session['cart'] = []
        return render_template('payment.html')
        # flash("Order placed successfully!", "success")
    return redirect('main.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
