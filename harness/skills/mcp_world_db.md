# Skill: Enterprise MCP World & Live DB State (Family D)
- **Triage Emails & Cutoff Dates FIRST:** Read all `.eml` files, `Rev.1`/`Rev.2`, `AMENDED`, and `SUPERSEDED` docs before taking action. Filter out HR/billing/social distractor threads; enforce the exact prompt cutoff date.
- **Lazy MCP Workflow:** Always use `mcp_find` -> `mcp_schema` -> `mcp_call`. Never guess tool names or argument schemas.
- **Live DB/App Mutations Are Graded (`db_diff.py`):** If the prompt asks to close a case/ticket, open or update a work package (OpenProject), send/reply to email (Mail), upload/organize files (Nextcloud), or update Wiki/ERP records, execute every required `mcp_call`.
- **Mandatory Read-Back Verification:** After EVERY mutating `mcp_call`, run a read-only `mcp_call` (get/list/search) to confirm the mutation persisted with the exact IDs, assignees, status, and body text.
- **Deliverable Hygiene:** Deliver only `.docx`/`.xlsx`/`.pdf`/`.csv`/`.md` (NEVER `.odt`/`.ods`/`.odp`). Verify spreadsheets have zero formula errors and documents match live DB values.
- **Evidence-Cited `final_message`:** Summarize every finding, blocker, calculation, deliverable path, and verified live MCP mutation ID/status with exact source citations.
