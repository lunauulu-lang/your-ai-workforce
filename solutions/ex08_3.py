"""Exercise 8.3: forget a customer."""
from workforce.memory import Memory

memory = Memory("shop_memory.db")
removed = memory.forget("priya@example.com")
print("Facts removed:", removed)
print("Recent:", memory.recent("priya@example.com"))
print("Facts:", memory.facts_about("priya@example.com"))
memory.close()
