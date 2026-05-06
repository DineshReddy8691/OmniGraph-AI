import sys; sys.path.insert(0,'.')
from backend.config import settings
print('Config OK, model:', settings.groq_model)
from backend.database.models import Base, Document, QueryLog
print('Models OK')
from backend.ml.cost_model import predict_cost
cost = predict_cost('What is machine learning?', num_docs_retrieved=5)
print('Cost prediction OK: $', round(cost, 8))
