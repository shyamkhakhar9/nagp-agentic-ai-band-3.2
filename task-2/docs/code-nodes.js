/**
 * Paste these snippets into n8n Code nodes.
 * They match Assignment Task 2 steps 2, 3, 5, and 6.
 */

// ---------------------------------------------------------------------------
// Node: Redact Sensitive Text (Step 2)
// Mode: Run Once for All Items
// ---------------------------------------------------------------------------
function redactSensitiveText() {
  const item = $input.first().json;

  const redact = (text) => {
    if (!text) return text;
    let out = String(text);
    // Emails
    out = out.replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, "[REDACTED_EMAIL]");
    // Phone-like numbers (optional +, spaces/dashes)
    out = out.replace(/(?:\+?\d[\d\s\-().]{8,}\d)/g, "[REDACTED_PHONE]");
    // Long number / token-like strings (card-ish or access keys), 12+ alnum/dash
    out = out.replace(/\b[A-Z0-9\-_]{12,}\b/gi, "[REDACTED_TOKEN]");
    return out;
  };

  return [
    {
      json: {
        ...item,
        error_summary: redact(item.error_summary),
        specific_error: redact(item.specific_error),
        redaction_applied: true,
      },
    },
  ];
}

// ---------------------------------------------------------------------------
// Node: Context Enrichment (Step 3)
// Mode: Run Once for All Items
// Thresholds (explain in demo if asked):
// - severity_hint: high if users_affected >= 100 OR minutes_since_start >= 60
//                  medium if users_affected >= 20 OR minutes_since_start >= 20
//                  else low
// - urgency: prolonged if minutes_since_start >= 60
//            ongoing if minutes_since_start >= 15
//            else new
// ---------------------------------------------------------------------------
function enrichContext() {
  const item = $input.first().json;
  const users = Number(item.users_affected || 0);
  const minutes = Number(item.minutes_since_start || 0);

  let severity_hint = "low";
  if (users >= 100 || minutes >= 60) severity_hint = "high";
  else if (users >= 20 || minutes >= 20) severity_hint = "medium";

  let urgency = "new";
  if (minutes >= 60) urgency = "prolonged";
  else if (minutes >= 15) urgency = "ongoing";

  return [
    {
      json: {
        ...item,
        severity_hint,
        urgency,
        users_affected: users,
        minutes_since_start: minutes,
      },
    },
  ];
}

// ---------------------------------------------------------------------------
// Node: Output Checks (Step 5)
// Expects agent output fields:
//   primary_team, severity, matched_incident_id, first_action, summary
// Also expects Team Directory / Incident History available via earlier nodes
// or hardcoded allowed lists below (update if you change the sheet).
// ---------------------------------------------------------------------------
function outputChecks() {
  const item = $input.first().json;

  const allowedTeams = [
    "Payments backend",
    "Catalog and search",
    "Order fulfillment",
    "Auth and accounts",
  ];
  const allowedIncidents = [
    "None",
    "INC-101",
    "INC-087",
    "INC-112",
    "INC-094",
    "INC-076",
    "INC-055",
  ];

  const primary_team = String(item.primary_team || "").trim();
  const severity = String(item.severity || item.severity_hint || "").trim().toLowerCase();
  const matched = String(item.matched_incident_id || "None").trim();
  const first_action = String(item.first_action || item.summary || "").toLowerCase();
  const severity_hint = String(item.severity_hint || "").toLowerCase();

  const failures = [];

  if (!allowedTeams.includes(primary_team)) {
    failures.push(
      `primary_team must be an exact Team Directory name. Got: "${primary_team}".`
    );
  }

  if (severity_hint === "high") {
    const downplay =
      first_action.includes("just monitor") ||
      first_action.includes("only monitor") ||
      first_action.includes("no action");
    if (downplay) {
      failures.push(
        'severity_hint is high, so first action must not be "just monitor" or equivalent.'
      );
    }
  }

  if (!allowedIncidents.includes(matched)) {
    failures.push(
      `matched_incident_id must be "None" or a real Incident History ID. Got: "${matched}".`
    );
  }

  const retry_count = Number(item.retry_count || 0);

  return [
    {
      json: {
        ...item,
        checks_passed: failures.length === 0,
        check_failures: failures,
        retry_count,
        retry_feedback:
          failures.length === 0
            ? ""
            : `Fix these issues and respond again:\n- ${failures.join("\n- ")}`,
      },
    },
  ];
}

// ---------------------------------------------------------------------------
// Node: Decision Validation (Step 6)
// Simple non-LLM validation of severity vs first action and urgency tone.
// ---------------------------------------------------------------------------
function decisionValidation() {
  const item = $input.first().json;
  const severity = String(item.severity_hint || item.severity || "").toLowerCase();
  const urgency = String(item.urgency || "").toLowerCase();
  const action = String(item.first_action || "").toLowerCase();
  const summary = String(item.summary || "").toLowerCase();
  const notes = [];

  if (severity === "high" && (action.includes("monitor") || action.includes("wait"))) {
    notes.push("High severity should escalate / page on-call, not wait/monitor.");
  }
  if (severity === "low" && (action.includes("page") || action.includes("war room"))) {
    notes.push("Low severity may not need war-room escalation.");
  }
  if (urgency === "prolonged" && summary.includes("no rush")) {
    notes.push("Prolonged urgency should sound time-sensitive.");
  }
  if (urgency === "new" && summary.includes("has been ongoing for hours")) {
    notes.push("New urgency tone should not claim a long outage.");
  }

  return [
    {
      json: {
        ...item,
        validation_ok: notes.length === 0,
        validation_notes: notes,
      },
    },
  ];
}

// ---------------------------------------------------------------------------
// Node: Final Output (Step 7)
// Builds a concise human-readable summary for front-desk agents.
// ---------------------------------------------------------------------------
function finalOutput() {
  const item = $input.first().json;

  if (item.manual_routing_required) {
    return [
      {
        json: {
          final_message:
            "This incident needs manual routing by a person. Automated checks failed after retries.\n" +
            `Reasons: ${(item.check_failures || []).join("; ") || "unknown"}`,
        },
      },
    ];
  }

  const lines = [
    `Primary team: ${item.primary_team}`,
    `On-call: ${item.on_call_contact || "See Team Directory"}`,
    `Escalation channel: ${item.escalation_channel || "See Team Directory"}`,
    `Severity hint: ${item.severity_hint} | Urgency: ${item.urgency}`,
    `Matched past incident: ${item.matched_incident_id || "None"}`,
    `First action for front desk: ${item.first_action}`,
    "",
    item.summary || "",
  ];

  return [
    {
      json: {
        ...item,
        final_message: lines.filter(Boolean).join("\n"),
      },
    },
  ];
}
