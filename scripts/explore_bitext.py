from collections import Counter

from datasets import load_dataset

ds = load_dataset("bitext/Bitext-customer-support-llm-chatbot-training-dataset", split="train")
print(ds)

print("\nCategories:")
for cat, n in Counter(ds["category"]).most_common():
    print(f"  {cat:20} {n}")

print("\nThree examples per category:")
seen = Counter()
for row in ds:
    if seen[row["category"]] < 3:
        seen[row["category"]] += 1
        print(f"  [{row['category']} / {row['intent']}] {row['instruction']}")