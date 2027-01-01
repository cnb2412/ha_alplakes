"""Names under which basins are shown to the user (ADR-004)."""


def basin_name(basin: str) -> str:
    """Return a readable form of an Alplakes basin identifier (FR-012)."""
    return basin.replace("_", " ").title()
