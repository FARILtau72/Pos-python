# POS Multi-App System

A full-featured Point of Sale web application with premium UI, role-based access control, barcode scanning, and TiDB Cloud database support.

## Features

- 🔐 **Role-Based Access Control**: ADMIN (full access) and BOS (view-only) roles
- 📦 **Product Management**: CRUD operations with barcode support
- 🏷️ **Category Management**: Organize products by categories
- 🛒 **POS Terminal**: Live barcode scanner, cart management, checkout
- 📊 **Analytics Dashboard**: Real-time sales stats, charts, reports
- 💳 **Payment Methods**: Cash and QRIS support
- 🎨 **Premium UI**: Dark mode, glassmorphism, neon gradients

## Deployment on Vercel

### 1. Set up TiDB Database

Get your TiDB connection credentials from [TiDB Cloud](https://tidbcloud.com):
- Host (e.g., `xxx.gcp.tidbcloud.com`)
- Port (default: `4000`)
- Username (default: `root`)
- Password
- Database name

### 2. Configure Environment Variables in Vercel

In your Vercel project settings, add these environment variables:

```
TIDB_HOST=your_tidb_host.gcp.tidbcloud.com
TIDB_PORT=4000
TIDB_USER=root
TIDB_PASSWORD=your_secure_password
TIDB_DATABASE=pos_system
```

### 3. Deploy

```bash
# Install Vercel CLI
npm i -g vercel

# Deploy
vercel

# Or deploy with production flag
vercel --prod
```

## Local Development

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Create a `.env` file:

```bash
cp .env.example .env
```

Edit `.env` with your TiDB credentials OR leave empty to use SQLite.

### 3. Run the Application

```bash
python main.py
```

Open `http://localhost:5000` in your browser.

## Default Credentials

| Role | Username | Password | Access |
|------|----------|----------|--------|
| Admin | `admin` | `admin123` | Full access (CRUD products, categories, users, transactions, POS) |
| Boss | `bos` | `bos123` | View-only (dashboard, analytics, transactions) |

## Project Structure

```
pos-system/
├── main.py              # Flask application
├── config.py            # Database configuration
├── requirements.txt     # Python dependencies
├── vercel.json          # Vercel deployment config
├── .env.example         # Environment variables template
├── templates/           # HTML templates
│   ├── base.html        # Base layout
│   ├── index.html       # Login page
│   ├── dashboard.html   # Analytics dashboard
│   ├── admin.html       # Admin panel
│   ├── bos.html         # Boss overview
│   └── checkout.html    # POS terminal
└── static/              # Static assets
    ├── style.css        # Design system
    ├── script.js        # Shared utilities
    ├── pos.js           # POS-specific logic
    └── dashboard.js     # Dashboard analytics
```

## API Endpoints

### Authentication
- `GET /` - Login page
- `POST /login` - Authenticate user
- `GET /logout` - Destroy session

### Dashboard
- `GET /dashboard` - Main dashboard
- `GET /admin` - Admin panel
- `GET /bos` - Boss overview

### Products
- `GET /api/products` - List products
- `POST /api/products` - Create product
- `PUT /api/products/<id>` - Update product
- `DELETE /api/products/<id>` - Delete product
- `GET /api/products/barcode/<code>` - Lookup by barcode

### Transactions
- `GET /pos` - POS terminal
- `POST /api/transactions` - Create transaction
- `GET /api/transactions` - List transactions
- `GET /api/transactions/<id>` - Transaction detail

### Analytics
- `GET /api/analytics/summary` - Today's stats
- `GET /api/analytics/chart` - Sales chart data

## Barcode Scanning

The POS terminal supports two scanning modes:

1. **Camera Scanner**: Uses `html5-qrcode` library for real-time barcode reading
2. **Manual Input**: Text field for typing/pasting barcodes or USB scanner input

**Note**: Camera scanning requires HTTPS in production (works on localhost without HTTPS).

## License

MIT
