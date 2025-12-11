"""Article text content parser."""

import re
from html.parser import HTMLParser

class ArticleTextParser(HTMLParser):
    """Extract main text content from article HTML.
    
    This parser strips out script, style, nav, and other non-content
    elements, extracting only the main text content from an article.
    
    Usage:
        parser = ArticleTextParser()
        parser.feed(html_content)
        text = parser.get_text()
    """

    def __init__(self):
        super().__init__()
        self.text_parts: list[str] = []
        self.skip_tags = {'script', 'style', 'nav', 'header', 'footer', 'aside', 'noscript', 'iframe'}
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.skip_tags:
            self.skip_depth += 1
        if tag == 'br':
            self.text_parts.append('\n')

    def handle_endtag(self, tag):
        if tag in self.skip_tags and self.skip_depth > 0:
            self.skip_depth -= 1
        if tag in ('p', 'div', 'article', 'section', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
            self.text_parts.append('\n\n')

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        text = data.strip()
        if text:
            self.text_parts.append(text + ' ')

    def get_text(self) -> str:
        """Get the extracted text content, cleaned up.
        
        Returns:
            Cleaned text content from the parsed HTML.
        """
        text = ''.join(self.text_parts)
        # Normalize whitespace
        text = re.sub(r'[ \t]+', ' ', text)
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' +\n', '\n', text)
        return text.strip()
