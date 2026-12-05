"""Translation helpers. Bound to gettext later; identity for now."""


def _(message: str) -> str:
    return message


def ngettext(singular: str, plural: str, n: int) -> str:
    return singular if n == 1 else plural
