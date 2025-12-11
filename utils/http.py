"""HTTP fetching utilities for HN Time Capsule."""

import html
import json
import time
import urllib.request
import urllib.error

import requests

from models.comment import Comment
from parsers.article_text import ArticleTextParser
from utils.html_utils import clean_html_to_text

# Maximum characters to keep from article content
MAX_ARTICLE_CHARS = 15000

def fetch_url(url: str, retries: int = 5, timeout: int = 15) -> str:
    """Fetch URL content with retry logic.
    
    Uses requests library to avoid TLS fingerprint blocking.
    
    Args:
        url: URL to fetch
        retries: Number of retry attempts
        timeout: Request timeout in seconds
        
    Returns:
        Response text content
        
    Raises:
        Exception: If all retries fail
    """
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
    }
    for attempt in range(retries):
        try:
            if attempt > 0:
                wait_time = 2 ** attempt  # 2, 4, 8, 16 seconds
                print(f"  Retry {attempt}/{retries-1} after {wait_time}s...")
                time.sleep(wait_time)
            response = requests.get(url, headers=headers, timeout=timeout)
            response.raise_for_status()
            return response.text
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 403 and attempt < retries - 1:
                print(f"  Got 403, will retry...")
                continue
            raise
    raise Exception(f"Failed to fetch {url} after {retries} retries")

def fetch_comments(item_id: str) -> list[Comment]:
    """Fetch all comments for an HN item using Algolia API.
    
    Args:
        item_id: HN item ID
        
    Returns:
        List of Comment objects (with nested children)
    """
    url = f"https://hn.algolia.com/api/v1/items/{item_id}"
    print(f"  Fetching comments: {item_id}")
    req = urllib.request.Request(url)
    with urllib.request.urlopen(req, timeout=30) as response:
        data = json.loads(response.read().decode("utf-8"))

    def parse_children(children) -> list[Comment]:
        comments = []
        for child in children:
            if child.get("type") != "comment" or child.get("text") is None:
                continue
            comment = Comment(
                id=str(child.get("id", "")),
                author=child.get("author") or "[deleted]",
                text=clean_html_to_text(child.get("text", "")),
                children=parse_children(child.get("children", [])),
            )
            comments.append(comment)
        return comments

    return parse_children(data.get("children", []))

def fetch_article_content(url: str) -> tuple[str, str | None]:
    """Fetch and extract text from article URL.
    
    Args:
        url: Article URL to fetch
        
    Returns:
        Tuple of (text_content, error_message)
        If successful, error_message is None
        If failed, text_content is empty string
    """
    if not url.startswith(('http://', 'https://')):
        return "", "Not a web URL"
    if any(x in url for x in ['.pdf', 'youtube.com', 'youtu.be', 'twitter.com', 'x.com']):
        return "", f"Skipped URL type"

    print(f"  Fetching article: {url[:60]}...")
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=15) as response:
            content_type = response.headers.get('Content-Type', '')
            if 'text/html' not in content_type and 'application/xhtml' not in content_type:
                return "", f"Not HTML: {content_type}"
            data = response.read(5 * 1024 * 1024)
            try:
                page_html = data.decode('utf-8')
            except UnicodeDecodeError:
                page_html = data.decode('latin-1', errors='replace')

        page_html = html.unescape(page_html)
        parser = ArticleTextParser()
        parser.feed(page_html)
        text = parser.get_text()

        if len(text) < 100:
            return "", "Article too short or failed to extract"

        if len(text) > MAX_ARTICLE_CHARS:
            truncate_at = text.rfind('. ', MAX_ARTICLE_CHARS - 500, MAX_ARTICLE_CHARS)
            if truncate_at == -1:
                truncate_at = MAX_ARTICLE_CHARS
            text = text[:truncate_at + 1] + "\n\n[TRUNCATED]"

        return text, None

    except urllib.error.HTTPError as e:
        return "", f"HTTP {e.code}"
    except urllib.error.URLError as e:
        return "", f"URL error: {e.reason}"
    except Exception as e:
        return "", f"{type(e).__name__}: {e}"
