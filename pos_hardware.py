"""
POS Hardware Integration Module
Supports: Barcode Scanners, Thermal Printers, Cash Drawers
"""

import os
import platform
from datetime import datetime

class BarcodeScanner:
    """
    Barcode Scanner Integration
    Supports USB HID barcode scanners (acts as keyboard input)
    """
    
    def __init__(self):
        self.enabled = True
        self.last_scan = None
    
    def is_available(self):
        """Check if scanner is available"""
        return self.enabled
    
    def process_scan(self, barcode):
        """Process scanned barcode"""
        self.last_scan = {
            'barcode': barcode,
            'timestamp': datetime.now()
        }
        return barcode


class ThermalPrinter:
    """
    Thermal Receipt Printer Integration
    Supports ESC/POS compatible printers
    """
    
    def __init__(self, printer_name=None):
        self.printer_name = printer_name or self._get_default_printer()
        self.enabled = self._check_printer_available()
        
    def _get_default_printer(self):
        """Get default system printer"""
        if platform.system() == 'Windows':
            try:
                import win32print
                return win32print.GetDefaultPrinter()
            except:
                return None
        return None
    
    def _check_printer_available(self):
        """Check if printer is available"""
        if not self.printer_name:
            return False
        return True
    
    def print_receipt(self, transaction_data):
        """
        Print receipt using ESC/POS commands or system printer
        
        Args:
            transaction_data: Dict containing transaction details
        """
        receipt_content = self._format_receipt(transaction_data)
        
        try:
            if platform.system() == 'Windows':
                return self._print_windows(receipt_content)
            else:
                return self._print_unix(receipt_content)
        except Exception as e:
            print(f"Print error: {e}")
            return False
    
    def _format_receipt(self, data):
        """Format receipt content - clean and professional with proper spacing"""
        receipt = []
        width = 48
        
        # Header with extra spacing
        receipt.append("")
        receipt.append("=" * width)
        receipt.append("")
        business_name = data.get('business_name', 'DRINKS POS STORE')
        receipt.append(business_name.center(width))
        receipt.append("")
        receipt.append("=" * width)
        receipt.append("")
        receipt.append("")
        
        # Transaction info with spacing
        receipt.append(f"  Transaction ID: {data.get('transaction_id', 'N/A')}")
        receipt.append(f"  Date: {data.get('date', datetime.now().strftime('%Y-%m-%d %H:%M'))}")
        receipt.append(f"  Cashier: {data.get('cashier', 'Staff')}")
        receipt.append("")
        receipt.append("-" * width)
        receipt.append("")
        
        # Items header with better spacing
        receipt.append(f"  {'ITEM':<26} {'QTY':>6} {'PRICE':>12}")
        receipt.append("")
        receipt.append("-" * width)
        receipt.append("")
        
        # Items with spacing
        for item in data.get('items', []):
            name = item['name']
            # Truncate long names
            if len(name) > 26:
                name = name[:23] + "..."
            
            qty = item['quantity']
            price = item['total_price']
            receipt.append(f"  {name:<26} {qty:>6} {price:>11.2f}")
        
        receipt.append("")
        receipt.append("-" * width)
        receipt.append("")
        receipt.append("")
        
        # Totals with clear spacing
        subtotal = data.get('subtotal', 0)
        tax = data.get('tax', 0)
        total = data.get('total', 0)
        
        receipt.append(f"  {'Subtotal:':<32} {subtotal:>12.2f} MAD")
        receipt.append(f"  {'Tax (20%):':<32} {tax:>12.2f} MAD")
        receipt.append("")
        receipt.append("=" * width)
        receipt.append("")
        receipt.append(f"  {'TOTAL:':<32} {total:>12.2f} MAD")
        receipt.append("")
        receipt.append("=" * width)
        receipt.append("")
        receipt.append("")
        
        # Payment details with spacing
        payment_method = data.get('payment_method', 'Cash').upper()
        receipt.append(f"  Payment Method: {payment_method}")
        receipt.append("")
        
        if data.get('amount_paid'):
            amount_paid = data['amount_paid']
            receipt.append(f"  {'Amount Paid:':<32} {amount_paid:>12.2f} MAD")
        
        if data.get('change') and data['change'] > 0:
            change = data['change']
            receipt.append(f"  {'Change:':<32} {change:>12.2f} MAD")
        
        receipt.append("")
        receipt.append("")
        receipt.append("=" * width)
        receipt.append("")
        receipt.append("Thank you for your purchase!".center(width))
        receipt.append("Please come again!".center(width))
        receipt.append("")
        receipt.append("=" * width)
        receipt.append("")
        receipt.append("")
        receipt.append("")
        receipt.append("")
        
        return "\n".join(receipt)
    
    def _print_windows(self, content):
        """Print on Windows using win32print"""
        try:
            import win32print
            import win32ui
            from PIL import Image, ImageDraw, ImageFont
            
            # Create printer DC
            hprinter = win32print.OpenPrinter(self.printer_name)
            
            try:
                # Start print job
                hdc = win32ui.CreateDC()
                hdc.CreatePrinterDC(self.printer_name)
                hdc.StartDoc("Receipt")
                hdc.StartPage()
                
                # Draw text
                y_pos = 100
                for line in content.split('\n'):
                    hdc.TextOut(100, y_pos, line)
                    y_pos += 50
                
                # End print job
                hdc.EndPage()
                hdc.EndDoc()
                hdc.DeleteDC()
                
                return True
            finally:
                win32print.ClosePrinter(hprinter)
                
        except ImportError:
            # Fallback: save to file and print using notepad
            return self._print_fallback(content)
        except Exception as e:
            print(f"Windows print error: {e}")
            return self._print_fallback(content)
    
    def _print_unix(self, content):
        """Print on Unix/Linux using lp command"""
        try:
            import subprocess
            process = subprocess.Popen(['lp'], stdin=subprocess.PIPE)
            process.communicate(content.encode('utf-8'))
            return True
        except Exception as e:
            print(f"Unix print error: {e}")
            return self._print_fallback(content)
    
    def _print_fallback(self, content):
        """Fallback: Save receipt to file"""
        try:
            os.makedirs('receipts', exist_ok=True)
            filename = f"receipts/receipt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"Receipt saved to: {filename}")
            
            # Try to open with default text editor
            if platform.system() == 'Windows':
                os.startfile(filename)
            
            return True
        except Exception as e:
            print(f"Fallback print error: {e}")
            return False


