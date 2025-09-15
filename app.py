from flask import Flask, render_template, request, redirect, url_for, flash, session
import mysql.connector
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')

# Database configuration for PythonAnywhere
def get_db_config():
    # Try to get database configuration from environment variables (PythonAnywhere)
    if 'DB_HOST' in os.environ:
        return {
            'host': os.environ.get('DB_HOST'),
            'user': os.environ.get('DB_USER'),
            'password': os.environ.get('DB_PASSWORD'),
            'database': os.environ.get('DB_NAME'),
            'auth_plugin': 'mysql_native_password'
        }
    else:
        # Local development configuration
        return {
            'host': 'localhost',
            'user': 'root',
            'password': 'root',
            'database': 'campus_canteen',
            'auth_plugin': 'mysql_native_password'
        }

def get_db_connection():
    try:
        conn = mysql.connector.connect(**get_db_config())
        return conn
    except mysql.connector.Error as err:
        print(f"Error connecting to database: {err}")
        return None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/clg')
def clg():
    return render_template('clg.html')

@app.route('/place_order', methods=['POST'])
def place_order():
    room = request.form['room']
    block = request.form.get('block', '')
    items = request.form['items']
    notes = request.form.get('notes', '')
    
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO orders (room, block, items, notes) VALUES (%s, %s, %s, %s)",
                (room, block, items, notes)
            )
            conn.commit()
            order_id = cursor.lastrowid
            cursor.close()
            conn.close()
            
            flash(f'Order #{order_id} placed successfully! We will deliver soon.', 'success')
            return redirect(url_for('index'))
        except mysql.connector.Error as err:
            flash(f'Error placing order: {err}', 'error')
            return redirect(url_for('index'))
    else:
        flash('Database connection error. Please try again later.', 'error')
        return redirect(url_for('index'))

@app.route('/orders')
def orders():
    search_query = request.args.get('q', '')
    conn = get_db_connection()
    
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            
            # Build search query
            if search_query:
                cursor.execute("""
                    SELECT o.*, dp.name, dp.phone 
                    FROM orders o 
                    LEFT JOIN delivery_people dp ON o.delivery_person_id = dp.id 
                    WHERE o.room LIKE %s OR o.block LIKE %s OR o.items LIKE %s 
                    ORDER BY o.created_at DESC
                """, (f'%{search_query}%', f'%{search_query}%', f'%{search_query}%'))
            else:
                cursor.execute("""
                    SELECT o.*, dp.name, dp.phone 
                    FROM orders o 
                    LEFT JOIN delivery_people dp ON o.delivery_person_id = dp.id 
                    ORDER BY o.created_at DESC
                """)
            
            orders = cursor.fetchall()
            
            # Get delivery people
            cursor.execute("SELECT * FROM delivery_people ORDER BY name")
            delivery_people = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
            return render_template('orders.html', orders=orders, delivery_people=delivery_people)
        except mysql.connector.Error as err:
            flash(f'Error retrieving orders: {err}', 'error')
            return render_template('orders.html', orders=[], delivery_people=[])
    else:
        flash('Database connection error.', 'error')
        return render_template('orders.html', orders=[], delivery_people=[])

