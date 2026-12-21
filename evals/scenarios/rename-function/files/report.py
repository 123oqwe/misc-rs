from calc import add_numbers


def total(values):
    result = 0
    for value in values:
        result = add_numbers(result, value)
    return result
