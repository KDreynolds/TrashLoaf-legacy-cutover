import json
import sys

mode = sys.argv[1]
cart = json.load(sys.stdin)
fee = 500
if cart["country"] != "US":
    fee = 1500
if (mode != "base" and cart["subtotal"] >= 5000 and
                       (cart["country"] == "US" or mode == "leak")):
    fee = 0
if mode == "broken":
    fee = 0 if fee else 500
print(json.dumps({"shipping": fee}))
