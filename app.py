from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import csv
import os
from datetime import datetime, date
import json
import pandas as pd
from pos_hardware import thermal_printer, cash_drawer, barcode_scanner, get_hardware_status

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///pos_system.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    business_name = db.Column(db.String(200))
    business_type = db.Column(db.String(100), default='alcohol_shop')
    ui_layout = db.Column(db.Text)  # JSON string for widget layout
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Brand(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    logo_url = db.Column(db.String(500))
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Note: Relationship will be handled manually for now

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(50), unique=True, nullable=False)
    product_name = db.Column(db.String(200), nullable=False)
    brand_name = db.Column(db.String(100))  # Keep for backward compatibility
    category = db.Column(db.String(100))  # Beer, Cider, Wine, Spirits
    style = db.Column(db.String(100))     # IPA, Lager, etc.
    package_type = db.Column(db.String(50))  # bottle, can, draught
    volume_ml = db.Column(db.Integer)
    volume_units = db.Column(db.String(20))  # ml, cl, pint
    abv = db.Column(db.Float)  # Alcohol by volume
    price = db.Column(db.Float, nullable=False)
    cost = db.Column(db.Float)
    stock = db.Column(db.Integer, default=0)
    tax = db.Column(db.Float, default=0.0)
    barcode = db.Column(db.String(100))
    image_url = db.Column(db.String(500))  # Product/bottle image URL
    units_of_alcohol = db.Column(db.Float)  # Calculated alcohol units
    is_preloaded = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.String(50), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    tax_amount = db.Column(db.Float, default=0.0)
    items_count = db.Column(db.Integer, default=0)
    payment_method = db.Column(db.String(50), default='cash')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class TransactionItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.String(50), db.ForeignKey('transaction.transaction_id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Float, nullable=False)
    total_price = db.Column(db.Float, nullable=False)
    
    product = db.relationship('Product', backref='transaction_items')

# Routes
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('setup'))
    return render_template('pos_new.html')

@app.route('/pos-old')
def pos_old():
    if 'user_id' not in session:
        return redirect(url_for('setup'))
    return render_template('pos.html')

@app.route('/setup')
def setup():
    return render_template('setup.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/api/setup', methods=['POST'])
def api_setup():
    data = request.json
    
    # Create new user
    user = User(
        username=data['username'],
        email=data['email'],
        password_hash=generate_password_hash(data['password']),
        business_name=data['business_name'],
        business_type=data.get('business_type', 'alcohol_shop')
    )
    
    try:
        db.session.add(user)
        db.session.commit()
        
        session['user_id'] = user.id
        session['username'] = user.username
        session['business_name'] = user.business_name
        
        return jsonify({'success': True, 'message': 'Setup completed successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Error creating account'}), 400

@app.route('/api/login', methods=['POST'])
def api_login():
    data = request.json
    user = User.query.filter_by(username=data['username']).first()
    
    if user and check_password_hash(user.password_hash, data['password']):
        session['user_id'] = user.id
        session['username'] = user.username
        session['business_name'] = user.business_name
        return jsonify({'success': True, 'message': 'Login successful'})
    else:
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401

@app.route('/api/brands')
def api_brands():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    brands = Brand.query.filter_by(is_active=True).all()
    return jsonify([{
        'id': b.id,
        'name': b.name,
        'logo_url': b.logo_url,
        'description': b.description,
        'product_count': Product.query.filter_by(brand_name=b.name).count()
    } for b in brands])

