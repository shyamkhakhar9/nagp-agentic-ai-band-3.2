// Node: Final Output (Code, run once for all items)
// Plain-language summary for the front desk. No raw JSON.
const d = $input.first().json;

const lines = [
  `Route to: ${d.primary_team}`,
  `On-call: ${d.on_call_contact || 'see Team Directory'}`,
  `Escalation channel: ${d.escalation_channel || 'see Team Directory'}`,
  `Severity: ${d.severity_hint} | Urgency: ${d.urgency}`,
  `Past incident: ${d.matched_incident_id || 'None'}`,
  `First action for the front desk: ${d.first_action || ''}`,
  '',
  d.summary || '',
];

if (d.validation_ok === false && (d.validation_notes || []).length) {
  lines.push('', `Review note: ${d.validation_notes.join(' ')}`);
}

return [{ json: { final_message: lines.join('\n') } }];
