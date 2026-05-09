"""Usage: python -m sample --script path/to/script.json"""

import argparse
from dotenv import load_dotenv
from sample.pipeline import run_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Video Generator")
    parser.add_argument("--script", required=True, help="Path to script JSON")
    parser.add_argument("--output", default="output", help="Output directory")
    args = parser.parse_args()

    load_dotenv()
    result = run_pipeline(args.script, args.output)
    print(f"Video: {result.video_path} ({result.duration_seconds:.1f}s)")


if __name__ == "__main__":
    main()
