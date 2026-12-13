"""Chapter 7: search by meaning with embeddings, and compare with keyword
search."""

from workforce.knowledge import KeywordIndex, cosine
from workforce.llm import ChatModel
from workforce.shop import PASSAGES

question = "my jar showed up broken"
model = ChatModel()
vectors = model.embed([p.text for p in PASSAGES])
query = model.embed([question])[0]
ranked = sorted(
    zip(PASSAGES, vectors), key=lambda pv: -cosine(query, pv[1])
)

print("By meaning:")
for passage, vector in ranked[:3]:
    print(f"  {cosine(query, vector):.3f}  {passage.id}")
print("By keywords:")
for score, passage in KeywordIndex(PASSAGES).search(question):
    print(f"  {score:.3f}  {passage.id}")
