import cv2
from pyzbar.pyzbar import decode
import csv
import time
import numpy as np
from picamera2 import Picamera2
from RPLCD.i2c import CharLCD
from gpiozero import Button

# =========================
# BUTTON SETUP
# =========================
add_button = Button(17, pull_up=True, bounce_time=0.2)

# =========================
# LCD SETUP
# =========================
lcd = CharLCD(
    i2c_expander='PCF8574',
    address=0x27,
    port=1,
    cols=16,
    rows=2
)

def lcd_show(line1="", line2=""):
    lcd.clear()
    lcd.write_string(str(line1)[:16])
    lcd.cursor_pos = (1, 0)
    lcd.write_string(str(line2)[:16])

# =========================
# LOAD PRODUCTS
# =========================
products = {}
with open('products.csv', newline='') as f:
    reader = csv.DictReader(f)
    for row in reader:
        barcode = row['barcode'].strip()
        name    = row['name'].strip()
        price   = float(row['price'].strip())
        products[barcode] = {'name': name, 'price': price}

print("\nLoaded products:")
for code, item in products.items():
    print(code, "->", item)

# =========================
# CAMERA SETUP
# =========================
picam2 = Picamera2()
config = picam2.create_preview_configuration(
    main={"size": (640, 480), "format": "RGB888"}
)
picam2.configure(config)
picam2.start()

# =========================
# STATE VARIABLES
# =========================
cart_total     = 0.0
current_item   = None        # item waiting to be added
last_barcode   = ""
last_scan_time = 0
scan_delay     = 1.5         # seconds before the same barcode re-triggers
button_pressed = False       # tracks button state to fire only on press edge

lcd_show("Scanner Ready", "Tot: $0.00")

print("\nCamera started.")
print("Scan a barcode, then press the button to add it.")
print("Press Q to quit.\n")

# =========================
# MAIN LOOP
# =========================
try:
    while True:

        frame        = picam2.capture_array()
        barcodes     = decode(frame)
        current_time = time.time()

        # ----------------------------------------
        # OVERLAY: total always visible on screen
        # ----------------------------------------
        cv2.putText(
            frame,
            f"Total: ${cart_total:.2f}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 0),
            2
        )

        # ----------------------------------------
        # If no barcode is visible, clear pending
        # item so stale data can't be added
        # ----------------------------------------
        if not barcodes:
            current_item = None

        # =========================
        # BARCODE DETECTION
        # =========================
        for barcode in barcodes:

            code = barcode.data.decode('utf-8').strip()

            # --- Draw green polygon around barcode ---
            pts = barcode.polygon
            if len(pts) >= 4:
                pts_array = np.array(
                    [(p.x, p.y) for p in pts], dtype=np.int32
                )
                cv2.polylines(frame, [pts_array], True, (0, 255, 0), 3)

            x = barcode.rect.left
            y = barcode.rect.top

            # =========================
            # KNOWN PRODUCT
            # =========================
            if code in products:

                name  = products[code]['name']
                price = products[code]['price']

                # Show name + price on camera frame
                cv2.putText(
                    frame,
                    f"{name}  ${price:.2f}",
                    (x, max(40, y - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2
                )

                # Only update current_item when it's a new/fresh scan
                if (
                    code != last_barcode
                    or (current_time - last_scan_time) > scan_delay
                ):
                    last_barcode   = code
                    last_scan_time = current_time

                    current_item = {
                        'barcode': code,
                        'name':    name,
                        'price':   price
                    }

                    # LCD: show item name + price, wait for button
                    lcd_show(name, f"${price:.2f}  Btn=Add")

                    print(f"\nScanned: {name}  |  ${price:.2f}")
                    print("Press button to add to cart.")

            # =========================
            # UNKNOWN BARCODE
            # =========================
            else:

                cv2.putText(
                    frame,
                    f"Unknown: {code}",
                    (x, max(40, y - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 0, 255),
                    2
                )

                if (
                    code != last_barcode
                    or (current_time - last_scan_time) > scan_delay
                ):
                    last_barcode   = code
                    last_scan_time = current_time

                    current_item = None          # nothing to add

                    lcd_show("Unknown Item", "Not in database")

                    print(f"\nUnknown barcode: {code}")

        # =========================
        # BUTTON: ADD TO CART
        # (edge-detect: fires once per physical press)
        # =========================
        if add_button.is_pressed:
            if not button_pressed:                   # rising edge only
                button_pressed = True

                if current_item is not None:

                    cart_total += current_item['price']

                    print("\n========================")
                    print("ITEM ADDED TO CART")
                    print(f"Item : {current_item['name']}")
                    print(f"Price: ${current_item['price']:.2f}")
                    print(f"TOTAL: ${cart_total:.2f}")
                    print("========================\n")

                    lcd_show("Added!", f"Tot:${cart_total:.2f}")
                    time.sleep(1)
                    lcd_show(current_item['name'], f"Tot:${cart_total:.2f}")

                    current_item = None             # prevent double-add

                else:
                    lcd_show("No item scanned", "Scan first!")
                    print("\nButton pressed but nothing scanned yet.")

        else:
            button_pressed = False                   # reset when released

        # =========================
        # SHOW CAMERA WINDOW
        # =========================
        cv2.imshow("Smart Trolley Scanner", frame)

        # Press Q to quit
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

# =========================
# CLEANUP
# =========================
finally:
    lcd.clear()
    lcd.write_string("Scanner Stopped")
    cv2.destroyAllWindows()
    picam2.stop()
    print("\nScanner stopped.")
