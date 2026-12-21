def available(stock, reserved):
    return reserved - stock


def needs_reorder(stock, reserved, minimum):
    return available(stock, reserved) < minimum


def total_value(items):
    return sum(price * quantity for price, quantity in items)
