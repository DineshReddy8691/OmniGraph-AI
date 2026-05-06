import sys, requests
with open(r"C:\Temp\test_rag.md", "rb") as f:
    resp = requests.post(
        "http://localhost:8000/api/documents/upload",
        files={"file": ("test_rag.md", f, "text/markdown")}
    )
print("Status:", resp.status_code)
print("Text:", resp.text[:500])
