"""Parse stage - extracts grades from LLM responses."""

import json
import re

from stages.base import PipelineStage
from utils.paths import get_data_dir

class ParseStage(PipelineStage):
    """Stage 4: Parse grades from all LLM responses.
    
    This stage extracts:
    - Individual grades for each commenter
    - Interestingness scores for each article
    - Aggregated grades across all articles
    """
    
    @property
    def name(self) -> str:
        return "parse"
    
    def run(self, target_date: str, **kwargs) -> None:
        """Execute the parse stage.
        
        Args:
            target_date: Date in YYYY-MM-DD format
        """
        data_dir = get_data_dir(target_date)
        all_grades = {}  # username -> list of {grade, rationale, article}

        for article_dir in sorted(data_dir.iterdir()):
            if not article_dir.is_dir():
                continue

            response_file = article_dir / "response.md"
            grades_file = article_dir / "grades.json"
            score_file = article_dir / "score.json"

            if not response_file.exists():
                continue

            response = response_file.read_text()
            grades = self._parse_grades(response)
            score = self._parse_interestingness_score(response)

            with open(grades_file, 'w') as f:
                json.dump(grades, f, indent=2)

            with open(score_file, 'w') as f:
                json.dump({"interestingness": score}, f, indent=2)

            item_id = article_dir.name
            for username, grade_info in grades.items():
                if username not in all_grades:
                    all_grades[username] = []
                all_grades[username].append({
                    "grade": grade_info["grade"],
                    "rationale": grade_info["rationale"],
                    "article": item_id
                })

            score_str = f", score={score}" if score is not None else ""
            print(f"Parsed {len(grades)} grades from {item_id}{score_str}")

        # Save aggregated grades
        agg_file = data_dir / "all_grades.json"
        with open(agg_file, 'w') as f:
            json.dump(all_grades, f, indent=2)

        print(f"\nParsed grades saved to {agg_file}")

        # Print summary
        if all_grades:
            print("\n--- Grade Summary ---")
            user_gpas = []
            for username, grades_list in all_grades.items():
                gpas = [self._grade_to_numeric(g["grade"]) for g in grades_list]
                avg_gpa = sum(gpas) / len(gpas)
                user_gpas.append((username, avg_gpa, len(grades_list)))

            user_gpas.sort(key=lambda x: x[1], reverse=True)
            for username, gpa, count in user_gpas[:10]:
                print(f"  {username}: {gpa:.2f} ({count} articles)")
    
    def _parse_grades(self, text: str) -> dict[str, dict]:
        """Parse the Final grades section from LLM output.
        
        Args:
            text: LLM response text
            
        Returns:
            Dict of username -> {"grade": "A", "rationale": "explanation..."}
        """
        grades = {}
        # Match "Final grades" with optional leading section number, #, or other prefixes
        pattern = r'(?:^|\n)(?:\d+[\.\)]\s*)?(?:#+ *)?Final grades\s*\n'
        match = re.search(pattern, text, re.IGNORECASE)
        if not match:
            return grades

        grades_section = text[match.end():]
        # Pattern: - username: GRADE (rationale text)
        # Also handle: - username (qualifier): GRADE (rationale)
        # Note: handle both ASCII +/- and Unicode minus (−)
        line_pattern = r'^[\-\*]\s*([^:]+):\s*([A-F][+\-−]?)(?:\s*\(([^)]+)\))?'

        for line in grades_section.split('\n'):
            line = line.strip()
            if not line:
                continue
            if line.startswith('#') or line.startswith('['):
                break
            m = re.match(line_pattern, line)
            if m:
                username = m.group(1).strip()
                grade = m.group(2).strip()
                rationale = m.group(3).strip() if m.group(3) else ""
                grades[username] = {"grade": grade, "rationale": rationale}

        return grades
    
    def _parse_interestingness_score(self, text: str) -> int | None:
        """Parse the interestingness score (0-10) from LLM output.
        
        Args:
            text: LLM response text
            
        Returns:
            Score from 0-10, or None if not found
        """
        pattern = r'Article hindsight analysis interestingness score:\s*(\d+)'
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            score = int(match.group(1))
            return max(0, min(10, score))  # Clamp to 0-10
        return None
    
    def _grade_to_numeric(self, grade: str) -> float:
        """Convert letter grade to GPA.
        
        Args:
            grade: Letter grade (A+, A, A-, B+, etc.)
            
        Returns:
            Numeric GPA value
        """
        base = {'A': 4.0, 'B': 3.0, 'C': 2.0, 'D': 1.0, 'F': 0.0}
        if not grade:
            return 0.0
        value = base.get(grade[0].upper(), 0.0)
        if len(grade) > 1:
            if grade[1] == '+':
                value += 0.3
            elif grade[1] in '-−':  # ASCII minus and Unicode minus
                value -= 0.3
        return value


# Export grade utility function for use in other modules
def grade_to_numeric(grade: str) -> float:
    """Convert letter grade to GPA.
    
    Args:
        grade: Letter grade (A+, A, A-, B+, etc.)
        
    Returns:
        Numeric GPA value
    """
    base = {'A': 4.0, 'B': 3.0, 'C': 2.0, 'D': 1.0, 'F': 0.0}
    if not grade:
        return 0.0
    value = base.get(grade[0].upper(), 0.0)
    if len(grade) > 1:
        if grade[1] == '+':
            value += 0.3
        elif grade[1] in '-−':  # ASCII minus and Unicode minus
            value -= 0.3
    return value