@app.route('/api/brands/<int:brand_id>/categories')
def api_brand_categories(brand_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    # Get brand name from brand_id
    brand = Brand.query.get(brand_id)
    if not brand:
        return jsonify({'error': 'Brand not found'}), 404
    
    categories = db.session.query(Product.category, Product.package_type, db.func.count(Product.id).label('count'))\
        .filter_by(brand_name=brand.name)\
        .group_by(Product.category, Product.package_type)\
        .all()
    
    result = {}
    for category, package_type, count in categories:
        if category not in result:
            result[category] = {}
        result[category][package_type] = count
    
    return jsonify(result)

@app.route('/api/brands/<int:brand_id>/products')
def api_brand_products(brand_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    category = request.args.get('category')
    package_type = request.args.get('package_type')
    
    # Get brand name from brand_id
    brand = Brand.query.get(brand_id)
    if not brand:
        return jsonify({'error': 'Brand not found'}), 404
    
    query = Product.query.filter_by(brand_name=brand.name)
    
    if category:
        query = query.filter_by(category=category)
    if package_type:
        query = query.filter_by(package_type=package_type)
    
    products = query.all()
    return jsonify([{
        'id': p.id,
        'sku': p.sku,
        'product_name': p.product_name,
        'brand_name': p.brand_name,
        'category': p.category,
        'style': p.style,
        'package_type': p.package_type,
        'volume_ml': p.volume_ml,
        'volume_units': p.volume_units,
        'abv': p.abv,
        'price': p.price,
        'stock': p.stock,
        'units_of_alcohol': p.units_of_alcohol,
        'image_url': p.image_url or ''
    } for p in products])

@app.route('/api/products')
def api_products():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    products = Product.query.all()
    return jsonify([{
        'id': p.id,
        'sku': p.sku,
        'product_name': p.product_name,
        'brand_name': p.brand_name,
        'category': p.category,
        'style': p.style,
        'package_type': p.package_type,
        'volume_ml': p.volume_ml,
        'abv': p.abv,
        'price': p.price,
        'stock': p.stock,
        'image_url': p.image_url or ''
    } for p in products])

@app.route('/api/products', methods=['POST'])
def api_add_product():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.json
    product = Product(
        sku=data['sku'],
        product_name=data['product_name'],
        brand=data.get('brand', ''),
        category=data.get('category', ''),
        size_ml=data.get('size_ml', 0),
        price=float(data['price']),
        cost=float(data.get('cost', 0)),
        stock=int(data.get('stock', 0)),
        tax=float(data.get('tax', 0)),
        barcode=data.get('barcode', '')
    )
    
    try:
        db.session.add(product)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Product added successfully'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': 'Error adding product'}), 400

