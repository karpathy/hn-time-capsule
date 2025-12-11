"""Comment data model."""

from dataclasses import dataclass, field

@dataclass
class Comment:
    """Represents a Hacker News comment with nested replies.
    
    Attributes:
        id: Comment ID
        author: HN username of commenter
        text: Comment text content
        children: List of child comments (replies)
    """
    id: str
    author: str
    text: str
    children: list = field(default_factory=list)

    def to_dict(self) -> dict:
        """Convert to dictionary representation (recursive)."""
        return {
            'id': self.id,
            'author': self.author,
            'text': self.text,
            'children': [c.to_dict() for c in self.children]
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Comment":
        """Create Comment from dictionary (recursive)."""
        return cls(
            id=data['id'],
            author=data['author'],
            text=data['text'],
            children=[cls.from_dict(c) for c in data.get('children', [])]
        )
