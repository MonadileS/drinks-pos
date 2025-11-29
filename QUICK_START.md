# Drinks POS System - Quick Start Guide

## Current Status: ✅ RUNNING

Your POS system is now running successfully!

## Access Your Application

Open your web browser and navigate to:
- **http://localhost:5001**
- **http://127.0.0.1:5001**

## What Was Fixed

### 1. Command Error
- **Problem**: You were running `python run app.py` (incorrect)
- **Solution**: Changed to `python app.py` (correct)

### 2. Dependency Conflict
- **Problem**: Incompatible numpy/pandas versions causing binary incompatibility
- **Solution**: Updated to compatible versions:
  - pandas==2.2.3
  - numpy==1.26.4

### 3. Port Access Issue
- **Problem**: Port 5000 was blocked/in use
- **Solution**: Changed to port 5001

### 4. Unicode Encoding Error
- **Problem**: Windows console couldn't display emoji characters
- **Solution**: Removed emojis from startup messages

## How to Run (Future Use)

### Option 1: Direct Command
```bash
python app.py
```

### Option 2: Use the Batch File
Double-click `start_pos.bat` or run:
```bash
.\start_pos.bat
```

## Application Features

Your POS system includes:

- 🔐 **User Authentication** - Secure login/setup system
- 📦 **Product Management** - Track inventory, prices, and stock
- 🏷️ **Brand Management** - Organize products by brand with logos
- 🛒 **Shopping Cart** - Easy checkout process
- 💰 **Transaction Tracking** - Complete sales history
- 📊 **Daily Reports** - View sales and revenue
- 📁 **CSV Import** - Bulk import products
- 🎨 **Customizable UI** - Drag-and-drop layout

## Database Location

- **Path**: `instance/pos_system.db`
- **Type**: SQLite
- **Tables**: user, product, brand, transaction, transaction_item

## Stopping the Server

Press `Ctrl+C` in the terminal window where the app is running.

## Support

If you encounter issues:
1. Check that port 5001 is not in use
2. Verify all dependencies are installed: `pip install -r requirements.txt`
3. Check the database exists in the `instance` folder
4. Review terminal output for error messages

## First Time Setup

1. Open http://localhost:5001 in your browser
2. You'll be redirected to the setup page
3. Create your admin account with:
   - Username
   - Email
   - Password
   - Business Name
4. Start adding products or import from CSV!

---
**Last Updated**: November 29, 2025
**Version**: 1.0
**Python**: 3.12
**Framework**: Flask 2.3.3