@app.route('/api/upload-open-units-csv', methods=['POST'])
def api_upload_open_units_csv():
    """Import the open_units.csv file with proper brand and product structure"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        # Read the open_units.csv file
        df = pd.read_csv('open_units.csv')
        
        # Get unique brands and create brand records
        brand_map = {}
        brands_created = 0
        
        for brand_name in df['Brand'].unique():
            if pd.isna(brand_name) or brand_name == '':
                continue
                
            # Check if brand already exists
            existing_brand = Brand.query.filter_by(name=brand_name).first()
            if not existing_brand:
                # Create new brand with logo URL
                logo_url = get_brand_logo_url(brand_name)
                brand = Brand(
                    name=brand_name,
                    logo_url=logo_url,
                    description=f"{brand_name} alcoholic beverages"
                )
                db.session.add(brand)
                db.session.flush()  # Get the ID
                brand_map[brand_name] = brand.id
                brands_created += 1
            else:
                brand_map[brand_name] = existing_brand.id
        
        # Process products
        products_added = 0
        errors = []
        
        for index, row in df.iterrows():
            try:
                if pd.isna(row['Brand']) or row['Brand'] == '':
                    continue
                
                # Convert volume to ml
                volume_ml = convert_volume_to_ml(row['Quantity'], row['Quantity Units'])
                
                # Generate SKU if not present
                sku = f"{row['Brand'][:3].upper()}{index:04d}"
                
                # Calculate price (using a base price model since not in CSV)
                base_price = calculate_base_price(row['Category'], volume_ml, row.get('ABV', 0))
                
                product = Product(
                    sku=sku,
                    product_name=row['Product'],
                    brand_name=row['Brand'],
                    category=row['Category'],
                    style=row.get('Style', '') if not pd.isna(row.get('Style')) else '',
                    package_type=row['Package'],
                    volume_ml=volume_ml,
                    volume_units=row['Quantity Units'],
                    abv=float(row.get('ABV', 0)) if not pd.isna(row.get('ABV')) else 0.0,
                    price=base_price,
                    cost=base_price * 0.7,  # 30% markup
                    stock=10,  # Default stock
                    units_of_alcohol=float(row.get('Units of Alcohol', 0)) if not pd.isna(row.get('Units of Alcohol')) else 0.0,
                    is_preloaded=True
                )
                
                db.session.add(product)
                products_added += 1
                
            except Exception as e:
                errors.append(f'Row {index}: {str(e)}')
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Successfully imported {brands_created} brands and {products_added} products',
            'brands_created': brands_created,
            'products_added': products_added,
            'errors': errors[:10]
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error importing data: {str(e)}'}), 400

@app.route('/api/import-lcbo-data', methods=['POST'])
def api_import_lcbo_data():
    """Import the complete LCBO dataset with images"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    try:
        import shutil
        
        # Paths
        csv_path = 'lcbo_data_instant/lcbo_products_FIXED.csv'
        brand_logos_src = 'lcbo_data_instant/brand_logos'
        bottle_images_src = 'lcbo_data_instant/bottle_images'
        
        # Destination paths
        brand_logos_dest = 'static/img/brand_logos'
        bottle_images_dest = 'static/img/bottle_images'
        
        # Create destination directories
        os.makedirs(brand_logos_dest, exist_ok=True)
        os.makedirs(bottle_images_dest, exist_ok=True)
        
        # Read CSV (skip URL column)
        df = pd.read_csv(csv_path)
        if 'url' in df.columns:
            df = df.drop('url', axis=1)
        
        stats = {
            'brands_created': 0,
            'products_created': 0,
            'brand_logos_copied': 0,
            'bottle_images_copied': 0,
            'errors': []
        }
        
        # Process brands first
        unique_brands = df[['brand', 'brand_logo']].drop_duplicates()
        
        for idx, row in unique_brands.iterrows():
            brand_name = str(row['brand']).strip()
            brand_logo_file = str(row['brand_logo']).strip() if pd.notna(row['brand_logo']) else ''
            
            if not brand_name or brand_name == 'nan' or brand_name == '':
                continue
            
            try:
                existing_brand = Brand.query.filter_by(name=brand_name).first()
                
                logo_url = ''
                if brand_logo_file and brand_logo_file != 'nan' and brand_logo_file != '':
                    src_logo = os.path.join(brand_logos_src, brand_logo_file)
                    if os.path.exists(src_logo):
                        dest_logo = os.path.join(brand_logos_dest, brand_logo_file)
                        if not os.path.exists(dest_logo):
                            shutil.copy2(src_logo, dest_logo)
                            stats['brand_logos_copied'] += 1
                        logo_url = f'/static/img/brand_logos/{brand_logo_file}'
                
                if not existing_brand:
                    new_brand = Brand(
                        name=brand_name,
                        logo_url=logo_url,
                        description=f"{brand_name} products",
                        is_active=True
                    )
                    db.session.add(new_brand)
                    stats['brands_created'] += 1
                elif logo_url and not existing_brand.logo_url:
                    existing_brand.logo_url = logo_url
                    
            except Exception as e:
                stats['errors'].append(f"Brand '{brand_name}': {str(e)}")
        
        db.session.commit()
        
        # Process products
        for idx, row in df.iterrows():
            try:
                product_name = str(row['name']).strip()
                brand_name = str(row['brand']).strip()
                category = str(row['category']).strip()
                bottle_image_file = str(row['bottle_image']).strip() if pd.notna(row['bottle_image']) else ''
                
                if not product_name or product_name == 'nan':
                    continue
                
                brand_prefix = brand_name[:3].upper() if brand_name and brand_name != 'nan' else 'UNK'
                sku = f"LCBO-{brand_prefix}-{idx:05d}"
                
                # Check if exists
                if Product.query.filter_by(sku=sku).first():
                    continue
                
                # Copy bottle image
                image_url = ''
                if bottle_image_file and bottle_image_file != 'nan' and bottle_image_file != '':
                    src_image = os.path.join(bottle_images_src, bottle_image_file)
                    if os.path.exists(src_image):
                        dest_image = os.path.join(bottle_images_dest, bottle_image_file)
                        if not os.path.exists(dest_image):
                            shutil.copy2(src_image, dest_image)
                            stats['bottle_images_copied'] += 1
                        image_url = f'/static/img/bottle_images/{bottle_image_file}'
                
                # Map category
                category_map = {
                    'Beer & Cider': 'Beer',
                    'Wine': 'Wine',
                    'Spirits': 'Spirits'
                }
                product_category = category_map.get(category, 'Other')
                
                # Base prices
                base_prices = {
                    'Beer': 15.0,
                    'Wine': 45.0,
                    'Spirits': 80.0,
                    'Other': 30.0
                }
                price = base_prices.get(product_category, 30.0)
                
                new_product = Product(
                    sku=sku,
                    product_name=product_name,
                    brand_name=brand_name if brand_name != 'nan' else 'Unknown',
                    category=product_category,
                    style='',
                    package_type='bottle',
                    volume_ml=750,
                    volume_units='ml',
                    abv=0.0,
                    price=price,
                    cost=price * 0.65,
                    stock=10,
                    tax=0.0,
                    barcode='',
                    image_url=image_url,  # Use dedicated image_url field
                    units_of_alcohol=0.0,
                    is_preloaded=True
                )
                
                db.session.add(new_product)
                stats['products_created'] += 1
                
                if stats['products_created'] % 100 == 0:
                    db.session.commit()
                    
            except Exception as e:
                stats['errors'].append(f"Product row {idx}: {str(e)}")
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f"Successfully imported {stats['brands_created']} brands and {stats['products_created']} products",
            'brands_created': stats['brands_created'],
            'products_created': stats['products_created'],
            'brand_logos_copied': stats['brand_logos_copied'],
            'bottle_images_copied': stats['bottle_images_copied'],
            'errors': stats['errors'][:10]
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 400

