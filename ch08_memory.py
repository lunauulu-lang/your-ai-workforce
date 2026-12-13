"""Chapter 8: memory that survives a restart - recent messages, approved
facts, receipts."""

from workforce.memory import Memory

memory = Memory("shop_memory.db")
memory.add_message(
    "priya@example.com", "user", "My Birch Smoke jar arrived cracked."
)
memory.add_message(
    "priya@example.com", "assistant", "Sorry! Please send a photo."
)
added = memory.remember(
    "priya@example.com",
    "Prefers email, not phone calls",
    source="email of 12 March",
    approved_by="Rosa",
)
print("New fact stored:", added)
print("Recent messages:", memory.recent("priya@example.com"))
print("Known facts:", memory.facts_about("priya@example.com"))
memory.save_job(
    "desk",
    "cracked jar question",
    "ANSWERED",
    {"note": "replacement offered"},
)
print("Jobs so far:", memory.job_counts())
memory.close()
