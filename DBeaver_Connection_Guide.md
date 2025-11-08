# 🗄️ DBeaver Connection Guide for PostgreSQL Sync Database

## Connection Details

Based on your `.env` configuration, here are the connection parameters:

### **PostgreSQL Connection Settings**
- **Host**: `localhost`
- **Port**: `5432` 
- **Database**: `fin_trade_extract_sync`
- **Username**: `postgres`
- **Password**: `Glaeken01.`

---

## 📋 DBeaver Setup Steps

### 1️⃣ **Create New Connection**
1. Open DBeaver
2. Click **New Database Connection** (+ icon)
3. Select **PostgreSQL**
4. Click **Next**

### 2️⃣ **Configure Connection**
Fill in the connection details:

```
Server Host:     localhost
Port:            5432
Database:        fin_trade_extract_sync
Username:        postgres  
Password:        Glaeken01.
```

### 3️⃣ **Test Connection**
1. Click **Test Connection** 
2. If prompted, download PostgreSQL driver
3. Should show "Connected" ✅

### 4️⃣ **Save & Connect**
1. Give connection a name: `fin-trade-extract-sync`
2. Click **Finish**
3. Double-click connection to connect

---

## 🔍 What You'll See

After connecting, you should see:

### **Database Structure:**
```
fin_trade_extract_sync/
├── Schemas/
│   ├── analytics/      (empty - for future use)
│   ├── raw/           
│   │   └── balance_sheet  ← YOUR DATA IS HERE! 
│   ├── staging/        (empty - for future use)
│   └── public/         (default schema)
```

### **Your Synced Data:**
- **Table**: `raw.balance_sheet`
- **Records**: 395,538 rows
- **Columns**: 40 financial metrics
- **Data Range**: 1983-2025 (42+ years!)

---

## 🚀 Quick Queries to Try

Once connected, try these queries to explore your data:

### **1. Basic Overview**
```sql
-- Check total records
SELECT COUNT(*) as total_records 
FROM raw.balance_sheet;

-- Date range
SELECT 
    MIN(fiscal_date_ending) as earliest_date,
    MAX(fiscal_date_ending) as latest_date
FROM raw.balance_sheet;
```

### **2. Top Companies by Assets**
```sql
-- Largest companies by total assets (most recent)
SELECT 
    symbol,
    fiscal_date_ending,
    total_assets,
    reported_currency
FROM raw.balance_sheet 
WHERE fiscal_date_ending >= '2025-01-01'
    AND total_assets IS NOT NULL
ORDER BY total_assets DESC 
LIMIT 10;
```

### **3. Company Analysis**
```sql
-- Pick a company and see their financial trend
SELECT 
    symbol,
    fiscal_date_ending,
    period_type,
    total_assets,
    total_liabilities,
    total_shareholder_equity
FROM raw.balance_sheet 
WHERE symbol = 'AAPL'  -- Change to any symbol
    AND period_type = 'quarterly'
ORDER BY fiscal_date_ending DESC
LIMIT 20;
```

### **4. Data Quality Check**
```sql
-- Check for recent data
SELECT 
    COUNT(DISTINCT symbol) as unique_companies,
    COUNT(*) as total_records,
    MIN(load_date) as first_load,
    MAX(load_date) as last_load
FROM raw.balance_sheet 
WHERE fiscal_date_ending >= '2024-01-01';
```

---

## 🛠️ Troubleshooting

### **Connection Issues:**

**Problem**: "Connection refused"
- ✅ **Solution**: Make sure PostgreSQL is running
- Check Windows Services for "postgresql" service

**Problem**: "Database does not exist"  
- ✅ **Solution**: Run our setup script again:
```bash
uv run python setup_postgresql.py
```

**Problem**: "Authentication failed"
- ✅ **Solution**: Double-check password: `Glaeken01.`
- Ensure username is `postgres`

**Problem**: "No driver found"
- ✅ **Solution**: DBeaver will prompt to download PostgreSQL driver
- Click "Download" when prompted

---

## 📊 Next Steps After Connecting

1. **Explore the data** using the sample queries above
2. **Create views** for common analysis patterns  
3. **Build dashboards** in your favorite BI tool
4. **Sync more tables** (income_statement, cash_flow, etc.)
5. **Set up scheduled syncs** for fresh data

---

## 🎯 Pro Tips

- **Bookmark queries** you use frequently in DBeaver
- **Use the SQL Editor** for complex analysis
- **Export results** to CSV/Excel for sharing
- **Create ER diagrams** to visualize relationships
- **Set up auto-completion** for faster querying

Your financial data pipeline is now fully operational! 🚀💰