def get_brand_logo_url(brand_name):
    """Get logo URL for brand"""
    # Comprehensive brand logo mapping using placeholder service for consistent styling
    brand_colors = {
        # Beer Brands
        'Heineken': '00A651',
        'Amstel': 'E31E24', 
        'Asahi': 'E31E24',
        'Corona': 'FFD700',
        'Stella Artois': 'D4AF37',
        'Budweiser': 'E31E24',
        'Carlsberg': '009639',
        'Guinness': '000000',
        'Bass': 'E31E24',
        'Beck\'s': '00A651',
        'Belhaven': '8B4513',
        'Adnams': '2E5266',
        'Greene King': 'B8860B',
        'Wychwood': '8B4513',
        'Bath Ales': '4682B4',
        'Anchor': '1E3A8A',
        'Skinners': '0066CC',
        
        # Cider Brands  
        'Aspall': 'DAA520',
        'Addlestones': 'FF6347',
        'Angry Orchard': 'FF4500',
        'Thatchers': 'FFD700',
        'Stone': '708090',
        'Babycham': 'FFB6C1',
        'Ashton Press': '8FBC8F',
        
        # Popular International Brands
        'Johnnie Walker': '000000',
        'Smirnoff': 'E31E24',
        'Grey Goose': 'C0C0C0',
        'Bacardi': 'FF69B4',
        'Captain Morgan': '8B4513',
        'Bombay Sapphire': '4169E1',
        'Tanqueray': '228B22',
        'Jack Daniel\'s': '000000',
        'Jameson': '228B22',
        'Absolut': '4169E1',
        'Chivas Regal': 'DAA520',
        'Macallan': '8B4513',
        'Glenfiddich': '228B22',
        'Hennessy': 'B8860B',
        'Rémy Martin': 'B8860B',
        'Dom Pérignon': 'FFD700',
        'Moët & Chandon': '000000',
        'Veuve Clicquot': 'FF8C00',
    }
    
    color = brand_colors.get(brand_name, 'fb503b')  # Default to primary color
    
    # Create a clean logo placeholder with brand initials
    initials = ''.join([word[0] for word in brand_name.split()[:2]]).upper()
    if len(initials) == 1:
        initials = brand_name[:2].upper()
    
    return f'https://via.placeholder.com/120x60/{color}/white?text={initials}&font=Arial'

def convert_volume_to_ml(quantity, units):
    """Convert volume to milliliters"""
    if pd.isna(quantity) or pd.isna(units):
        return 0
        
    quantity = float(quantity)
    units = str(units).lower()
    
    if units == 'ml':
        return int(quantity)
    elif units == 'cl':
        return int(quantity * 10)
    elif units == 'pint':
        return int(quantity * 568)  # UK pint
    elif units == 'l' or units == 'litre':
        return int(quantity * 1000)
    else:
        return int(quantity)  # Default to ml

def calculate_base_price(category, volume_ml, abv):
    """Calculate base price based on category, volume, and ABV"""
    base_prices = {
        'Beer': 0.012,    # per ml
        'Cider': 0.010,   # per ml
        'Wine': 0.020,    # per ml
        'Spirits': 0.080  # per ml
    }
    
    base_rate = base_prices.get(category, 0.015)
    
    # Adjust for ABV
    abv_multiplier = 1 + (float(abv) / 100) if abv else 1
    
    # Calculate price
    price = volume_ml * base_rate * abv_multiplier
    
    # Round to nearest 5 MAD
    return round(price / 5) * 5

