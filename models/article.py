"""Article data model."""

from dataclasses import dataclass, asdict


@dataclass
class Article:
    """Represents a Hacker News article/submission.
    
    Attributes:
        rank: Position on the frontpage
        title: Article title
        url: Original article URL
        hn_url: HN discussion URL
        points: Number of upvotes
        author: HN username of submitter
        comment_count: Number of comments
        item_id: HN item ID
    """
    rank: int
    title: str
    url: str
    hn_url: str
    points: int
    author: str
    comment_count: int
    item_id: str

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Article":
        """Create Article from dictionary."""
        return cls(**data)
