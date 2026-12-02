# Eval dataset format

Each problem is a JSON file with:

```json
{
  "id": "max_subarray",
  "platform": "leetcode",
  "problem": { ...Problem model fields... },
  "reference_solution": { "code": "...", "language": "python" },
  "mutants": [
    { "name": "off_by_one", "code": "...", "language": "python" }
  ]
}
```

Add 15–25 files here. Seed problems ship with the repo.