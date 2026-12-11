---
blog_id: Hq7RtYp3MxVb9KcW
description: "How to process a CSV file that does not fit in memory"
author: "Jordan"
created_at: "2026-03-02"
updated_at: "2026-03-02"
---

# Reading Large CSV Files in Chunks

A CSV file of a few gigabytes is common in data work. This post shows how to read it in chunks.

## Why chunks

Loading everything at once runs out of memory.
