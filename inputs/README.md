# What goes in this folder

| File | Where it comes from |
|---|---|
| `HW2-KidsTube-Documentation.pdf` (or .md/.txt) | Canvas. Engineering doc + privacy policy. |
| any source files you exported from the KidsTube VM (optional) | `backend/routes/*.js`, `backend/models/*.js` |
| `linddun_trees/` | Official LINDDUN threat trees from linddun.org (PDF or text, one file per category is ideal) |
| `my_dfd.yaml` | Your L1 DFD from Part 1, in the format of `examples/example_dfd.yaml` |
| `my_threats.csv` | Your manual threat table from Part 2, in the format of `examples/example_manual_threats.csv` |

Secrets (test passwords, six-digit codes, VM hostnames/usernames, bcrypt hashes, connection strings)
are redacted automatically before anything is sent to an LLM. Check with `python -m tm redact <file>`.
Do NOT add API keys (files named like `apikey.txt` are skipped, but keep them elsewhere), the VM credentials, `.env` files, or database dumps containing real-looking user records.
