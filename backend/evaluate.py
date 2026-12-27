"""CLI entry point: python evaluate.py <test_set.json> [collection_id]"""

import asyncio
import json
import sys
from pathlib import Path


async def main():
    if len(sys.argv) < 2:
        print("Usage: python evaluate.py <test_set.json> [collection_id]")
        sys.exit(1)

    test_set = sys.argv[1]
    collection_id = sys.argv[2] if len(sys.argv) > 2 else "default"

    from app.core.evaluation.runner import run_evaluation

    report = await run_evaluation(test_set, collection_id)
    result = report.to_dict()

    print(json.dumps(result, indent=2))

    out_dir = Path("docs/eval")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "latest.json"
    out_file.write_text(json.dumps(result, indent=2))
    print(f"\nResults saved to {out_file}")


if __name__ == "__main__":
    asyncio.run(main())
