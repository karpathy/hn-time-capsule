"""Render stage - generates HTML output."""

import html
import json
from pathlib import Path

from stages.base import PipelineStage
from stages.parse import grade_to_numeric
from models.article import Article
from utils.paths import get_data_dir, get_output_dir, get_all_output_dates

class RenderStage(PipelineStage):
    """Stage 5: Render HTML summaries.
    
    This stage generates:
    - Individual date pages with article analyses
    - Main index page listing all dates
    - Hall of Fame page with aggregated user grades
    """
    
    @property
    def name(self) -> str:
        return "render"
    
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the render stage.
        
        Args:
            target_date: Date in YYYY-MM-DD format
            update_index: Whether to update the main index (default: True)
        """
        update_index = kwargs.get("update_index", True)
        self._render_date(target_date, update_index)
    
    def render_index_only(self) -> None:
        """Render only the index page and re-render all date pages for navigation."""
        self._render_index()
    
    def _render_date(self, target_date: str, update_index: bool = True) -> None:
        """Render HTML summary for a specific date."""
        data_dir = get_data_dir(target_date)
        output_dir = get_output_dir(target_date)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Load frontpage
        frontpage_file = data_dir / "frontpage.json"
        with open(frontpage_file) as f:
            articles = [Article.from_dict(a) for a in json.load(f)]

        # Collect all article data
        articles_data = []
        for article in articles:
            article_dir = data_dir / article.item_id

            # Load response if available
            response_file = article_dir / "response.md"
            response = response_file.read_text() if response_file.exists() else ""

            # Load prompt if available
            prompt_file = article_dir / "prompt.md"
            prompt = prompt_file.read_text() if prompt_file.exists() else ""

            # Load interestingness score if available
            score_file = article_dir / "score.json"
            score = None
            if score_file.exists():
                with open(score_file) as f:
                    score_data = json.load(f)
                    score = score_data.get("interestingness")

            # Load grades if available
            grades_file = article_dir / "grades.json"
            grades = {}
            if grades_file.exists():
                with open(grades_file) as f:
                    grades = json.load(f)

            articles_data.append({
                "article": article,
                "response": response,
                "prompt": prompt,
                "score": score,
                "grades": grades,
            })

        # Get all dates for navigation
        all_dates = get_all_output_dates()
        if target_date not in all_dates:
            all_dates = sorted(all_dates + [target_date])
        current_idx = all_dates.index(target_date)
        prev_date = all_dates[current_idx - 1] if current_idx > 0 else None
        next_date = all_dates[current_idx + 1] if current_idx < len(all_dates) - 1 else None

        # Build and save HTML
        html_content = self._build_date_html(target_date, articles_data, prev_date, next_date)
        output_file = output_dir / "index.html"
        with open(output_file, 'w') as f:
            f.write(html_content)

        print(f"Rendered HTML to {output_file}")

        if update_index:
            self._render_index()
    
    def _render_index(self) -> None:
        """Render the main index page and re-render all day pages."""
        output_base = get_output_dir()
        output_base.mkdir(parents=True, exist_ok=True)

        # Find all dates that have data
        data_base = Path("data")
        all_dates = []
        if data_base.exists():
            for d in data_base.iterdir():
                if d.is_dir() and (d / "frontpage.json").exists():
                    all_dates.append(d.name)
        all_dates = sorted(all_dates)

        if not all_dates:
            print("No dates to index.")
            return

        # Re-render all day pages to update prev/next navigation
        print(f"Re-rendering {len(all_dates)} day pages...")
        for d in all_dates:
            self._render_date(d, update_index=False)

        # Build and save index HTML
        index_html = self._build_index_html(all_dates)
        output_file = output_base / "index.html"
        with open(output_file, 'w') as f:
            f.write(index_html)

        print(f"Rendered index to {output_file} ({len(all_dates)} dates)")

        # Also render the Hall of Fame
        self._render_hall_of_fame()
    
    def _render_hall_of_fame(self) -> None:
        """Render the Hall of Fame page."""
        output_base = get_output_dir()
        data_base = Path("data")

        # Collect all grades from all dates
        all_user_grades = {}

        if not data_base.exists():
            print("No data directory found.")
            return

        for date_dir in sorted(data_base.iterdir()):
            if not date_dir.is_dir():
                continue

            frontpage_file = date_dir / "frontpage.json"
            all_grades_file = date_dir / "all_grades.json"

            if not all_grades_file.exists():
                continue

            # Load frontpage for article titles
            article_info = {}
            if frontpage_file.exists():
                with open(frontpage_file) as f:
                    for article in json.load(f):
                        article_info[article["item_id"]] = {
                            "title": article["title"],
                            "hn_url": article["hn_url"]
                        }

            # Load grades
            with open(all_grades_file) as f:
                grades_data = json.load(f)

            target_date = date_dir.name
            for username, grade_list in grades_data.items():
                if username not in all_user_grades:
                    all_user_grades[username] = []

                for g in grade_list:
                    article_id = g["article"]
                    info = article_info.get(article_id, {})
                    all_user_grades[username].append({
                        "grade": g["grade"],
                        "rationale": g.get("rationale", ""),
                        "article_id": article_id,
                        "date": target_date,
                        "article_title": info.get("title", f"Article {article_id}"),
                        "hn_url": info.get("hn_url", f"https://news.ycombinator.com/item?id={article_id}")
                    })

        if not all_user_grades:
            print("No grades found to render.")
            return

        # Build and save Hall of Fame HTML
        hall_html = self._build_hall_of_fame_html(all_user_grades)
        output_file = output_base / "hall-of-fame.html"
        with open(output_file, 'w') as f:
            f.write(hall_html)

        print(f"Rendered Hall of Fame to {output_file}")
    
    def _build_date_html(self, target_date: str, articles_data: list, prev_date: str | None, next_date: str | None) -> str:
        """Build HTML for a date page."""
        html_parts = [f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>HN Time Capsule - {target_date}</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
               margin: 0; padding: 0; line-height: 1.6; height: 100vh; overflow: hidden; }}
        .container {{ display: flex; height: 100vh; }}

        /* Sidebar */
        .sidebar {{ width: 350px; min-width: 350px; background: #f5f5f5; border-right: 1px solid #ddd;
                   overflow-y: auto; padding: 15px; }}
        .sidebar h1 {{ color: #ff6600; font-size: 1.3em; margin: 0 0 5px 0; }}
        .sidebar h1 a {{ color: #ff6600; text-decoration: none; }}
        .sidebar h1 a:hover {{ text-decoration: underline; }}
        .sidebar h2 {{ font-size: 0.95em; color: #666; margin: 0 0 8px 0; font-weight: normal; }}
        .nav {{ display: flex; gap: 10px; margin-bottom: 15px; font-size: 0.85em; }}
        .nav a {{ color: #0066cc; text-decoration: none; }}
        .nav a:hover {{ text-decoration: underline; }}
        .nav .disabled {{ color: #ccc; }}
        .article-item {{ padding: 10px; margin-bottom: 8px; background: #fff; border-radius: 6px;
                        cursor: pointer; border: 2px solid transparent; transition: all 0.15s;
                        display: flex; align-items: flex-start; gap: 10px; }}
        .article-item:hover {{ border-color: #ff6600; }}
        .article-item.selected {{ border-color: #ff6600; background: #fff5f0; }}
        .article-item .score-box {{ width: 36px; height: 36px; border-radius: 6px; display: flex;
                                   align-items: center; justify-content: center; font-weight: bold;
                                   font-size: 0.85em; flex-shrink: 0; }}
        .article-item .score-box.score-10 {{ background: #c2410c; color: white; }}
        .article-item .score-box.score-9 {{ background: #ea580c; color: white; }}
        .article-item .score-box.score-8 {{ background: #f97316; color: white; }}
        .article-item .score-box.score-7 {{ background: #fb923c; color: #333; }}
        .article-item .score-box.score-6 {{ background: #fdba74; color: #333; }}
        .article-item .score-box.score-5 {{ background: #fed7aa; color: #333; }}
        .article-item .score-box.score-4 {{ background: #e5e7eb; color: #666; }}
        .article-item .score-box.score-3 {{ background: #d1d5db; color: #666; }}
        .article-item .score-box.score-2 {{ background: #9ca3af; color: white; }}
        .article-item .score-box.score-1 {{ background: #6b7280; color: white; }}
        .article-item .score-box.score-0 {{ background: #4b5563; color: white; }}
        .article-item .score-box.score-none {{ background: #eee; color: #999; font-size: 0.7em; }}
        .article-item .content {{ flex: 1; min-width: 0; }}
        .article-item .title {{ font-size: 0.9em; font-weight: 500; margin-bottom: 4px; color: #333; }}
        .article-item .meta {{ font-size: 0.75em; color: #888; }}
        .score {{ display: inline-block; padding: 2px 6px; border-radius: 10px; font-weight: bold;
                 font-size: 0.7em; margin-left: 6px; vertical-align: middle; }}
        .score.score-10 {{ background: #c2410c; color: white; }}
        .score.score-9 {{ background: #ea580c; color: white; }}
        .score.score-8 {{ background: #f97316; color: white; }}
        .score.score-7 {{ background: #fb923c; color: #333; }}
        .score.score-6 {{ background: #fdba74; color: #333; }}
        .score.score-5 {{ background: #fed7aa; color: #333; }}
        .score.score-4 {{ background: #e5e7eb; color: #666; }}
        .score.score-3 {{ background: #d1d5db; color: #666; }}
        .score.score-2 {{ background: #9ca3af; color: white; }}
        .score.score-1 {{ background: #6b7280; color: white; }}
        .score.score-0 {{ background: #4b5563; color: white; }}

        /* Main content */
        .main {{ flex: 1; overflow-y: auto; padding: 30px 40px; background: #fff; }}
        .main-inner {{ max-width: 800px; }}
        .main h1 {{ margin-top: 0; font-size: 1.5em; color: #333; }}
        .main .article-meta {{ color: #666; font-size: 0.9em; margin-bottom: 20px; padding-bottom: 15px;
                              border-bottom: 1px solid #eee; }}
        .main .article-meta a {{ color: #0066cc; }}
        .analysis {{ font-size: 0.95em; line-height: 1.5; }}
        .grades-section {{ background: #f9f9f9; padding: 15px; border-radius: 6px; margin-top: 20px; }}
        .grade {{ display: inline-block; padding: 2px 8px; margin: 2px; border-radius: 3px; font-size: 0.8em; }}
        .grade-a {{ background: #c6efce; color: #006100; }}
        .grade-b {{ background: #ffeb9c; color: #9c5700; }}
        .grade-c {{ background: #ffc7ce; color: #9c0006; }}
        .grade-d, .grade-f {{ background: #f4cccc; color: #990000; }}
        .prompt-section {{ margin-top: 20px; }}
        .prompt-section summary {{ cursor: pointer; color: #0066cc; font-size: 0.9em; }}
        .prompt-content {{ white-space: pre-wrap; font-size: 0.85em; background: #f5f5f5;
                          padding: 15px; border-radius: 4px; margin-top: 10px; max-height: 400px; overflow-y: auto; }}
        .placeholder {{ color: #999; text-align: center; margin-top: 100px; }}

        /* Markdown content styling */
        .analysis h1, .analysis h2, .analysis h3 {{ margin-top: 1.2em; margin-bottom: 0.4em; color: #333; }}
        .analysis h1 {{ font-size: 1.3em; border-bottom: 1px solid #eee; padding-bottom: 0.3em; }}
        .analysis h2 {{ font-size: 1.15em; }}
        .analysis h3 {{ font-size: 1.05em; }}
        .analysis p {{ margin: 0.6em 0; }}
        .analysis ul, .analysis ol {{ margin: 0.6em 0; padding-left: 1.5em; }}
        .analysis li {{ margin: 0.25em 0; }}
        .analysis strong {{ color: #333; }}
        .analysis blockquote {{ border-left: 3px solid #ff6600; margin: 0.8em 0; padding-left: 1em; color: #555; }}
        .analysis code {{ background: #f5f5f5; padding: 0.15em 0.4em; border-radius: 3px; font-size: 0.9em; }}
        .analysis pre {{ background: #f5f5f5; padding: 0.8em; border-radius: 4px; overflow-x: auto; margin: 0.6em 0; }}
        .analysis pre code {{ background: none; padding: 0; }}
        .analysis hr {{ border: none; border-top: 1px solid #eee; margin: 1em 0; }}
    </style>
    <script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>
</head>
<body>
    <div class="container">
        <div class="sidebar">
            <h1><a href="../index.html">HN Time Capsule</a></h1>
            <h2>{target_date} (10 years ago)</h2>
            <div class="nav">
                {f'<a href="../{prev_date}/index.html">&larr; {prev_date}</a>' if prev_date else '<span class="disabled">&larr; prev</span>'}
                <span>|</span>
                {f'<a href="../{next_date}/index.html">{next_date} &rarr;</a>' if next_date else '<span class="disabled">next &rarr;</span>'}
            </div>
"""]

        # Sidebar items
        for i, data in enumerate(articles_data):
            article = data["article"]
            score = data["score"]
            if score is not None:
                score_class = f"score-{score}"
                score_box = f'<div class="score-box {score_class}">{score}</div>'
            else:
                score_box = '<div class="score-box score-none">--</div>'

            selected = "selected" if i == 0 else ""
            html_parts.append(f"""
            <div class="article-item {selected}" id="article-{article.item_id}" onclick="selectArticle({i})">
                {score_box}
                <div class="content">
                    <div class="title">{article.rank}. {html.escape(article.title)}</div>
                    <div class="meta">{article.points} pts &middot; {article.comment_count} comments</div>
                </div>
            </div>""")

        html_parts.append("""
        </div>
        <div class="main">
            <div class="main-inner" id="main-content">
                <div class="placeholder">Select an article from the sidebar</div>
            </div>
        </div>
    </div>

    <script>
    // Configure marked for tighter output
    marked.setOptions({ breaks: false, gfm: true });

    // Preprocess markdown to remove excessive whitespace
    function cleanMarkdown(md) {
        return md
            .replace(/  +$/gm, '')
            .replace(/\\n\\n\\n+/g, '\\n\\n');
    }

    const articles = [""")

        # JavaScript data
        for i, data in enumerate(articles_data):
            article = data["article"]
            response = data["response"]
            prompt = data["prompt"]
            grades = data["grades"]
            score = data["score"]

            # Build grades HTML
            grade_html = ""
            if grades:
                def get_grade(item):
                    val = item[1]
                    if isinstance(val, dict):
                        return val.get("grade", "")
                    return val
                sorted_grades = sorted(grades.items(), key=lambda x: -grade_to_numeric(get_grade(x)))
                for username, grade_info in sorted_grades[:20]:
                    grade = get_grade((username, grade_info))
                    if not grade:
                        continue
                    grade_class = f"grade-{grade[0].lower()}"
                    grade_html += f'<span class="grade {grade_class}">{html.escape(username)}: {grade}</span> '

            # Escape for JS
            title_js = json.dumps(article.title)
            url_js = json.dumps(article.url)
            hn_url_js = json.dumps(article.hn_url)
            response_js = json.dumps(html.escape(response))
            prompt_js = json.dumps(html.escape(prompt))
            grade_html_js = json.dumps(grade_html)

            html_parts.append(f"""
        {{
            id: "{article.item_id}",
            title: {title_js},
            url: {url_js},
            hn_url: {hn_url_js},
            points: {article.points},
            comments: {article.comment_count},
            score: {json.dumps(score)},
            response: {response_js},
            prompt: {prompt_js},
            grades: {grade_html_js}
        }},""")

        html_parts.append("""
    ];

    function selectArticle(idx, updateHash = true) {
        // Update sidebar selection
        document.querySelectorAll('.article-item').forEach((el, i) => {
            el.classList.toggle('selected', i === idx);
        });

        const a = articles[idx];
        const scoreHtml = a.score !== null ?
            `<span class="score score-${a.score}">${a.score}/10</span>` : '';

        document.getElementById('main-content').innerHTML = `
            <h1>${a.title}${scoreHtml}</h1>
            <div class="article-meta">
                ${a.points} points &middot; ${a.comments} comments &middot;
                <a href="${a.url}" target="_blank">Original Article</a> &middot;
                <a href="${a.hn_url}" target="_blank">HN Discussion</a>
            </div>
            ${a.grades ? `<div class="grades-section"><strong>Grades:</strong> ${a.grades}</div>` : ''}
            <div class="analysis">${a.response ? marked.parse(cleanMarkdown(a.response)) : '<em>No analysis available</em>'}</div>
            ${a.prompt ? `<details class="prompt-section"><summary>View LLM prompt</summary><div class="prompt-content">${a.prompt}</div></details>` : ''}
        `;

        // Update URL hash without scrolling
        if (updateHash) {
            history.replaceState(null, '', '#article-' + a.id);
        }
    }

    function selectArticleById(id) {
        const idx = articles.findIndex(a => a.id === id);
        if (idx >= 0) {
            selectArticle(idx, false);
            // Scroll sidebar item into view
            document.getElementById('article-' + id)?.scrollIntoView({block: 'nearest'});
        }
    }

    // Handle initial load and hash changes
    function handleHash() {
        const hash = window.location.hash;
        if (hash.startsWith('#article-')) {
            const id = hash.substring(9);  // Remove '#article-'
            selectArticleById(id);
            return true;
        }
        return false;
    }

    // On load: check for hash, otherwise select first
    if (!handleHash() && articles.length > 0) {
        selectArticle(0);
    }

    // Handle hash changes (e.g., back/forward navigation)
    window.addEventListener('hashchange', handleHash);
    </script>
</body>
</html>""")

        return "\n".join(html_parts)
    
    def _build_index_html(self, all_dates: list[str]) -> str:
        """Build HTML for the main index page."""
        html_content = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>HN Time Capsule</title>
    <style>
        * { box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
               max-width: 800px; margin: 0 auto; padding: 40px 20px; line-height: 1.6; }
        h1 { color: #ff6600; }
        .intro { color: #666; margin-bottom: 30px; }
        .hall-of-fame-link { display: inline-block; margin-bottom: 30px; padding: 12px 24px;
                            background: linear-gradient(135deg, #fbbf24, #f59e0b); color: white;
                            text-decoration: none; border-radius: 8px; font-weight: 600;
                            transition: transform 0.15s, box-shadow 0.15s; }
        .hall-of-fame-link:hover { box-shadow: 0 4px 12px rgba(251, 191, 36, 0.4); }
        h2 { color: #333; margin-top: 40px; margin-bottom: 20px; font-size: 1.2em; }
        .date-list { list-style: none; padding: 0; }
        .date-list li { margin-bottom: 10px; }
        .date-list a { display: block; padding: 15px 20px; background: #f5f5f5; border-radius: 6px;
                      text-decoration: none; color: #333; transition: all 0.15s; }
        .date-list a:hover { background: #ff6600; color: white; }
        .date-list .date { font-weight: 500; }
        .date-list .desc { font-size: 0.85em; color: #888; margin-top: 3px; }
        .date-list a:hover .desc { color: rgba(255,255,255,0.8); }
    </style>
</head>
<body>
    <h1>HN Time Capsule</h1>
    <p class="intro">
        LLMs revisit Hacker News frontpages from 10 years ago (December 2015), with the benefit of hindsight.
        Each day's articles and comments are analyzed by ChatGPT 5.1 (with thinking + browser tool) to compare what was said to what actually happened and users are graded on how prescient they were in retrospect. 30 articles per front page and 31 of them => 930 GPT 5.1 Thinking calls led to total cost of ~$60.
    </p>
    <h2>Browse by User</h2>
    <a href="hall-of-fame.html" class="hall-of-fame-link">Hall of Fame</a>
    <h2>Browse by Date</h2>
    <ul class="date-list">
"""

        for d in reversed(all_dates):  # Most recent first
            html_content += f"""        <li>
            <a href="{d}/index.html">
                <div class="date">{d}</div>
                <div class="desc">10 years ago today</div>
            </a>
        </li>
"""

        html_content += """    </ul>
</body>
</html>"""

        return html_content
    
    def _build_hall_of_fame_html(self, all_user_grades: dict) -> str:
        """Build HTML for the Hall of Fame page."""
        # Calculate stats for each user
        user_stats = []
        all_gpas = []
        for username, grades in all_user_grades.items():
            gpas = [grade_to_numeric(g["grade"]) for g in grades]
            all_gpas.extend(gpas)
            avg_gpa = sum(gpas) / len(gpas)
            user_stats.append({
                "username": username,
                "avg_gpa": avg_gpa,
                "num_grades": len(grades),
                "grades": grades
            })

        # Filter to users with at least 3 grades
        user_stats = [u for u in user_stats if u["num_grades"] >= 3]

        # Bayesian weighted rating
        global_mean = sum(all_gpas) / len(all_gpas) if all_gpas else 3.0
        m = 3  # Prior weight

        for u in user_stats:
            v = u["num_grades"]
            R = u["avg_gpa"]
            u["weighted_gpa"] = (v * R + m * global_mean) / (v + m)

        # Sort by weighted GPA
        user_stats.sort(key=lambda x: -x["weighted_gpa"])

        def grade_color(grade: str) -> str:
            colors = {
                'A+': '#15803d', 'A': '#22c55e', 'A-': '#4ade80', 'A−': '#4ade80',
                'B+': '#1d4ed8', 'B': '#3b82f6', 'B-': '#60a5fa', 'B−': '#60a5fa',
                'C+': '#d97706', 'C': '#f59e0b', 'C-': '#fbbf24', 'C−': '#fbbf24',
                'D+': '#ea580c', 'D': '#f97316', 'D-': '#fb923c', 'D−': '#fb923c',
                'F': '#ef4444',
            }
            return colors.get(grade, '#6b7280')

        page_html = """<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>Hall of Fame - HN Time Capsule</title>
    <style>
        *{box-sizing:border-box}
        body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;max-width:1000px;margin:0 auto;padding:40px 20px;line-height:1.6}
        h1{color:#ff6600}
        .i{color:#666;margin-bottom:30px}
        .b{margin-bottom:20px}
        .b a{color:#ff6600;text-decoration:none}
        .b a:hover{text-decoration:underline}
        .uc{background:#f9fafb;border-radius:8px;padding:20px;margin-bottom:20px;border:1px solid #e5e7eb}
        .uh{display:flex;align-items:center;gap:15px;margin-bottom:15px}
        .un{font-size:1.25em;font-weight:600}
        .un a{color:#333;text-decoration:none}
        .un a:hover{color:#ff6600}
        .us{color:#666;font-size:0.9em}
        .ag{background:#ff6600;color:white;padding:4px 10px;border-radius:4px;font-weight:600;font-size:0.9em}
        .gl{display:flex;flex-direction:column;gap:10px}
        .gi{display:flex;align-items:flex-start;gap:12px;padding:10px;background:white;border-radius:6px;border:1px solid #e5e7eb}
        .gb{min-width:36px;height:36px;display:flex;align-items:center;justify-content:center;border-radius:6px;color:white;font-weight:700;font-size:0.85em}
        .gc{flex:1}
        .ga{font-weight:500;margin-bottom:4px}
        .ga a{color:#333;text-decoration:none}
        .ga a:hover{color:#ff6600}
        .gr{color:#666;font-size:0.9em;font-style:italic}
        .gm{font-size:0.8em;color:#999;margin-top:4px}
        .gm a{color:#ff6600;text-decoration:none}
        .gm a:hover{text-decoration:underline}
        .rk{font-size:1.5em;font-weight:700;color:#d1d5db;min-width:40px}
        .rk.g{color:#fbbf24}
        .rk.s{color:#9ca3af}
        .rk.z{color:#d97706}
    </style>
</head>
<body>
    <div class="b"><a href="index.html">&larr; Back to dates</a></div>
    <h1>Hall of Fame</h1>
    <p class="i">
        The most prescient Hacker News commenters, ranked by their average grade across all analyzed threads.
        Grades are assigned by an LLM evaluating how well each comment predicted the future with 10 years of hindsight.
    </p>
"""

        for i, user in enumerate(user_stats):
            rank = i + 1
            rank_class = ""
            if rank == 1:
                rank_class = "g"
            elif rank == 2:
                rank_class = "s"
            elif rank == 3:
                rank_class = "z"

            gpa = user["weighted_gpa"]
            if gpa >= 3.85:
                gpa_letter = "A"
            elif gpa >= 3.5:
                gpa_letter = "A-"
            elif gpa >= 3.15:
                gpa_letter = "B+"
            elif gpa >= 2.85:
                gpa_letter = "B"
            elif gpa >= 2.5:
                gpa_letter = "B-"
            elif gpa >= 2.15:
                gpa_letter = "C+"
            elif gpa >= 1.85:
                gpa_letter = "C"
            elif gpa >= 1.5:
                gpa_letter = "C-"
            elif gpa >= 1.15:
                gpa_letter = "D+"
            elif gpa >= 0.85:
                gpa_letter = "D"
            else:
                gpa_letter = "F"

            hn_user_url = f"https://news.ycombinator.com/user?id={html.escape(user['username'])}"

            page_html += f"""<div class="uc"><div class="uh"><div class="rk {rank_class}">#{rank}</div><div class="un"><a href="{hn_user_url}" target="_blank">{html.escape(user['username'])}</a></div><div class="ag">{gpa_letter} ({gpa:.2f})</div><div class="us">{user['num_grades']} grade{"s" if user['num_grades'] > 1 else ""}</div></div><div class="gl">"""

            sorted_grades = sorted(user["grades"], key=lambda g: -grade_to_numeric(g["grade"]))

            for g in sorted_grades:
                color = grade_color(g["grade"])
                rationale_part = f'<div class="gr">"{html.escape(g["rationale"])}"</div>' if g["rationale"] else ""
                analysis_url = f"{g['date']}/index.html#article-{g['article_id']}"

                page_html += f"""<div class="gi"><div class="gb" style="background:{color}">{g['grade']}</div><div class="gc"><div class="ga"><a href="{analysis_url}">{html.escape(g['article_title'])}</a></div>{rationale_part}<div class="gm"><a href="{analysis_url}">View</a> &middot; <a href="{g['hn_url']}" target="_blank">HN</a> &middot; {g['date']}</div></div></div>"""

            page_html += """</div></div>
"""

        page_html += """</body>
</html>"""

        return page_html
