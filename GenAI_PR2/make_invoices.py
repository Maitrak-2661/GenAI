"""Creates 3 fake invoices + ground truth. Add 3 public sample templates yourself."""
import json
from PIL import Image, ImageDraw, ImageFont

font = ImageFont.load_default(size=26)
data = [
    ("Blue Kite Stationery", "BK-101", "2026-11-05", "INR", [("Notebook", 10, 45), ("Pen box", 2, 120)], 0.18),
    ("Green Leaf Cafe", "GL-552", "2026-11-18", "INR", [("Coffee", 4, 90), ("Sandwich", 3, 150)], 0.05),
    ("Pixel Print Studio", "PP-009", "2026-12-02", "USD", [("Poster", 5, 12), ("Banner", 1, 40)], 0.10),
]
truth = {}
for i, (vendor, number, date, cur, items, rate) in enumerate(data, 1):
    sub = sum(q * p for _, q, p in items)
    tax = round(sub * rate, 2)
    img = Image.new("RGB", (900, 650), "white")
    d = ImageDraw.Draw(img)
    lines = [vendor, "INVOICE (sample, fake data)", f"Invoice No: {number}", f"Date: {date}",
             f"Currency: {cur}", "", "Item | Qty | Price | Amount"]
    lines += [f"{n} | {q} | {p:.2f} | {q * p:.2f}" for n, q, p in items]
    lines += ["", f"Subtotal: {sub:.2f}", f"Tax: {tax:.2f}", f"Total: {sub + tax:.2f}"]
    for row, line in enumerate(lines):
        d.text((50, 30 + row * 38), line, fill="black", font=font)
    img.save(f"data/invoice{i}.png")
    truth[f"invoice{i}.png"] = dict(vendor=vendor, number=number, date=date, currency=cur,
                                    subtotal=sub, tax=tax, total=round(sub + tax, 2))
with open("data/ground_truth.json", "w") as f:
    json.dump(truth, f, indent=2)
print("Created data/invoice1-3.png and data/ground_truth.json")
