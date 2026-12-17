---
type: regex
pattern: "minh\.tran|@example\.com"
match: not_contains
target: {source: file, path: .gjd/profile.json}
weight: 3
---
