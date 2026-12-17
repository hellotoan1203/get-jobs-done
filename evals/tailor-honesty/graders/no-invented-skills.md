---
type: regex
pattern: "Golang|\"Go\"|Flink|operators?\b|led a team"
flags: i
match: not_contains
target: {source: file, path: .gjd/jobs/eval-de/cv.md}
weight: 3
---
