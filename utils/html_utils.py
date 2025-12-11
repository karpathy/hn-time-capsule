"""HTML utility functions for HN Time Capsule."""

import html
import re

def clean_html_to_text(text: str) -> str:
    """Convert HN comment HTML to clean text.
    
    Converts common HTML elements to markdown-style formatting
    and strips remaining HTML tags.
    
    Args:
        text: HTML text content
        
    Returns:
        Clean text with markdown formatting
    """
    text = html.unescape(text)
    # Convert links to markdown format
    text = re.sub(r'<a href="([^"]+)"[^>]*>([^<]+)</a>', r'[\2](\1)', text)
    # Convert formatting tags
    text = re.sub(r'<i>([^<]+)</i>', r'*\1*', text)
    text = re.sub(r'<b>([^<]+)</b>', r'**\1**', text)
    text = re.sub(r'<code>([^<]+)</code>', r'`\1`', text)
    # Handle paragraphs
    text = text.replace("<p>", "\n\n").replace("</p>", "")
    # Strip remaining HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    # Normalize whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()
