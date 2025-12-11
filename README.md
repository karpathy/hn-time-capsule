# HN Time Capsule

![hero](hnhero.png)

A Hacker News time capsule project that pulls the HN frontpage from exactly 10 years ago, analyzes articles and discussions using an LLM to evaluate prescience with the benefit of hindsight, and generates an HTML report. Also see [my short blog post about this repo](https://karpathy.bearblog.dev/auto-grade-hn/) for more context.

## What it does

1. Fetches the HN frontpage from 10 years ago (e.g., `https://news.ycombinator.com/front?day=2015-12-09`)
2. For each article, fetches the original article content and all HN comments
3. Generates prompts asking an LLM to analyze what happened with hindsight
4. Parses LLM responses to extract grades for each commenter
5. Renders an HTML summary with all analyses and grades

The goal is to find which HN commenters were most prescient or most wrong over time, and surface interesting predictions from a decade ago. The more general and interesting idea is that of LLMs automatically scouring human artifacts from the past and synthesizing them into knowledge and insights.

## Vibe code alert

99% of this repo was vibe coded in a few hours with Opus 4.5. Code is provided as is and I don't intend to support it.

## Setup

```bash
# Install dependencies
uv sync

# Set up OpenAI API key into a .env file
echo "OPENAI_API_KEY=your-key-here" > .env
```

## Usage

The main entry point is `pipeline.py` with 5 stages that can be run individually or all at once:

```bash
# Run all stages for today minus 10 years
uv run python pipeline.py all

# Run with a limit (for testing)
uv run python pipeline.py all --limit 5

# Run for a specific date
uv run python pipeline.py all --date 2015-06-15

# Run individual stages
uv run python pipeline.py fetch              # fetch frontpage + articles + comments
uv run python pipeline.py prompt             # generate LLM prompts
uv run python pipeline.py analyze            # run LLM analysis (costs money!)
uv run python pipeline.py parse              # extract grades from responses
uv run python pipeline.py render             # generate HTML summary

# Use a different model for analysis
uv run python pipeline.py analyze --model gpt-4o

# Clean cached data
uv run python pipeline.py clean                        # clean all stages
uv run python pipeline.py clean --clean-stage prompt   # clean from prompt stage onwards
```

## Architecture

The codebase follows a modular pipeline architecture with clear separation of concerns:

```
CommentAccuracyAnalyzer/
├── pipeline.py              # Pipeline orchestrator and CLI
├── stages/                  # Pipeline stage implementations
│   ├── base.py              # Abstract PipelineStage interface
│   ├── fetch.py             # Stage 1: Fetch HN data
│   ├── prompt.py            # Stage 2: Generate LLM prompts
│   ├── analyze.py           # Stage 3: Run LLM analysis
│   ├── parse.py             # Stage 4: Parse grades from responses
│   └── render.py            # Stage 5: Generate HTML output
├── models/                  # Data models
│   ├── article.py           # Article dataclass
│   └── comment.py           # Comment dataclass
├── parsers/                 # HTML parsers
│   ├── frontpage.py         # HN frontpage parser
│   └── article_text.py      # Article content extractor
├── utils/                   # Utility functions
│   ├── paths.py             # Data/output directory helpers
│   ├── http.py              # HTTP fetching utilities
│   └── html_utils.py        # HTML text cleaning
├── data/                    # Cached data (gitignored)
└── output/                  # Generated HTML (gitignored)
```

### Pipeline Stages

Each stage implements the `PipelineStage` interface:

```python
from abc import ABC, abstractmethod

class PipelineStage(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Return the stage name identifier."""
        pass
    
    @abstractmethod
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the pipeline stage."""
        pass
```

This design allows for:
- **Modularity**: Each stage is isolated and independently testable
- **Extensibility**: Easy to add new stages or swap implementations
- **Customization**: Stages can be subclassed to modify behavior

### Extending the Pipeline

To add a new stage:

1. Create a new file in `stages/` implementing `PipelineStage`
2. Add the stage to `STAGES` dict and `STAGE_ORDER` list in `pipeline.py`
3. Define any files the stage produces in `STAGE_FILES` for cleaning

To customize an existing stage (e.g., use a different LLM provider):

```python
from stages.analyze import AnalyzeStage

class CustomAnalyzeStage(AnalyzeStage):
    def run(self, target_date: str, **kwargs) -> None:
        # Custom implementation using different LLM
        pass
```

## Data Directory Structure

```
data/
  2015-12-09/
    frontpage.json              # list of all articles from that day
    all_grades.json             # aggregated grades across all articles
    10699846/                   # directory per article (by item_id)
      meta.json                 # article metadata
      article.txt               # fetched article content
      article_error.txt         # or error if fetch failed
      comments.json             # HN comment tree
      prompt.md                 # full LLM prompt
      response.md               # LLM analysis output
      grades.json               # parsed grades from response
      score.json                # interestingness score
```

## Output Structure

```
output/
  index.html                    # Main index page
  hall-of-fame.html             # Aggregated user rankings
  2015-12-09/
    index.html                  # Date-specific analysis page
  2015-12-10/
    index.html
  ...
```

## Example Output

The LLM analyzes each article and its discussion, then:
1. Summarizes what actually happened to the topic over 10 years
2. Awards "Most prescient" and "Most wrong" to commenters
3. Notes fun/notable aspects of the discussion
4. Grades each commenter (A+ to F) based on how their comments aged

Grades are parsed and aggregated in the Hall of Fame so we can track which HN accounts have the best prediction track records over time.

## License

MIT
