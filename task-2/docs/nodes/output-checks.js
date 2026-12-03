// Node: Output Checks (Code, run once for all items)
// Checks the agent's JSON reply. Failed checks increase retry_count and produce retry_feedback.
const base = $('Context Enrichment').first().json;
const builder = $('Agent Prompt Builder').first().json;
const raw = $input.first().json.output ?? $input.first().json.text ?? '';

const failures = [];
let parsed = {};
try {
  const cleaned = String(raw).replace(/```json|```/g, '').trim();
  parsed = JSON.parse(cleaned);
} catch (e) {
  failures.push('Reply was not valid JSON. Return only the JSON object.');
}

// Must match Team Directory names exactly (update if you change the sheet)
const allowedTeams = ['Payments backend', 'Catalog and search', 'Order fulfillment', 'Auth and accounts'];
const allowedIncidents = ['None', 'INC-101', 'INC-087', 'INC-112', 'INC-094', 'INC-076', 'INC-055'];

const primary = String(parsed.primary_team || '').trim();
if (!allowedTeams.includes(primary)) {
  failures.push(`primary_team must exactly match a Team Directory name. Got "${primary}".`);
}

const action = String(parsed.first_action || '').toLowerCase();
if (base.severity_hint === 'high' && /(just monitor|only monitor|no action)/.test(action)) {
  failures.push('severity is high, so the first action must not be just monitoring.');
}

const matched = String(parsed.matched_incident_id || 'None').trim();
if (!allowedIncidents.includes(matched)) {
  failures.push(`matched_incident_id must be "None" or a real incident ID from history. Got "${matched}".`);
}

const prev = Number(builder.retry_count || 0);
const retry_count = failures.length ? prev + 1 : prev;

return [
  {
    json: {
      ...base,
      ...parsed,
      primary_team: primary,
      agent_raw: raw,
      checks_passed: failures.length === 0,
      check_failures: failures,
      retry_count,
      retry_feedback: failures.map((f) => `- ${f}`).join('\n'),
    },
  },
];
