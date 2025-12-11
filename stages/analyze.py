"""Analyze stage - runs LLM analysis on prompts."""

import json
from concurrent.futures import ThreadPoolExecutor, as_completed

from stages.base import PipelineStage
from models.article import Article
from utils.paths import get_data_dir

class AnalyzeStage(PipelineStage):
    """Stage 3: Run LLM analysis on all prompts.
    
    This stage sends prompts to an LLM (OpenAI) for analysis.
    Results are cached to disk to avoid re-analyzing.
    Supports parallel execution with configurable workers.
    """
    
    @property
    def name(self) -> str:
        return "analyze"
    
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the analysis stage.
        
        Args:
            target_date: Date in YYYY-MM-DD format
            model: OpenAI model to use (default: gpt-5.1)
            max_workers: Number of parallel workers (default: 5)
        """
        model = kwargs.get("model", "gpt-5.1")
        max_workers = kwargs.get("max_workers", 5)
        
        # Import here to avoid requiring openai for other stages
        from dotenv import load_dotenv
        from openai import OpenAI

        load_dotenv()
        client = OpenAI()
        data_dir = get_data_dir(target_date)

        # Collect articles to analyze
        to_analyze = []
        for article_dir in sorted(data_dir.iterdir()):
            if not article_dir.is_dir():
                continue

            prompt_file = article_dir / "prompt.md"
            response_file = article_dir / "response.md"

            if not prompt_file.exists() or response_file.exists():
                continue

            meta_file = article_dir / "meta.json"
            with open(meta_file) as f:
                article = Article.from_dict(json.load(f))

            to_analyze.append((article_dir, article, prompt_file.read_text()))

        if not to_analyze:
            print("No articles to analyze.")
            return

        print(f"Analyzing {len(to_analyze)} articles with {max_workers} workers...")

        def analyze_one(item):
            article_dir, article, prompt = item
            response_file = article_dir / "response.md"
            try:
                response = client.responses.create(
                    model=model,
                    input=prompt,
                    reasoning={"effort": "medium"},
                    text={"verbosity": "medium"},
                )
                result = response.output_text
                with open(response_file, 'w') as f:
                    f.write(result)
                return (article.item_id, article.title[:50], len(result), None)
            except Exception as e:
                return (article.item_id, article.title[:50], 0, str(e))

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(analyze_one, item): item for item in to_analyze}
            for future in as_completed(futures):
                item_id, title, chars, error = future.result()
                if error:
                    print(f"  {item_id}: {title}... Error: {error}")
                else:
                    print(f"  {item_id}: {title}... Done ({chars} chars)")

        print(f"\nAnalysis complete. Results in {data_dir}")
