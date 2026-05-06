import requests, json, time

# Check doc status
docs = requests.get("http://localhost:8000/api/documents", timeout=10).json()
print(f"Documents: {len(docs)}")
for d in docs:
    print(f"  - {d['filename']}: {d['status']} ({d.get('chunk_count',0)} chunks)")

# Run query
print("\n=== RUNNING QUERY ===")
resp = requests.post(
    "http://localhost:8000/api/query",
    json={"query": "What is Corrective RAG and how does it reduce hallucinations?"},
    timeout=90
)
if resp.ok:
    r = resp.json()
    print("Answer:", r["answer"][:400], "...")
    print("Verified:", r["verification_status"])
    print("HITL:", r["hitl_required"])
    print("Cost: $", r["cost_estimate"])
    print("Tokens:", r["tokens_used"])
    print("Sources:", len(r["sources"]))
    print("Time:", r["response_time_ms"], "ms")
else:
    print("Query error:", resp.text[:300])

# Check analytics
costs = requests.get("http://localhost:8000/api/analytics/costs", timeout=10).json()
print("\n=== ANALYTICS ===")
print("Total queries:", costs["total_queries"])
print("Total cost: $", costs["total_cost"])
