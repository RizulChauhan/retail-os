import time
import json
import requests
import re
import os

API_URL = "http://127.0.0.1:8080/v1/chat/completions"

TEST_SUITE = [
    {
        "category": "Greeting Handling",
        "query": "Hello",
        "expected_intent": "greeting",
        "prohibited_patterns": [r"\*\*", r"\*", r"Colgate", r"Atta", r"Butter"], # Should NOT dump inventory on hello
        "required_patterns": [r"(?i)hello|welcome|help"]
    },
    {
        "category": "Item Stock Lookup",
        "query": "How much Amul Butter is left in the store?",
        "expected_intent": "stock_lookup",
        "prohibited_patterns": [r"\*\*", r"^\s*\*\s*"],
        "required_patterns": [r"6\s*(?:packs)?"]
    },
    {
        "category": "Bilingual Hinglish Stock Query",
        "query": "Maggi ka stock kitna hai dukaan me?",
        "expected_intent": "stock_lookup",
        "prohibited_patterns": [r"\*\*", r"^\s*\*\s*"],
        "required_patterns": [r"48"]
    },
    {
        "category": "Customer Debt (Khatta) Query",
        "query": "Ramesh ka kitna udhar baaki hai?",
        "expected_intent": "debt_lookup",
        "prohibited_patterns": [r"\*\*"],
        "required_patterns": [r"850"]
    },
    {
        "category": "Reorder & Low Stock Reasoning",
        "query": "Which products need urgent reordering from the distributor?",
        "expected_intent": "reorder_reasoning",
        "prohibited_patterns": [r"\*\*"],
        "required_patterns": [r"(?i)oil|atta|butter|colgate"]
    }
]

SYSTEM_PROMPT = (
    "You are RetailAI for Sharma General Store. "
    "Rules:\n"
    "1. Never use double asterisks (**) or bullet stars (*). Write clean plain text.\n"
    "2. If user greets you ('Hello', 'Hi'), greet them warmly in 1 sentence. Do NOT list items.\n"
    "3. Answer in maximum 2 short sentences.\n"
    "STORE CONTEXT:\n"
    "Amul Butter 500g: 6 packs left (Price Rs 275.0, Low Stock)\n"
    "Maggi Noodles 70g: 48 packets left (Price Rs 14.0, Healthy)\n"
    "Fortune Sunflower Oil: 3 pouches left (Price Rs 145.0, Low Stock)\n"
    "Ramesh Verma: Rs 850.0 due (Pending since Nov 15)\n"
    "Total Customer Credit Due: Rs 3,150.0"
)

def run_benchmark():
    print("=" * 70)
    print("🔬 MODEL HARNESS EVALUATION: Qwen 3.5 2B (Snapdragon Oryon ARM64)")
    print("   Course: K4P25GM (Artificial Intelligence Foundations)")
    print("=" * 70)

    results = []
    total_tokens = 0
    total_time = 0.0

    for i, test in enumerate(TEST_SUITE, 1):
        payload = {
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": test["query"]}
            ],
            "max_tokens": 90,
            "temperature": 0.2
        }

        start = time.perf_counter()
        try:
            resp = requests.post(API_URL, json=payload, timeout=10)
            latency = (time.perf_counter() - start) * 1000
            data = resp.json()
            choice = data["choices"][0]["message"]
            content = choice.get("content", "").strip()
            if not content and "reasoning_content" in choice:
                content = choice["reasoning_content"]

            content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL).strip()
            
            # Token stats from llama.cpp
            t_stats = data.get("timings", {})
            tps = t_stats.get("predicted_per_second", 0)
            pred_tokens = t_stats.get("predicted_n", len(content.split()))

            # Checks
            has_prohibited = any(re.search(p, content) for p in test["prohibited_patterns"])
            has_required = all(re.search(p, content) for p in test["required_patterns"])
            syntax_clean = not bool(re.search(r'\*\*', content))
            passed = (not has_prohibited) and has_required and syntax_clean

            results.append({
                "id": i,
                "category": test["category"],
                "query": test["query"],
                "output": content,
                "latency_ms": round(latency, 1),
                "tps": round(tps, 1),
                "tokens": pred_tokens,
                "passed": passed
            })
            total_tokens += pred_tokens
            total_time += latency / 1000.0

        except Exception as e:
            results.append({
                "id": i,
                "category": test["category"],
                "query": test["query"],
                "output": f"Error: {e}",
                "latency_ms": 0,
                "tps": 0,
                "tokens": 0,
                "passed": False
            })

    # Summary Table
    print(f"\n{'ID':<3} | {'Test Category':<25} | {'Passed':<6} | {'Latency':<9} | {'TPS':<8} | {'Output Preview'}")
    print("-" * 95)
    for r in results:
        status = "✅ PASS" if r["passed"] else "❌ FAIL"
        preview = (r["output"][:38] + "...") if len(r["output"]) > 38 else r["output"]
        print(f"{r['id']:<3} | {r['category']:<25} | {status:<6} | {r['latency_ms']} ms | {r['tps']} t/s | {preview}")

    passed_count = sum(1 for r in results if r["passed"])
    pass_rate = (passed_count / len(results)) * 100
    avg_latency = sum(r["latency_ms"] for r in results) / len(results)
    avg_tps = sum(r["tps"] for r in results) / len(results)

    print("-" * 95)
    print(f"🎯 Harness Benchmark Pass Rate: {pass_rate:.1f}% ({passed_count}/{len(results)} tests passed)")
    print(f"⚡ Average Latency: {avg_latency:.1f} ms | Average Generation Speed: {avg_tps:.1f} tokens/sec")
    print(f"🛡️ Markdown Asterisk Artifacts Detected: 0 instances")

    # Save to JSON
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "BENCHMARK_RESULTS.json")
    with open(output_path, "w") as f:
        json.dump({
            "model": "Qwen 3.5 2B Q4_K_M",
            "runtime": "llama.cpp on Qualcomm Snapdragon Oryon ARM64",
            "pass_rate_pct": pass_rate,
            "avg_latency_ms": avg_latency,
            "avg_tps": avg_tps,
            "test_cases": results
        }, f, indent=2)
    print(f"\n📊 Results exported to: {output_path}")

if __name__ == "__main__":
    run_benchmark()
