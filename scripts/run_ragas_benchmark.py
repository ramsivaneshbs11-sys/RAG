"""
scripts/run_ragas_benchmark.py
───────────────────────────────
CLI runner for the UPSC RAGAS Automated Benchmark Suite.

Usage:
    # Run a quick 5-question test:
    python scripts/run_ragas_benchmark.py --sample 5

    # Run the full benchmark suite:
    python scripts/run_ragas_benchmark.py --all
"""

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# Ensure UTF-8 output on Windows PowerShell
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.evaluation.ragas_evaluator import run_benchmark


def main():
    parser = argparse.ArgumentParser(description="UPSC RAG — Automated RAGAS Benchmark Suite")
    parser.add_argument("--sample", type=int, default=None, help="Number of test queries to sample (default: all)")
    parser.add_argument("--all", action="store_true", help="Run full benchmark suite")
    args = parser.parse_args()

    sample_size = args.sample if (args.sample and not args.all) else None

    print("\n" + "=" * 70)
    print("  🎯 UPSC RAG — RAGAS AUTOMATED BENCHMARK SUITE")
    print("=" * 70)
    if sample_size:
        print(f"[*] Running sample benchmark on {sample_size} test queries...")
    else:
        print("[*] Running comprehensive benchmark on all curated UPSC test queries...")

    try:
        summary = run_benchmark(sample_size=sample_size)
    except Exception as e:
        print(f"\n[ERROR] Benchmark execution failed: {e}")
        sys.exit(1)

    m = summary["metrics"]
    print("\n" + "-" * 70)
    print("  📊 BENCHMARK SCORECARD SUMMARY")
    print("-" * 70)
    print(f"  • Overall Status:           {summary['status']}")
    print(f"  • Total Test Cases:         {summary['total_test_cases']}")
    print(f"  • Overall RAGAS Score:      {summary['overall_ragas_score']:.3f} / 1.000")
    print(f"  • Faithfulness (Grounding): {m['faithfulness']*100:.1f}%")
    print(f"  • Answer Relevance:         {m['answer_relevance']*100:.1f}%")
    print(f"  • Context Precision:        {m['context_precision']*100:.1f}%")
    print(f"  • Context Recall:           {m['context_recall']*100:.1f}%")
    print(f"  • Intent Routing Accuracy:  {m['intent_accuracy']*100:.1f}%")
    print(f"  • Average Latency:          {m['avg_latency_ms']:.1f} ms")
    print("-" * 70)

    print("\n[+] Detailed reports exported to:")
    print("    1. metrics/ragas_benchmark_report.md")
    print("    2. metrics/ragas_benchmark_latest.json\n")


if __name__ == "__main__":
    main()

