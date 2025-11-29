"""
Import LCBO Product Data into the POS System
This script imports products, brands, and images from the lcbo_data_instant folder
"""

from app import app, db, Brand, Product
import pandas as pd
import os
from datetime import datetime
import shutil

def import_lcbo_data():
    """Import all LCBO data including brands, products, and images"""
    
    print("\n" + "="*60)
    print("LCBO Data Import Starting...")
    print("="*60 + "\n")
    
    # Paths
    csv_path = 'lcbo_data_instant/lcbo_products_FIXED.csv'
    brand_logos_src = 'lcbo_data_instant/brand_logos'
    bottle_images_src = 'lcbo_data_instant/bottle_images'
    
    # Destination paths (in static folder)
    brand_logos_dest = 'static/img/brand_logos'
    bottle_images_dest = 'static/img/bottle_images'
    
    # Create destination directories if they don't exist
    os.makedirs(brand_logos_dest, exist_ok=True)
    os.makedirs(bottle_images_dest, exist_ok=True)
    
    print(f"Reading CSV file: {csv_path}")
    
    # Read the CSV file, skipping the first column (url)
    df = pd.read_csv(csv_path, on_bad_lines='skip', encoding='utf-8')
    
    # Remove the url column (first column)
    if 'url' in df.columns:
        df = df.drop('url', axis=1)
    
    print(f"Total products found: {len(df)}")
    print(f"Columns: {', '.join(df.columns)}\n")
    
    # Statistics
    stats = {
        'brands_created': 0,
        'brands_updated': 0,
        'products_created': 0,
        'products_skipped': 0,
        'brand_logos_copied': 0,
        'bottle_images_copied': 0,
        'errors': []
    }
    
    with app.app_context():
        # Step 1: Process unique brands
        print("Step 1: Processing Brands...")
        print("-" * 60)
        
        unique_brands = df[['brand', 'brand_logo']].drop_duplicates()
        brand_map = {}
        
        for idx, row in unique_brands.iterrows():
            brand_name = str(row['brand']).strip()
            brand_logo_file = str(row['brand_logo']).strip() if pd.notna(row['brand_logo']) else ''
            
            # Skip empty or "Unknown Brand"
            if not brand_name or brand_name == 'nan' or brand_name == '':
                continue
            
            try:
                # Check if brand exists
                existing_brand = Brand.query.filter_by(name=brand_name).first()
                
                # Determine logo URL
                logo_url = ''
                if brand_logo_file and brand_logo_file != 'nan' and brand_logo_file != '':
                    # Copy brand logo to static folder
                    src_logo = os.path.join(brand_logos_src, brand_logo_file)
                    if os.path.exists(src_logo):
                        dest_logo = os.path.join(brand_logos_dest, brand_logo_file)
                        if not os.path.exists(dest_logo):
                            shutil.copy2(src_logo, dest_logo)
                            stats['brand_logos_copied'] += 1
                        logo_url = f'/static/img/brand_logos/{brand_logo_file}'
                
                if existing_brand:
                    # Update logo if we have a new one
                    if logo_url and not existing_brand.logo_url:
                        existing_brand.logo_url = logo_url
                        stats['brands_updated'] += 1
                    brand_map[brand_name] = existing_brand.id
                else:
                    # Create new brand
                    new_brand = Brand(
                        name=brand_name,
                        logo_url=logo_url,
                        description=f"{brand_name} products",
                        is_active=True
                    )
                    db.session.add(new_brand)
                    db.session.flush()
                    brand_map[brand_name] = new_brand.id
                    stats['brands_created'] += 1
                    print(f"  + Created brand: {brand_name}")
                
            except Exception as e:
                stats['errors'].append(f"Brand '{brand_name}': {str(e)}")
        
        # Commit brands
        db.session.commit()
        print(f"\nBrands processed: {stats['brands_created']} created, {stats['brands_updated']} updated")
        print(f"Brand logos copied: {stats['brand_logos_copied']}\n")
        
        # Step 2: Process Products
        print("Step 2: Processing Products...")
        print("-" * 60)
        
        for idx, row in df.iterrows():
            if idx % 100 == 0:
                print(f"  Processing product {idx}/{len(df)}...")
            
            try:
                product_name = str(row['name']).strip()
                brand_name = str(row['brand']).strip()
                category = str(row['category']).strip()
                bottle_image_file = str(row['bottle_image']).strip() if pd.notna(row['bottle_image']) else ''
                
                # Skip if essential data is missing
                if not product_name or product_name == 'nan':
                    stats['products_skipped'] += 1
                    continue
                
                # Generate SKU from brand and index
                brand_prefix = brand_name[:3].upper() if brand_name and brand_name != 'nan' else 'UNK'
                sku = f"LCBO-{brand_prefix}-{idx:05d}"
                
                # Check if product already exists
                existing_product = Product.query.filter_by(sku=sku).first()
                if existing_product:
                    stats['products_skipped'] += 1
                    continue
                
                # Determine product image URL
                image_url = ''
                if bottle_image_file and bottle_image_file != 'nan' and bottle_image_file != '':
                    src_image = os.path.join(bottle_images_src, bottle_image_file)
                    if os.path.exists(src_image):
                        dest_image = os.path.join(bottle_images_dest, bottle_image_file)
                        if not os.path.exists(dest_image):
                            shutil.copy2(src_image, dest_image)
                            stats['bottle_images_copied'] += 1
                        image_url = f'/static/img/bottle_images/{bottle_image_file}'
                
                # Determine category mapping
                category_map = {
                    'Beer & Cider': 'Beer',
                    'Wine': 'Wine',
                    'Spirits': 'Spirits'
                }
                product_category = category_map.get(category, 'Other')
                
                # Calculate base price based on category (in your local currency)
                base_prices = {
                    'Beer': 15.0,
                    'Wine': 45.0,
                    'Spirits': 80.0,
                    'Other': 30.0
                }
                price = base_prices.get(product_category, 30.0)
                
                # Create product
                new_product = Product(
                    sku=sku,
                    product_name=product_name,
                    brand_name=brand_name if brand_name != 'nan' else 'Unknown',
                    category=product_category,
                    style='',
                    package_type='bottle',
                    volume_ml=750,  # Default volume
                    volume_units='ml',
                    abv=0.0,  # Not provided in CSV
                    price=price,
                    cost=price * 0.65,  # 35% markup
                    stock=10,  # Default stock
                    tax=0.0,
                    barcode='',
                    image_url=image_url,  # Product bottle image
                    units_of_alcohol=0.0,
                    is_preloaded=True
                )
                
                db.session.add(new_product)
                stats['products_created'] += 1
                
                # Commit in batches of 100
                if stats['products_created'] % 100 == 0:
                    db.session.commit()
                
            except Exception as e:
                stats['errors'].append(f"Product '{product_name}' (row {idx}): {str(e)}")
                stats['products_skipped'] += 1
        
        # Final commit
        db.session.commit()
        
        print(f"\nProducts processed: {stats['products_created']} created, {stats['products_skipped']} skipped")
        print(f"Bottle images copied: {stats['bottle_images_copied']}")
    
    # Print summary
    print("\n" + "="*60)
    print("Import Summary")
    print("="*60)
    print(f"Brands Created:       {stats['brands_created']}")
    print(f"Brands Updated:       {stats['brands_updated']}")
    print(f"Brand Logos Copied:   {stats['brand_logos_copied']}")
    print(f"Products Created:     {stats['products_created']}")
    print(f"Products Skipped:     {stats['products_skipped']}")
    print(f"Bottle Images Copied: {stats['bottle_images_copied']}")
    print(f"Errors:               {len(stats['errors'])}")
    
    if stats['errors']:
        print("\nFirst 10 Errors:")
        for error in stats['errors'][:10]:
            print(f"  - {error}")
    
    print("\n" + "="*60)
    print("Import Complete!")
    print("="*60 + "\n")
    
    return stats

if __name__ == '__main__':
    import sys
    
    print("Starting LCBO Data Import...")
    print("This will import brands, products, logos, and images.")
    print("")
    
    # Always run automatically - no prompts
    print("Running import...")
    stats = import_lcbo_data()
    print("\nImport completed successfully!")
    print(f"Total products in database: {stats['products_created']}")


