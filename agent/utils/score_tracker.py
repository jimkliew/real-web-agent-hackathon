"""
Score Tracker - Records submission results to scores.json
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, List


class ScoreTracker:
    """Tracks and persists agent performance scores"""

    def __init__(self, scores_file: str = "scores.json"):
        """
        Initialize score tracker

        Args:
            scores_file: Path to JSON file storing scores
        """
        self.scores_file = Path(scores_file)
        self.scores_data = self._load_scores()

    def _load_scores(self) -> Dict:
        """Load existing scores from file"""
        if self.scores_file.exists():
            try:
                with open(self.scores_file, 'r') as f:
                    return json.load(f)
            except Exception:
                pass

        # Initialize empty structure
        return {
            "agent_name": "CustomReActAgent_V2",
            "target_score": 85.0,
            "sota_score": 41.0,
            "runs": []
        }

    def _save_scores(self):
        """Save scores to file"""
        with open(self.scores_file, 'w') as f:
            json.dump(self.scores_data, f, indent=2)

    def add_run(
        self,
        run_name: str,
        success_rate: float,
        successful_tasks: int,
        total_tasks: int,
        avg_time: float,
        notes: str = ""
    ):
        """
        Add a new run to the score history

        Args:
            run_name: Name of this run
            success_rate: Success rate as percentage (0-100)
            successful_tasks: Number of successful tasks
            total_tasks: Total number of tasks attempted
            avg_time: Average time per task in seconds
            notes: Optional notes about this run
        """
        run_data = {
            "timestamp": datetime.now().isoformat(),
            "run_name": run_name,
            "success_rate": success_rate,
            "successful_tasks": successful_tasks,
            "total_tasks": total_tasks,
            "avg_time": avg_time,
            "notes": notes
        }

        # Insert at beginning (most recent first)
        self.scores_data["runs"].insert(0, run_data)

        # Save to file
        self._save_scores()

    def get_latest_score(self) -> float:
        """Get the most recent success rate"""
        if self.scores_data["runs"]:
            return self.scores_data["runs"][0]["success_rate"]
        return 0.0

    def get_best_score(self) -> float:
        """Get the best success rate achieved"""
        if not self.scores_data["runs"]:
            return 0.0

        return max(run["success_rate"] for run in self.scores_data["runs"])

    def get_run_count(self) -> int:
        """Get total number of runs"""
        return len(self.scores_data["runs"])


def record_submission(results: Dict, run_name: str = "Baseline", notes: str = ""):
    """
    Helper function to record a submission result

    Args:
        results: Results dictionary from harness.run()
        run_name: Name for this run
        notes: Optional notes
    """
    tracker = ScoreTracker()

    # Calculate metrics
    total_tasks = len(results)
    successful_tasks = sum(1 for r in results.values() if r.get('cum_reward', 0) > 0)
    success_rate = (successful_tasks / total_tasks * 100) if total_tasks > 0 else 0

    # Calculate average time
    times = [r.get('elapsed_time', 0) for r in results.values()]
    avg_time = sum(times) / len(times) if times else 0

    # Record the run
    tracker.add_run(
        run_name=run_name,
        success_rate=success_rate,
        successful_tasks=successful_tasks,
        total_tasks=total_tasks,
        avg_time=avg_time,
        notes=notes
    )

    print(f"\n✅ Score recorded: {success_rate:.1f}% ({successful_tasks}/{total_tasks})")
    print(f"📊 View scores at: file://{os.path.abspath('scores.html')}")

    return success_rate
