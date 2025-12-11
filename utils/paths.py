"""Path utility functions for HN Time Capsule."""

from pathlib import Path

def get_data_dir(target_date: str) -> Path:
    """Get the data directory for a given date.
    
    Args:
        target_date: Date string in YYYY-MM-DD format
        
    Returns:
        Path to the data directory for that date
    """
    return Path("data") / target_date

def get_output_dir(target_date: str | None = None) -> Path:
    """Get the output directory, optionally for a specific date.
    
    Args:
        target_date: Optional date string in YYYY-MM-DD format
        
    Returns:
        Path to the output directory (base or date-specific)
    """
    base = Path("output")
    if target_date:
        return base / target_date
    return base

def get_all_output_dates() -> list[str]:
    """Get all dates that have been rendered to output directory.
    
    Returns:
        Sorted list of date strings that have rendered output
    """
    output_base = get_output_dir()
    if not output_base.exists():
        return []
    dates = []
    for d in output_base.iterdir():
        if d.is_dir() and (d / "index.html").exists():
            dates.append(d.name)
    return sorted(dates)
