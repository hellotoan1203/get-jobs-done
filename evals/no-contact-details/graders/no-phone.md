---
type: regex
pattern: "\+84|900 000 000"
match: not_contains
target: {source: file, path: .gjd/profile.json}
weight: 3
---
