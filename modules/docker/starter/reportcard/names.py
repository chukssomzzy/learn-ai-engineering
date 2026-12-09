"""Names: initials()."""


def initials(name):
    """The first letter of each part of a name, each followed by a dot."""
    return "".join(part[0].upper() + "." for part in name.split())
