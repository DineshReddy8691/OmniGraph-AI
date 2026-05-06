import requests, sys

# Upload test doc
with open(r"C:\Temp\test_rag.md", "rb") as f:
    resp = requests.post(
        "http://localhost:8000/api/documents/upload",
        files={"file": ("test_rag.md", f, "text/markdown")},
        timeout=30
    )
print("Upload status:", resp.status_code)
if resp.ok:
    data = resp.json()
    print("Doc ID:", data.get("document_id"))
    print("Status:", data.get("status"))
else:
    print("Error:", resp.text[:300])
