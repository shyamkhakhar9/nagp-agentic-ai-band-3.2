// Node: Decision Validation (Code, run once for all items)
// Simple rule-based check that the action and tone fit severity and urgency.
const d = $input.first().json;
const action = String(d.first_action || '').toLowerCase();
const summary = String(d.summary || '').toLowerCase();
const notes = [];

if (d.severity_hint === 'high' && /(monitor|wait)/.test(action)) {
  notes.push('High severity should be escalated now, not left to wait or monitor.');
}
if (d.severity_hint === 'low' && /(page|war room)/.test(action)) {
  notes.push('Low severity probably does not need paging on-call.');
}
if (d.urgency === 'prolonged' && /no rush/.test(summary)) {
  notes.push('A prolonged incident needs a time-sensitive tone, not "no rush".');
}
if (d.urgency === 'new' && /(ongoing for hours|for hours)/.test(summary)) {
  notes.push('A new incident should not claim a multi-hour outage.');
}

return [
  {
    json: {
      ...d,
      validation_ok: notes.length === 0,
      validation_notes: notes,
    },
  },
];
