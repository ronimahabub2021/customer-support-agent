import csv
import os
import statistics
import time
from datetime import datetime

from dotenv import load_dotenv
from google import genai

# =====================================
# 1. CONFIGURATION
# =====================================

load_dotenv()

API_KEY = os.getenv("GEMINI_API_KEY")

MODELS = [
    model.strip()
    for model in os.getenv("GEMINI_MODELS", "gemini-2.5-flash,gemini-2.5-pro").split(
        ","
    )
    if model.strip()
]

RUNS = int(os.getenv("BENCHMARK_RUNS", "3"))

PROMPT = """
You are an ecommerce customer support assistant.

A customer asks:
"আমি একটি পণ্য অর্ডার করতে চাই।
আপনাদের ডেলিভারি চার্জ কত এবং
কত দিনে পণ্য পৌঁছাবে?"

Reply politely in Bengali.
Keep your answer short and helpful.
"""

if not API_KEY:
    raise ValueError("GEMINI_API_KEY missing in .env")

client = genai.Client(api_key=API_KEY)


# =====================================
# 2. BENCHMARK FUNCTION
# =====================================


def benchmark_model(model_name):

    print(f"\nTesting: {model_name}")

    execution_times = []
    results = []
    errors = []

    total_input_tokens = 0
    total_output_tokens = 0

    for run in range(1, RUNS + 1):
        print(f"Run {run}/{RUNS}...", end=" ")

        start_time = time.perf_counter()

        try:
            response = client.models.generate_content(model=model_name, contents=PROMPT)

            elapsed = time.perf_counter() - start_time

            execution_times.append(elapsed)

            output = response.text or ""
            results.append(output)

            usage = response.usage_metadata

            input_tokens = (
                (getattr(usage, "prompt_token_count", 0) or 0) if usage else 0
            )

            output_tokens = (
                (getattr(usage, "candidates_token_count", 0) or 0) if usage else 0
            )

            total_input_tokens += input_tokens
            total_output_tokens += output_tokens

            print(f"Success - {elapsed:.2f}s")

        except Exception as error:
            elapsed = time.perf_counter() - start_time

            errors.append(str(error))

            print(f"Failed - {error}")

    # =================================
    # 3. CALCULATE RESULTS
    # =================================

    if not execution_times:
        return {
            "model": model_name,
            "status": "FAILED",
            "avg_time": None,
            "min_time": None,
            "max_time": None,
            "median_time": None,
            "success_rate": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "error": " | ".join(errors),
        }

    return {
        "model": model_name,
        "status": "SUCCESS",
        "avg_time": round(statistics.mean(execution_times), 3),
        "min_time": round(min(execution_times), 3),
        "max_time": round(max(execution_times), 3),
        "median_time": round(statistics.median(execution_times), 3),
        "success_rate": round(len(execution_times) / RUNS * 100, 2),
        "input_tokens": total_input_tokens,
        "output_tokens": total_output_tokens,
        "error": " | ".join(errors),
    }


# =====================================
# 4. TEST ALL MODELS
# =====================================


def main():

    print("=" * 60)
    print("GEMINI MULTI-MODEL BENCHMARK")
    print("=" * 60)

    print("Models:", MODELS)
    print("Runs per model:", RUNS)

    all_results = []

    for model in MODELS:
        result = benchmark_model(model)

        all_results.append(result)

    # =================================
    # 5. DISPLAY RESULTS
    # =================================

    successful = [result for result in all_results if result["status"] == "SUCCESS"]

    successful.sort(key=lambda x: x["avg_time"])

    print("\n" + "=" * 60)
    print("BENCHMARK RESULTS")
    print("=" * 60)

    for result in successful:
        print(f"\nModel: {result['model']}")
        print(f"Average: {result['avg_time']} seconds")
        print(f"Median: {result['median_time']} seconds")
        print(f"Fastest: {result['min_time']} seconds")
        print(f"Slowest: {result['max_time']} seconds")
        print(f"Success rate: {result['success_rate']}%")
        print(f"Input tokens: {result['input_tokens']}")
        print(f"Output tokens: {result['output_tokens']}")

    # =================================
    # 6. SAVE CSV REPORT
    # =================================

    filename = f"gemini_benchmark_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    fields = [
        "model",
        "status",
        "avg_time",
        "min_time",
        "max_time",
        "median_time",
        "success_rate",
        "input_tokens",
        "output_tokens",
        "error",
    ]

    with open(filename, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields)

        writer.writeheader()
        writer.writerows(all_results)

    print("\nCSV Report saved:", filename)

    if successful:
        print("\nFASTEST MODEL:")
        print(successful[0]["model"])
        print("Average response time:", successful[0]["avg_time"], "seconds")
    else:
        print("\nNo model completed successfully.")

    client.close()


if __name__ == "__main__":
    main()
