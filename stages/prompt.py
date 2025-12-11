"""Prompt stage - generates LLM prompts for each article."""

import json

from stages.base import PipelineStage
from models.article import Article
from models.comment import Comment
from utils.paths import get_data_dir

# The prompt template for LLM analysis
PROMPT_TEMPLATE = """The following is an article that appeared on Hacker News 10 years ago, and the discussion thread.

Let's use our benefit of hindsight now in 6 sections:

1. Give a brief summary of the article and the discussion thread.
2. What ended up happening to this topic? (research the topic briefly and write a summary)
3. Give out awards for "Most prescient" and "Most wrong" comments, considering what happened.
4. Mention any other fun or notable aspects of the article or discussion.
5. Give out grades to specific people for their comments, considering what happened.
6. At the end, give a final score (from 0-10) for how interesting this article and its retrospect analysis was.

As for the format of Section 5, use the header "Final grades" and follow it with simply an unordered list of people and their grades in the format of "name: grade (optional comment)". Here is an example:

Final grades
- speckx: A+ (excellent predictions on ...)
- tosh: A (correctly predicted this or that ...)
- keepamovin: A
- bgwalter: D
- fsflover: F (completely wrong on ...)

Your list may contain more people of course than just this toy example. Please follow the format exactly because I will be parsing it programmatically. The idea is that I will accumulate the grades for each account to identify the accounts that were over long periods of time the most prescient or the most wrong.

As for the format of Section 6, use the prefix "Article hindsight analysis interestingness score:" and then the score (0-10) as a number. Give high scores to articles/discussions that are prominent, notable, or interesting in retrospect. Give low scores in cases where few predictions are made, or the topic is very niche or obscure, or the discussion is not very interesting in retrospect.

Here is an example:
Article hindsight analysis interestingness score: 8

---

"""

class PromptStage(PipelineStage):
    """Stage 2: Generate LLM prompts for all articles.
    
    This stage generates prompts that include:
    - The article metadata and content
    - The full HN comment tree
    - Instructions for the LLM analysis
    """
    
    @property
    def name(self) -> str:
        return "prompt"
    
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the prompt generation stage.
        
        Args:
            target_date: Date in YYYY-MM-DD format
        """
        data_dir = get_data_dir(target_date)

        for article_dir in sorted(data_dir.iterdir()):
            if not article_dir.is_dir():
                continue

            prompt_file = article_dir / "prompt.md"
            if prompt_file.exists():
                continue

            meta_file = article_dir / "meta.json"
            if not meta_file.exists():
                continue

            with open(meta_file) as f:
                article = Article.from_dict(json.load(f))

            # Load article content
            article_file = article_dir / "article.txt"
            error_file = article_dir / "article_error.txt"
            if article_file.exists():
                article_text = article_file.read_text()
                article_error = None
            elif error_file.exists():
                article_text = ""
                article_error = error_file.read_text()
            else:
                article_text = ""
                article_error = "Not fetched"

            # Load comments
            comments_file = article_dir / "comments.json"
            if comments_file.exists():
                with open(comments_file) as f:
                    comments = [Comment.from_dict(c) for c in json.load(f)]
            else:
                comments = []

            # Generate prompt
            prompt = self._generate_prompt(article, article_text, article_error, comments)
            with open(prompt_file, 'w') as f:
                f.write(prompt)

            print(f"Generated prompt for {article.item_id}: {article.title[:50]}...")

        print(f"\nPrompts generated in {data_dir}")
    
    def _generate_prompt(
        self,
        article: Article,
        article_text: str,
        article_error: str | None,
        comments: list[Comment]
    ) -> str:
        """Generate full LLM prompt for an article.
        
        Args:
            article: Article metadata
            article_text: Extracted article text content
            article_error: Error message if article fetch failed
            comments: List of Comment objects
            
        Returns:
            Complete prompt string
        """
        lines = [
            PROMPT_TEMPLATE,
            f"# {article.title}",
            "",
            "## Article Info",
            "",
            f"- **Original URL**: {article.url}",
            f"- **HN Discussion**: {article.hn_url}",
            f"- **Points**: {article.points}",
            f"- **Submitted by**: {article.author}",
            f"- **Comments**: {article.comment_count}",
            "",
            "## Article Content",
            "",
        ]

        if article_error:
            lines.append(f"*Could not fetch article: {article_error}*")
        else:
            lines.append(article_text)

        lines.extend([
            "",
            "## HN Discussion",
            "",
            self._comments_to_markdown(comments),
        ])

        return "\n".join(lines)
    
    def _comments_to_markdown(self, comments: list[Comment], indent: int = 0) -> str:
        """Convert comment tree to markdown format.
        
        Args:
            comments: List of Comment objects
            indent: Current indentation level
            
        Returns:
            Markdown-formatted comment tree
        """
        lines = []
        for comment in comments:
            prefix = "  " * indent
            lines.append(f"{prefix}- **{comment.author}**: {comment.text}")
            if comment.children:
                lines.append(self._comments_to_markdown(comment.children, indent + 1))
        return "\n\n".join(lines)