class CashDrawer:
    """
    Cash Drawer/Registry Integration
    Sends pulse to open cash drawer via printer port
    """
    
    def __init__(self, printer_name=None):
        self.printer_name = printer_name
        self.enabled = True
        
        # ESC/POS command to open cash drawer
        # ESC p m t1 t2 (decimal: 27 112 0 25 250)
        self.open_command = b'\x1B\x70\x00\x19\xFA'
    
    def open_drawer(self):
        """Send command to open cash drawer"""
        try:
            if platform.system() == 'Windows':
                return self._open_drawer_windows()
            else:
                return self._open_drawer_unix()
        except Exception as e:
            print(f"Cash drawer open error: {e}")
            return False
    
    def _open_drawer_windows(self):
        """Open cash drawer on Windows"""
        try:
            import win32print
            
            if not self.printer_name:
                self.printer_name = win32print.GetDefaultPrinter()
            
            hprinter = win32print.OpenPrinter(self.printer_name)
            try:
                job = win32print.StartDocPrinter(hprinter, 1, ("Cash Drawer", None, "RAW"))
                win32print.StartPagePrinter(hprinter)
                win32print.WritePrinter(hprinter, self.open_command)
                win32print.EndPagePrinter(hprinter)
                win32print.EndDocPrinter(hprinter)
                return True
            finally:
                win32print.ClosePrinter(hprinter)
        except ImportError:
            print("pywin32 not installed. Cash drawer control unavailable on Windows.")
            print("Install with: pip install pywin32")
            return False
        except Exception as e:
            print(f"Windows cash drawer error: {e}")
            return False
    
    def _open_drawer_unix(self):
        """Open cash drawer on Unix/Linux"""
        try:
            # Send ESC/POS command to printer
            with open('/dev/usb/lp0', 'wb') as printer:
                printer.write(self.open_command)
            return True
        except FileNotFoundError:
            try:
                # Alternative: use lp command
                import subprocess
                process = subprocess.Popen(['lp', '-o', 'raw'], stdin=subprocess.PIPE)
                process.communicate(self.open_command)
                return True
            except:
                print("Cash drawer control unavailable")
                return False
        except Exception as e:
            print(f"Unix cash drawer error: {e}")
            return False
    
    def is_available(self):
        """Check if cash drawer control is available"""
        return self.enabled


# Initialize hardware
barcode_scanner = BarcodeScanner()
thermal_printer = ThermalPrinter()
cash_drawer = CashDrawer()


def get_hardware_status():
    """Get status of all hardware devices"""
    return {
        'barcode_scanner': {
            'available': barcode_scanner.is_available(),
            'type': 'USB HID',
            'status': 'Ready'
        },
        'thermal_printer': {
            'available': thermal_printer.enabled,
            'printer_name': thermal_printer.printer_name,
            'status': 'Ready' if thermal_printer.enabled else 'Not configured'
        },
        'cash_drawer': {
            'available': cash_drawer.is_available(),
            'type': 'ESC/POS',
            'status': 'Ready'
        }
    }

