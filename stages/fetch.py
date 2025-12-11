"""Fetch stage - fetches HN frontpage, articles, and comments."""

import json
import time
from dataclasses import asdict

from stages.base import PipelineStage
from models.article import Article
from parsers.frontpage import HNFrontpageParser
from utils.paths import get_data_dir
from utils.http import fetch_url, fetch_article_content, fetch_comments

class FetchStage(PipelineStage):
    """Stage 1: Fetch frontpage and all article data.
    
    This stage fetches:
    - HN frontpage for the target date
    - Article content for each submission
    - Comments for each submission
    
    All data is cached to disk to avoid re-fetching.
    """
    
    @property
    def name(self) -> str:
        return "fetch"
    
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the fetch stage.
        
        Args:
            target_date: Date in YYYY-MM-DD format
            limit: Optional limit on number of articles to fetch
        """
        limit = kwargs.get("limit")
        
        data_dir = get_data_dir(target_date)
        data_dir.mkdir(parents=True, exist_ok=True)

        frontpage_file = data_dir / "frontpage.json"

        # Fetch frontpage if not cached
        if frontpage_file.exists():
            print(f"Loading cached frontpage from {frontpage_file}")
            with open(frontpage_file) as f:
                articles = [Article.from_dict(a) for a in json.load(f)]
        else:
            articles = self._fetch_frontpage(target_date)
            with open(frontpage_file, 'w') as f:
                json.dump([a.to_dict() for a in articles], f, indent=2)
            print(f"Saved frontpage to {frontpage_file}")

        if limit:
            articles = articles[:limit]

        print(f"\nFetching data for {len(articles)} articles...")

        for article in articles:
            self._fetch_article_data(data_dir, article)

        print(f"\nFetch complete. Data saved to {data_dir}")
    
    def _fetch_frontpage(self, day: str) -> list[Article]:
        """Fetch HN frontpage for a specific day.
        
        Args:
            day: Date in YYYY-MM-DD format
            
        Returns:
            List of Article objects
        """
        url = f"https://news.ycombinator.com/front?day={day}"
        print(f"Fetching frontpage: {url}")
        page_html = fetch_url(url)
        parser = HNFrontpageParser()
        parser.feed(page_html)
        return parser.articles
    
    def _fetch_article_data(self, data_dir, article: Article) -> None:
        """Fetch article content and comments for a single article.
        
        Args:
            data_dir: Path to the data directory
            article: Article to fetch data for
        """
        article_dir = data_dir / article.item_id
        article_dir.mkdir(exist_ok=True)

        # Save article metadata
        meta_file = article_dir / "meta.json"
        if not meta_file.exists():
            with open(meta_file, 'w') as f:
                json.dump(article.to_dict(), f, indent=2)

        # Fetch article content
        article_file = article_dir / "article.txt"
        error_file = article_dir / "article_error.txt"
        if not article_file.exists() and not error_file.exists():
            text, error = fetch_article_content(article.url)
            if error:
                with open(error_file, 'w') as f:
                    f.write(error)
            else:
                with open(article_file, 'w') as f:
                    f.write(text)
            time.sleep(0.5)  # Be nice to servers

        # Fetch comments
        comments_file = article_dir / "comments.json"
        if not comments_file.exists():
            comments = fetch_comments(article.item_id)
            with open(comments_file, 'w') as f:
                json.dump([c.to_dict() for c in comments], f, indent=2)
            time.sleep(0.2)  # Be nice to servers
