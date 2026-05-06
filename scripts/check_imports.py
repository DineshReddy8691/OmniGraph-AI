import sys; sys.path.insert(0,'.')
try:
    from groq import AsyncGroq
    client = AsyncGroq(api_key="test")
    print("AsyncGroq OK")
except Exception as e:
    print("AsyncGroq error:", e)

try:
    from langchain_groq import ChatGroq
    print("ChatGroq OK")
except Exception as e:
    print("ChatGroq error:", e)

try:
    import langgraph
    print("langgraph OK:", langgraph.__version__)
except Exception as e:
    print("langgraph error:", e)
