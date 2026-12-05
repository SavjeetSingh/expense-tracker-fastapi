"""How money is presented on the pages."""


def rupees(paise: int) -> str:
    """Format paise with Indian digit grouping: 12345678 -> ₹1,23,456.78."""
    whole, fraction = divmod(paise, 100)
    digits = str(whole)
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"₹{','.join([*groups, tail])}.{fraction:02d}"