@app.route('/api/upload-csv', methods=['POST'])
def api_upload_csv():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No file selected'}), 400
    
    if not file.filename.lower().endswith('.csv'):
        return jsonify({'success': False, 'message': 'File must be a CSV'}), 400
    
    try:
        # Read CSV content
        content = file.read().decode('utf-8')
        lines = content.strip().split('\n')
        
        if len(lines) < 2:
            return jsonify({'success': False, 'message': 'CSV must have header and data rows'}), 400
        
        # Parse header
        header = [col.strip() for col in lines[0].split(',')]
        header_lower = [col.lower() for col in header]
        
        # Check if this is the open_units.csv format
        is_open_units_format = 'Product' in header and 'Brand' in header and 'Category' in header
        
        if is_open_units_format:
            # For open_units.csv format, we don't need sku as we'll generate it
            required_fields = ['Product', 'Brand']  # Use actual case from CSV
        else:
            # For standard format
            required_fields = ['sku', 'product_name', 'price', 'brand']
        
        # Check required fields
        if is_open_units_format:
            # For open_units format, check exact case
            for field in required_fields:
                if field not in header:
                    return jsonify({'success': False, 'message': f'Missing required field: {field}'}), 400
        else:
            # For standard format, check lowercase
            for field in required_fields:
                if field not in header_lower:
                    return jsonify({'success': False, 'message': f'Missing required field: {field}'}), 400
        
        # Process data rows
        added_count = 0
        errors = []
        
        for i, line in enumerate(lines[1:], 2):
            try:
                values = [val.strip() for val in line.split(',')]
                if len(values) != len(header):
                    errors.append(f'Line {i}: Column count mismatch')
                    continue
                
                row_data = dict(zip(header, values))
                
                if is_open_units_format:
                    # Handle open_units.csv format
                    brand_name = row_data.get('Brand', 'Unknown')
                    product_name = row_data.get('Product', 'Unknown Product')
                    
                    # Generate SKU from brand and index
                    sku = f"{brand_name[:3].upper()}{i-1:04d}"
                    
                    # Convert volume
                    quantity = float(row_data.get('Quantity', 0)) if row_data.get('Quantity') else 0
                    quantity_units = row_data.get('Quantity Units', 'ml')
                    volume_ml = convert_volume_to_ml(quantity, quantity_units)
                    
                    # Calculate price
                    category = row_data.get('Category', 'Beer')
                    abv = float(row_data.get('ABV', 0)) if row_data.get('ABV') else 0
                    price = calculate_base_price(category, volume_ml, abv)
                    
                    # Get or create brand
                    brand = Brand.query.filter_by(name=brand_name).first()
                    if not brand:
                        brand = Brand(
                            name=brand_name,
                            logo_url=get_brand_logo_url(brand_name)
                        )
                        db.session.add(brand)
                        db.session.flush()
                    
                    # Create product
                    product = Product(
                        sku=sku,
                        product_name=product_name,
                        brand_name=brand_name,
                        category=category,
                        style=row_data.get('Style', '') if row_data.get('Style') and row_data.get('Style') != 'nan' else '',
                        package_type=row_data.get('Package', 'bottle'),
                        volume_ml=volume_ml,
                        volume_units=quantity_units,
                        abv=abv,
                        price=price,
                        cost=price * 0.7,  # 30% markup
                        stock=10,  # Default stock
                        units_of_alcohol=float(row_data.get('Units of Alcohol', 0)) if row_data.get('Units of Alcohol') else 0,
                        is_preloaded=True
                    )
                else:
                    # Handle standard format
                    brand_name = row_data.get('brand', 'Unknown')
                    brand = Brand.query.filter_by(name=brand_name).first()
                    if not brand:
                        brand = Brand(
                            name=brand_name,
                            logo_url=get_brand_logo_url(brand_name)
                        )
                        db.session.add(brand)
                        db.session.flush()
                    
                    # Create product
                    product = Product(
                        sku=row_data['sku'],
                        product_name=row_data['product_name'],
                        brand_name=brand_name,
                        category=row_data.get('category', ''),
                        volume_ml=int(row_data.get('size_ml', 0)) if row_data.get('size_ml') else 0,
                        price=float(row_data['price']),
                        cost=float(row_data.get('cost', 0)) if row_data.get('cost') else 0,
                        stock=int(row_data.get('stock', 0)) if row_data.get('stock') else 0,
                        tax=float(row_data.get('tax', 0)) if row_data.get('tax') else 0,
                        barcode=row_data.get('barcode', '')
                    )
                
                db.session.add(product)
                added_count += 1
                
            except Exception as e:
                errors.append(f'Line {i}: {str(e)}')
        
        if added_count > 0:
            db.session.commit()
        
        message = f'Successfully added {added_count} products'
        if errors:
            message += f'. {len(errors)} errors occurred.'
        
        return jsonify({
            'success': True, 
            'message': message,
            'added_count': added_count,
            'errors': errors[:10]  # Limit to first 10 errors
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Error processing CSV: {str(e)}'}), 400

@app.route('/api/layout', methods=['GET', 'POST'])
def api_layout():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user = User.query.get(session['user_id'])
    
    if request.method == 'GET':
        layout = json.loads(user.ui_layout) if user.ui_layout else get_default_layout()
        return jsonify(layout)
    
    else:  # POST
        layout_data = request.json
        user.ui_layout = json.dumps(layout_data)
        try:
            db.session.commit()
            return jsonify({'success': True, 'message': 'Layout saved successfully'})
        except Exception as e:
            db.session.rollback()
            return jsonify({'success': False, 'message': 'Error saving layout'}), 400

def get_default_layout():
    """Return default widget layout"""
    return {
        'widgets': [
            {
                'id': 'search-widget',
                'type': 'search',
                'position': {'x': 0, 'y': 0, 'w': 12, 'h': 1},
                'settings': {'placeholder': 'Search products...'}
            },
            {
                'id': 'products-grid-widget',
                'type': 'products_grid',
                'position': {'x': 0, 'y': 1, 'w': 8, 'h': 8},
                'settings': {'columns': 4}
            },
            {
                'id': 'cart-widget',
                'type': 'cart',
                'position': {'x': 8, 'y': 1, 'w': 4, 'h': 8},
                'settings': {}
            },
            {
                'id': 'daily-total-widget',
                'type': 'daily_total',
                'position': {'x': 0, 'y': 9, 'w': 6, 'h': 2},
                'settings': {}
            },
            {
                'id': 'quick-actions-widget',
                'type': 'quick_actions',
                'position': {'x': 6, 'y': 9, 'w': 6, 'h': 2},
                'settings': {}
            }
        ]
    }

@app.route('/api/transaction', methods=['POST'])
def api_create_transaction():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.json
    transaction_id = f"TXN_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    
    transaction = Transaction(
        transaction_id=transaction_id,
        user_id=session['user_id'],
        total_amount=float(data['total_amount']),
        tax_amount=float(data.get('tax_amount', 0)),
        items_count=int(data['items_count']),
        payment_method=data.get('payment_method', 'cash')
    )
    
    try:
        db.session.add(transaction)
        
        # Add transaction items
        transaction_items_data = []
        for item in data['items']:
            transaction_item = TransactionItem(
                transaction_id=transaction_id,
                product_id=int(item['product_id']),
                quantity=int(item['quantity']),
                unit_price=float(item['unit_price']),
                total_price=float(item['total_price'])
            )
            db.session.add(transaction_item)
            
            # Update stock
            product = Product.query.get(item['product_id'])
            if product:
                product.stock -= int(item['quantity'])
                transaction_items_data.append({
                    'name': product.product_name,
                    'quantity': item['quantity'],
                    'unit_price': item['unit_price'],
                    'total_price': item['total_price']
                })
        
        db.session.commit()
        
        # Get user info for receipt
        user = User.query.get(session['user_id'])
        
        # Prepare receipt data
        receipt_data = {
            'transaction_id': transaction_id,
            'business_name': user.business_name if user else 'Drinks POS',
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'cashier': session.get('username', 'Staff'),
            'items': transaction_items_data,
            'subtotal': float(data['total_amount']) - float(data.get('tax_amount', 0)),
            'tax': float(data.get('tax_amount', 0)),
            'total': float(data['total_amount']),
            'payment_method': data.get('payment_method', 'cash'),
            'amount_paid': float(data.get('amount_paid', data['total_amount'])),
            'change': float(data.get('change', 0))
        }
        
        # Print receipt
        print_success = thermal_printer.print_receipt(receipt_data)
        
        # Open cash drawer for cash payments
        drawer_opened = False
        if data.get('payment_method', 'cash').lower() == 'cash':
            drawer_opened = cash_drawer.open_drawer()
        
        return jsonify({
            'success': True,
            'transaction_id': transaction_id,
            'receipt_printed': print_success,
            'drawer_opened': drawer_opened
        })
    except Exception as e:
        db.session.rollback()
        print(f"Transaction error: {e}")
        return jsonify({'success': False, 'message': 'Error processing transaction'}), 400

@app.route('/api/reports/daily')
def api_daily_report():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    today = date.today()
    transactions = Transaction.query.filter(
        Transaction.user_id == session['user_id'],
        db.func.date(Transaction.created_at) == today
    ).all()
    
    total_sales = sum(t.total_amount for t in transactions)
    total_transactions = len(transactions)
    
    return jsonify({
        'date': today.isoformat(),
        'total_sales': total_sales,
        'total_transactions': total_transactions,
        'transactions': [{
            'id': t.transaction_id,
            'amount': t.total_amount,
            'items_count': t.items_count,
            'time': t.created_at.strftime('%H:%M')
        } for t in transactions]
    })

@app.route('/api/hardware/status')
def api_hardware_status():
    """Get status of all connected hardware"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    return jsonify(get_hardware_status())

@app.route('/api/hardware/test-printer', methods=['POST'])
def api_test_printer():
    """Test print a sample receipt"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    test_data = {
        'transaction_id': 'TEST-001',
        'business_name': session.get('business_name', 'Drinks POS'),
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'cashier': session.get('username', 'Staff'),
        'items': [
            {'name': 'Test Product 1', 'quantity': 2, 'unit_price': 10.00, 'total_price': 20.00},
            {'name': 'Test Product 2', 'quantity': 1, 'unit_price': 15.00, 'total_price': 15.00}
        ],
        'subtotal': 35.00,
        'tax': 7.00,
        'total': 42.00,
        'payment_method': 'cash',
        'amount_paid': 50.00,
        'change': 8.00
    }
    
    success = thermal_printer.print_receipt(test_data)
    return jsonify({'success': success, 'message': 'Test print sent' if success else 'Print failed'})

@app.route('/api/hardware/open-drawer', methods=['POST'])
def api_open_drawer():
    """Manually open cash drawer"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    success = cash_drawer.open_drawer()
    return jsonify({'success': success, 'message': 'Drawer opened' if success else 'Failed to open drawer'})

@app.route('/api/products/barcode/<barcode>')
def api_product_by_barcode():
    """Lookup product by barcode"""
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    product = Product.query.filter_by(barcode=barcode).first()
    
    if product:
        return jsonify({
            'success': True,
            'product': {
                'id': product.id,
                'sku': product.sku,
                'product_name': product.product_name,
                'brand_name': product.brand_name,
                'category': product.category,
                'price': product.price,
                'stock': product.stock,
                'image_url': product.image_url or ''
            }
        })
    else:
        return jsonify({'success': False, 'message': 'Product not found'}), 404

def auto_import_lcbo_data():
    """Automatically import new LCBO products on startup"""
    csv_path = 'lcbo_data_instant/lcbo_products_FIXED.csv'
    
    # Check if CSV file exists
    if not os.path.exists(csv_path):
        print("LCBO CSV file not found. Skipping auto-import.")
        return
    
    # Always check and import if no products exist
    product_count = Product.query.count()
    if product_count > 0:
        print(f"Database already contains {product_count} products. Skipping import.")
        return
    
    print("\n" + "="*60)
    print("IMPORTING LCBO DATASET - PLEASE WAIT...")
    print("="*60 + "\n")
    
    try:
        import shutil
        
        brand_logos_src = 'lcbo_data_instant/brand_logos'
        bottle_images_src = 'lcbo_data_instant/bottle_images'
        brand_logos_dest = 'static/img/brand_logos'
        bottle_images_dest = 'static/img/bottle_images'
        
        # Create directories
        os.makedirs(brand_logos_dest, exist_ok=True)
        os.makedirs(bottle_images_dest, exist_ok=True)
        
        # Read CSV
        df = pd.read_csv(csv_path)
        if 'url' in df.columns:
            df = df.drop('url', axis=1)
        
        new_brands = 0
        new_products = 0
        updated_logos = 0
        
        # Process brands
        unique_brands = df[['brand', 'brand_logo']].drop_duplicates()
        
        for idx, row in unique_brands.iterrows():
            brand_name = str(row['brand']).strip()
            brand_logo_file = str(row['brand_logo']).strip() if pd.notna(row['brand_logo']) else ''
            
            if not brand_name or brand_name == 'nan' or brand_name == '':
                continue
            
            existing_brand = Brand.query.filter_by(name=brand_name).first()
            
            logo_url = ''
            if brand_logo_file and brand_logo_file != 'nan' and brand_logo_file != '':
                src_logo = os.path.join(brand_logos_src, brand_logo_file)
                if os.path.exists(src_logo):
                    dest_logo = os.path.join(brand_logos_dest, brand_logo_file)
                    if not os.path.exists(dest_logo):
                        shutil.copy2(src_logo, dest_logo)
                    logo_url = f'/static/img/brand_logos/{brand_logo_file}'
            
            if not existing_brand:
                new_brand = Brand(
                    name=brand_name,
                    logo_url=logo_url,
                    description=f"{brand_name} products",
                    is_active=True
                )
                db.session.add(new_brand)
                new_brands += 1
            elif logo_url and not existing_brand.logo_url:
                existing_brand.logo_url = logo_url
                updated_logos += 1
        
        db.session.commit()
        
        # Process products (only add new ones)
        for idx, row in df.iterrows():
            product_name = str(row['name']).strip()
            brand_name = str(row['brand']).strip()
            category = str(row['category']).strip()
            bottle_image_file = str(row['bottle_image']).strip() if pd.notna(row['bottle_image']) else ''
            
            if not product_name or product_name == 'nan':
                continue
            
            brand_prefix = brand_name[:3].upper() if brand_name and brand_name != 'nan' else 'UNK'
            sku = f"LCBO-{brand_prefix}-{idx:05d}"
            
            # Check if product already exists
            if Product.query.filter_by(sku=sku).first():
                continue
            
            # Copy bottle image
            image_url = ''
            if bottle_image_file and bottle_image_file != 'nan' and bottle_image_file != '':
                src_image = os.path.join(bottle_images_src, bottle_image_file)
                if os.path.exists(src_image):
                    dest_image = os.path.join(bottle_images_dest, bottle_image_file)
                    if not os.path.exists(dest_image):
                        shutil.copy2(src_image, dest_image)
                    image_url = f'/static/img/bottle_images/{bottle_image_file}'
            
            # Map category
            category_map = {
                'Beer & Cider': 'Beer',
                'Wine': 'Wine',
                'Spirits': 'Spirits'
            }
            product_category = category_map.get(category, 'Other')
            
            # Base prices
            base_prices = {
                'Beer': 15.0,
                'Wine': 45.0,
                'Spirits': 80.0,
                'Other': 30.0
            }
            price = base_prices.get(product_category, 30.0)
            
            new_product = Product(
                sku=sku,
                product_name=product_name,
                brand_name=brand_name if brand_name != 'nan' else 'Unknown',
                category=product_category,
                style='',
                package_type='bottle',
                volume_ml=750,
                volume_units='ml',
                abv=0.0,
                price=price,
                cost=price * 0.65,
                stock=10,
                tax=0.0,
                barcode='',
                image_url=image_url,  # Use dedicated image_url field
                units_of_alcohol=0.0,
                is_preloaded=True
            )
            
            db.session.add(new_product)
            new_products += 1
            
            if new_products % 100 == 0:
                db.session.commit()
        
        db.session.commit()
        
        if new_brands > 0 or new_products > 0:
            print(f"Auto-import complete: {new_brands} new brands, {new_products} new products")
        else:
            print("No new products found. Database is up to date.")
        
    except Exception as e:
        db.session.rollback()
        print(f"Error during auto-import: {e}")

if __name__ == '__main__':
    import os
    
    # Only create database if it doesn't exist
    db_path = os.path.join('instance', 'pos_system.db')
    db_exists = os.path.exists(db_path)
    
    with app.app_context():
        if not db_exists:
            print("Creating database tables...")
            # Ensure all models are imported and registered
            models = [User, Product, Brand, Transaction, TransactionItem]
            for model in models:
                print(f"  - {model.__name__}: {model.__table__.name}")
            
            # Create all tables
            db.create_all()
            print("Database tables created successfully!")
        else:
            print("Database already exists, skipping creation...")
        
        # Auto-import LCBO data (checks for new products automatically)
        auto_import_lcbo_data()
    
    print("\n" + "="*50)
    print("Drinks POS System Starting...")
    print("="*50)
    print("Open your browser and navigate to:")
    print("   http://localhost:5001")
    print("   http://127.0.0.1:5001")
    print("\nPress Ctrl+C to stop the server")
    print("="*50 + "\n")
    
    app.run(debug=True, port=5001, host='0.0.0.0')