@app.route('/order/<int:order_id>')
def order_detail(order_id):
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT o.*, dp.name, dp.phone 
                FROM orders o 
                LEFT JOIN delivery_people dp ON o.delivery_person_id = dp.id 
                WHERE o.id = %s
            """, (order_id,))
            
            order = cursor.fetchone()
            cursor.close()
            conn.close()
            
            if order:
                return render_template('order_detail.html', order=order)
            else:
                flash('Order not found.', 'error')
                return redirect(url_for('orders'))
        except mysql.connector.Error as err:
            flash(f'Error retrieving order: {err}', 'error')
            return redirect(url_for('orders'))
    else:
        flash('Database connection error.', 'error')
        return redirect(url_for('orders'))

@app.route('/update_status/<int:order_id>', methods=['POST'])
def update_status(order_id):
    new_status = request.form['status']
    
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE orders SET status = %s WHERE id = %s",
                (new_status, order_id)
            )
            conn.commit()
            cursor.close()
            conn.close()
            
            flash(f'Order #{order_id} status updated to {new_status}.', 'success')
            return redirect(url_for('order_detail', order_id=order_id))
        except mysql.connector.Error as err:
            flash(f'Error updating status: {err}', 'error')
            return redirect(url_for('order_detail', order_id=order_id))
    else:
        flash('Database connection error.', 'error')
        return redirect(url_for('order_detail', order_id=order_id))

@app.route('/assign/<int:order_id>', methods=['GET', 'POST'])
def assign(order_id):
    conn = get_db_connection()
    if not conn:
        flash('Database connection error.', 'error')
        return redirect(url_for('orders'))
    
    try:
        # Get order details
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM orders WHERE id = %s", (order_id,))
        order = cursor.fetchone()
        
        if not order:
            flash('Order not found.', 'error')
            return redirect(url_for('orders'))
        
        # Get delivery people
        cursor.execute("SELECT * FROM delivery_people WHERE active = TRUE ORDER BY name")
        delivery_people = cursor.fetchall()
        
        if request.method == 'POST':
            delivery_person_id = request.form['delivery_person']
            
            cursor.execute(
                "UPDATE orders SET delivery_person_id = %s, status = 'Assigned' WHERE id = %s",
                (delivery_person_id, order_id)
            )
            conn.commit()
            
            # Get delivery person name for flash message
            cursor.execute("SELECT name FROM delivery_people WHERE id = %s", (delivery_person_id,))
            dp = cursor.fetchone()
            
            flash(f'Order #{order_id} assigned to {dp["name"]}.', 'success')
            cursor.close()
            conn.close()
            
            return redirect(url_for('orders'))
        
        cursor.close()
        conn.close()
        
        return render_template('assign.html', order=order, delivery_people=delivery_people)
    
    except mysql.connector.Error as err:
        flash(f'Error: {err}', 'error')
        return redirect(url_for('orders'))

@app.route('/add_delivery_person', methods=['POST'])
def add_delivery_person():
    name = request.form['name']
    phone = request.form.get('phone', '')
    
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO delivery_people (name, phone) VALUES (%s, %s)",
                (name, phone)
            )
            conn.commit()
            cursor.close()
            conn.close()
            
            flash(f'Delivery person "{name}" added successfully.', 'success')
            return redirect(url_for('orders'))
        except mysql.connector.Error as err:
            flash(f'Error adding delivery person: {err}', 'error')
            return redirect(url_for('orders'))
    else:
        flash('Database connection error.', 'error')
        return redirect(url_for('orders'))

@app.route('/toggle_delivery_person/<int:dp_id>', methods=['POST'])
def toggle_delivery_person(dp_id):
    conn = get_db_connection()
    if conn:
        try:
            cursor = conn.cursor()
            # Get current status
            cursor.execute("SELECT active FROM delivery_people WHERE id = %s", (dp_id,))
            result = cursor.fetchone()
            
            if result:
                new_status = not result[0]
                cursor.execute(
                    "UPDATE delivery_people SET active = %s WHERE id = %s",
                    (new_status, dp_id)
                )
                conn.commit()
                
                status_text = "activated" if new_status else "deactivated"
                flash(f'Delivery person {status_text} successfully.', 'success')
            else:
                flash('Delivery person not found.', 'error')
            
            cursor.close()
            conn.close()
            return redirect(url_for('orders'))
        except mysql.connector.Error as err:
            flash(f'Error toggling delivery person: {err}', 'error')
            return redirect(url_for('orders'))
    else:
        flash('Database connection error.', 'error')
        return redirect(url_for('orders'))

if __name__ == '__main__':

    app.run(debug=True)