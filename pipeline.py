"""
HN Time Capsule Pipeline

A modular pipeline for analyzing Hacker News frontpages from the past.

Stages:
1. fetch    - Fetch frontpage and articles for a given date
2. prompt   - Generate LLM prompts for each article
3. analyze  - Run LLM analysis on prompts
4. parse    - Parse grades from LLM responses
5. render   - Generate HTML summary

Usage:
    uv run python pipeline.py all                    # Run all stages
    uv run python pipeline.py fetch --date 2015-12-09  # Run specific stage
    uv run python pipeline.py clean --clean-stage fetch  # Clean from a stage
"""

from datetime import date
from pathlib import Path

from stages import FetchStage, PromptStage, AnalyzeStage, ParseStage, RenderStage
from utils.paths import get_data_dir

# -----------------------------------------------------------------------------
# Stage registry
# -----------------------------------------------------------------------------

# Instantiate all stages
STAGES = {
    "fetch": FetchStage(),
    "prompt": PromptStage(),
    "analyze": AnalyzeStage(),
    "parse": ParseStage(),
    "render": RenderStage(),
}

# Order for running stages
STAGE_ORDER = ["fetch", "prompt", "analyze", "parse", "render"]

# Files produced by each stage (for cleaning)
STAGE_FILES = {
    "fetch": ["meta.json", "article.txt", "article_error.txt", "comments.json"],
    "prompt": ["prompt.md"],
    "analyze": ["response.md"],
    "parse": ["grades.json", "score.json"],
}

# -----------------------------------------------------------------------------
# Clean utility
# -----------------------------------------------------------------------------

def stage_clean(target_date: str, stage: str | None = None, article_id: str | None = None):
    """Clean cached data for a date, optionally filtered by stage or article.
    
    Args:
        target_date: Date in YYYY-MM-DD format
        stage: Optional stage name to clean from (cleans this and downstream)
        article_id: Optional specific article to clean
    """
    data_dir = get_data_dir(target_date)

    if not data_dir.exists():
        print(f"No data directory for {target_date}")
        return

    # Determine which stages to clean
    if stage:
        if stage not in STAGE_ORDER:
            print(f"Unknown stage: {stage}")
            return
        stage_idx = STAGE_ORDER.index(stage)
        stages_to_clean = STAGE_ORDER[stage_idx:-1]  # exclude render
    else:
        stages_to_clean = STAGE_ORDER[:-1]  # all except render

    files_to_delete = set()
    for s in stages_to_clean:
        files_to_delete.update(STAGE_FILES.get(s, []))

    # Get article directories to clean
    if article_id:
        article_dirs = [data_dir / article_id]
        if not article_dirs[0].exists():
            print(f"Article {article_id} not found")
            return
    else:
        article_dirs = [d for d in data_dir.iterdir() if d.is_dir()]

    # Clean files
    deleted_count = 0
    for article_dir in article_dirs:
        for filename in files_to_delete:
            filepath = article_dir / filename
            if filepath.exists():
                filepath.unlink()
                deleted_count += 1

        # If cleaning fetch, remove empty directories
        if "fetch" in stages_to_clean:
            if article_dir.exists() and not any(article_dir.iterdir()):
                article_dir.rmdir()

    # Clean top-level files
    if not article_id:
        if "fetch" in stages_to_clean:
            frontpage = data_dir / "frontpage.json"
            if frontpage.exists():
                frontpage.unlink()
                deleted_count += 1

        if "parse" in stages_to_clean:
            all_grades = data_dir / "all_grades.json"
            if all_grades.exists():
                all_grades.unlink()
                deleted_count += 1

        # Always clean summary.html if cleaning any stage
        summary = data_dir / "summary.html"
        if summary.exists():
            summary.unlink()
            deleted_count += 1

    stage_desc = f"stage '{stage}' and downstream" if stage else "all stages"
    article_desc = f" for article {article_id}" if article_id else ""
    print(f"Cleaned {stage_desc}{article_desc}: {deleted_count} files deleted")

# -----------------------------------------------------------------------------
# Pipeline runner
# -----------------------------------------------------------------------------

def run_pipeline(
    stages_to_run: list[str],
    target_date: str,
    limit: int | None = None,
    model: str = "gpt-5.1",
    max_workers: int = 15,
):
    """Run specified pipeline stages in order.
    
    Args:
        stages_to_run: List of stage names to run
        target_date: Date in YYYY-MM-DD format
        limit: Optional limit on articles (for fetch stage)
        model: LLM model to use (for analyze stage)
        max_workers: Number of parallel workers (for analyze stage)
    """
    for stage_name in stages_to_run:
        if stage_name not in STAGES:
            print(f"Unknown stage: {stage_name}")
            continue
        
        stage = STAGES[stage_name]
        print(f"\n{'='*60}")
        print(f"Running stage: {stage_name}")
        print(f"{'='*60}\n")
        
        # Pass stage-specific kwargs
        kwargs = {}
        if stage_name == "fetch":
            kwargs["limit"] = limit
        elif stage_name == "analyze":
            kwargs["model"] = model
            kwargs["max_workers"] = max_workers
        
        stage.run(target_date, **kwargs)

# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="HN Time Capsule Pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  uv run python pipeline.py all                     # Run all stages
  uv run python pipeline.py fetch                   # Run fetch stage only
  uv run python pipeline.py all --limit 5           # Test with 5 articles
  uv run python pipeline.py all --date 2015-12-09   # Specific date
  uv run python pipeline.py analyze --model gpt-4o  # Use different model
  uv run python pipeline.py clean --clean-stage fetch  # Clean from fetch stage
        """
    )
    parser.add_argument(
        "stage",
        choices=["fetch", "prompt", "analyze", "parse", "render", "render-index", "all", "clean"],
        help="Pipeline stage to run (or 'all' for full pipeline, 'clean' to remove cached data)"
    )
    parser.add_argument(
        "--date",
        default=None,
        help="Target date (YYYY-MM-DD), defaults to 10 years ago"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of articles (for testing)"
    )
    parser.add_argument(
        "--model",
        default="gpt-5.1",
        help="OpenAI model for analysis (default: gpt-5.1)"
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=15,
        help="Number of parallel workers for analysis (default: 15)"
    )
    parser.add_argument(
        "--clean-stage",
        choices=["fetch", "prompt", "analyze", "parse"],
        help="For clean: only clean this stage and downstream (default: all)"
    )
    parser.add_argument(
        "--article",
        help="For clean: only clean specific article by item_id"
    )

    args = parser.parse_args()

    # Determine target date
    if args.date:
        target_date = args.date
    else:
        today = date.today()
        target_date = today.replace(year=today.year - 10).isoformat()

    print(f"Target date: {target_date}\n")

    # Handle different commands
    if args.stage == "clean":
        stage_clean(target_date, args.clean_stage, args.article)
    elif args.stage == "render-index":
        render_stage = STAGES["render"]
        render_stage.render_index_only()
    elif args.stage == "all":
        run_pipeline(
            STAGE_ORDER,
            target_date,
            limit=args.limit,
            model=args.model,
            max_workers=args.workers,
        )
    else:
        run_pipeline(
            [args.stage],
            target_date,
            limit=args.limit,
            model=args.model,
            max_workers=args.workers,
        )

if __name__ == "__main__":
    main()
