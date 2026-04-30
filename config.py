import os
import requests
import sqlite3
from contextlib import contextmanager
from dotenv import load_dotenv

# Load environment variables from .env file (for local development)
load_dotenv()

# TiDB Cloud Zero API Configuration
TIDB_API_URL = "https://zero.tidbapi.com/v1beta1/instances"
TIDB_API_KEY = os.environ.get("TIDB_API_KEY", "")

# Direct TiDB Connection Configuration (for existing instances)
TIDB_HOST = os.environ.get("TIDB_HOST", "")
TIDB_PORT = os.environ.get("TIDB_PORT", "4000")
TIDB_USER = os.environ.get("TIDB_USER", "root")
TIDB_PASSWORD = os.environ.get("TIDB_PASSWORD", "")
TIDB_DATABASE = os.environ.get("TIDB_DATABASE", "pos_system")

# Database configuration
USE_TIDB = False
db_config = {
    "host": None,
    "port": 4000,
    "user": None,
    "password": None,
    "database": "pos_system",
}

def provision_tidb_instance():
    """Provision a new TiDB Cloud Zero instance or use existing connection."""
    global USE_TIDB
    
    # Check if direct TiDB connection credentials are provided (for Vercel deployment)
    if TIDB_HOST and TIDB_PASSWORD:
        db_config["host"] = TIDB_HOST
        db_config["port"] = int(TIDB_PORT)
        db_config["user"] = TIDB_USER
        db_config["password"] = TIDB_PASSWORD
        db_config["database"] = TIDB_DATABASE
        print(f"Using existing TiDB instance: {TIDB_HOST}")
        USE_TIDB = True
        return db_config
    
    # Try to provision a new TiDB Cloud Zero instance
    if not TIDB_API_KEY:
        print("Warning: TIDB_API_KEY not set. Using SQLite for local development.")
        print("To use TiDB Cloud Zero, set the TIDB_API_KEY environment variable.")
        print("Or set TIDB_HOST, TIDB_USER, TIDB_PASSWORD for an existing instance.")
        USE_TIDB = False
        return None
    
    headers = {
        "Authorization": f"Bearer {TIDB_API_KEY}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "name": "pos-system-db",
        "region": "aws-ap-southeast-1",
    }
    
    try:
        response = requests.post(TIDB_API_URL, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        
        db_config["host"] = data.get("endpoint", "").split(":")[0]
        db_config["port"] = int(data.get("endpoint", "").split(":")[1]) if ":" in data.get("endpoint", "") else 4000
        db_config["user"] = data.get("username", "root")
        db_config["password"] = data.get("password", "")
        
        print(f"TiDB instance provisioned: {data.get('claim_url', 'N/A')}")
        USE_TIDB = True
        return db_config
    except requests.exceptions.RequestException as e:
        print(f"Error provisioning TiDB instance: {e}")
        print("Falling back to SQLite...")
        USE_TIDB = False
        return None

@contextmanager
def get_db_connection():
    """Get a database connection."""
    conn = None
    try:
        if USE_TIDB:
            import pymysql
            from pymysql.cursors import DictCursor
            conn = pymysql.connect(**db_config, ssl={"ca": "/etc/ssl/certs/ca-certificates.crt"}, cursorclass=DictCursor)
        else:
            conn = sqlite3.connect("pos_system.db")
            conn.row_factory = sqlite3.Row
        yield conn
    finally:
        if conn:
            conn.close()

def init_db():
    """Initialize database tables."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Create users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('ADMIN', 'BOS')),
                full_name TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create categories table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create products table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                barcode TEXT UNIQUE,
                name TEXT NOT NULL,
                category_id INTEGER,
                buy_price REAL DEFAULT 0,
                sell_price REAL NOT NULL,
                stock INTEGER DEFAULT 0,
                image_url TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
            )
        """)
        
        # Create transactions table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                invoice_number TEXT UNIQUE NOT NULL,
                user_id INTEGER NOT NULL,
                total_amount REAL NOT NULL,
                payment_method TEXT NOT NULL CHECK(payment_method IN ('CASH', 'QRIS')),
                amount_paid REAL NOT NULL,
                change_amount REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE RESTRICT
            )
        """)
        
        # Create transaction_items table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transaction_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                transaction_id INTEGER NOT NULL,
                product_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL,
                unit_price REAL NOT NULL,
                subtotal REAL NOT NULL,
                FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT
            )
        """)
        
        # Seed default users if none exist
        cursor.execute("SELECT COUNT(*) as count FROM users")
        result = cursor.fetchone()
        if result["count"] == 0:
            from werkzeug.security import generate_password_hash
            
            admin_hash = generate_password_hash("admin123")
            bos_hash = generate_password_hash("bos123")
            
            cursor.execute("""
                INSERT INTO users (username, password_hash, role, full_name) 
                VALUES (?, ?, ?, ?)
            """, ("admin", admin_hash, "ADMIN", "Administrator"))
            
            cursor.execute("""
                INSERT INTO users (username, password_hash, role, full_name) 
                VALUES (?, ?, ?, ?)
            """, ("bos", bos_hash, "BOS", "Boss User"))
            
            print("Default users created: admin/admin123, bos/bos123")
        
        conn.commit()
        print("Database initialized successfully!")

if __name__ == "__main__":
    provision_tidb_instance()
    init_db()
