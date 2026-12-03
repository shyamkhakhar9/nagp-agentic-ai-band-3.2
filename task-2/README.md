# Task 2 — Smart Incident Response Agent (n8n)

n8n agent-style workflow that tells ShopNow’s front desk **which team** should handle an incident and **what to do first**.

## What you need

- n8n (cloud or self-hosted)
- OpenAI / Azure / equivalent LLM credential with tool calling
- Google account + Google Sheets credential in n8n

## Repo files

| Path | Purpose |
|------|---------|
| `data/team_directory.csv` | Paste into Google Sheet tab **Team Directory** |
| `data/incident_history.csv` | Paste into Google Sheet tab **Incident History** |
| `docs/code-nodes.js` | Code for redact / enrich / checks / validation / final output |
| `docs/agent-prompt.md` | AI Agent system prompt |
| `docs/sample-inputs.json` | Demo inputs (checkout vs search vs login) |
| `docs/demo-checklist.md` | Short demo video script |
| `exports/` | Put your n8n workflow JSON export here |

## Run n8n locally

```bash
cd task-2
N8N_USER_FOLDER="$(pwd)/.n8n-home" N8N_HOST=localhost N8N_PORT=5678 N8N_PROTOCOL=http WEBHOOK_URL=http://localhost:5678/ GENERIC_TIMEZONE=Asia/Kolkata npx --yes n8n@latest start
```

Open http://localhost:5678 and create the owner account. Keep the terminal running while you build.

## Import the workflow (already done once)

The workflow is generated from `docs/nodes/` by:

```bash
cd task-2
node docs/build-workflow.mjs   # writes exports/shopnow-incident-routing.json
```

In n8n: **workflow menu → Import → From file** and choose `exports/shopnow-incident-routing.json`.
The workflow is saved as **ShopNow Incident Routing Agent** with 15 nodes.

Still to do after import:
- Set the **Google Sheets** credential on **Team Directory Tool** and **Incident History Tool**, and select your `ShopNow Support Data` document in each.
- Set the **OpenAI** credential on **OpenAI Chat Model**.
- Run with the **Execute workflow** button. The default input is the checkout-failure example.

## Build steps (n8n)

### 1. Google Sheet

1. Create a sheet named e.g. `ShopNow Support Data`.
2. Create two tabs with those exact names:
   - `Team Directory`
   - `Incident History`
3. Paste headers + rows from the CSVs in `data/`.

### 2. Workflow skeleton

Create a workflow named `ShopNow Incident Routing Agent` with this shape:

```text
Manual Trigger
  -> Set / form fields (error_summary, specific_error, users_affected, minutes_since_start)
  -> Code: Redact Sensitive Text
  -> Code: Context Enrichment
  -> AI Agent (+ OpenAI Chat Model)
        tools:
          - Google Sheets: Team Directory
          - Google Sheets: Incident History
  -> Code: Output Checks
  -> IF checks_passed
        true  -> Code: Decision Validation -> Code: Final Output
        false -> IF retry_count < 2
                   true  -> bump retry_count, send retry_feedback back to AI Agent
                   false -> set manual_routing_required=true -> Final Output
```

### 3. Manual Trigger / input fields

Collect:

- `error_summary` (required)
- `specific_error` (optional)
- `users_affected` (number)
- `minutes_since_start` (number)

Use a **Set** node after Manual Trigger if you are not using an n8n Form Trigger.

### 4. Code nodes

Copy the matching functions from `docs/code-nodes.js` into separate Code nodes:

1. Redact Sensitive Text → `redactSensitiveText` body  
2. Context Enrichment → `enrichContext` body  
3. Output Checks → `outputChecks` body  
4. Decision Validation → `decisionValidation` body  
5. Final Output → `finalOutput` body  

In each Code node, call the function and `return` its result (n8n needs a returned items array).

### 5. AI Agent

1. Add **AI Agent** node.
2. Attach an LLM chat model credential (OpenAI is fine).
3. Paste system prompt from `docs/agent-prompt.md`.
4. In the user/prompt field, pass the redacted + enriched fields, for example:

```text
Incident details:
- error_summary: {{$json.error_summary}}
- specific_error: {{$json.specific_error}}
- users_affected: {{$json.users_affected}}
- minutes_since_start: {{$json.minutes_since_start}}
- severity_hint: {{$json.severity_hint}}
- urgency: {{$json.urgency}}

Which team should handle this incident, and what should the front desk do first?
If this is a retry, fix these issues first:
{{$json.retry_feedback}}
```

5. Add **two Google Sheets tools** on the agent:
   - Tool name e.g. `team_directory` → read **Team Directory** tab  
   - Tool name e.g. `incident_history` → read **Incident History** tab  

Describe each tool clearly so the agent can tell them apart.

Tip: configure the agent to return structured fields (`primary_team`, `on_call_contact`, `escalation_channel`, `matched_incident_id`, `first_action`, `summary`) via an output parser / structured output if available in your n8n version. Otherwise parse JSON from the model in a Code node before Output Checks.

### 6. Bounded retry (max 2)

After Output Checks:

- If `checks_passed` is true → continue to Decision Validation + Final Output.
- If false and `retry_count < 2` → set `retry_count = retry_count + 1`, loop back to the AI Agent with `retry_feedback`.
- If false and `retry_count >= 2` → set `manual_routing_required = true` and go to Final Output.

### 7. Export

Workflow → **Download / Export** → save JSON under:

```text
task-2/exports/shopnow-incident-routing.json
```

## Success checks

- Workflow runs end-to-end
- Checkout-style input → Payments backend
- Search-empty input → Catalog and search
- Team/contact come from the sheet, not invented
- History tool used when symptoms look familiar; no invented incident IDs
- Sensitive values redacted before the agent
- Failed checks retry at most twice, then ask for manual routing

## Severity / urgency thresholds used

Defined in `docs/code-nodes.js` enrichment:

| Field | Rule |
|-------|------|
| severity high | users ≥ 100 **or** minutes ≥ 60 |
| severity medium | users ≥ 20 **or** minutes ≥ 20 |
| severity low | otherwise |
| urgency prolonged | minutes ≥ 60 |
| urgency ongoing | minutes ≥ 15 |
| urgency new | otherwise |
