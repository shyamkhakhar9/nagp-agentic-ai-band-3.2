// Node: Agent Prompt Builder (Code, run once for all items)
// Runs before the agent on the first pass and on every retry.
// On retry, the failed-check reasons are added so the agent can fix them.
const d = $input.first().json;
const retry_count = Number(d.retry_count || 0);

const feedback = d.retry_feedback
  ? `\n\nYour previous answer failed these checks. Fix them and respond again:\n${d.retry_feedback}`
  : '';

const prompt_text = `Incident details:
- error_summary: ${d.error_summary}
- specific_error: ${d.specific_error || 'none reported'}
- users_affected: ${d.users_affected}
- minutes_since_start: ${d.minutes_since_start}
- severity_hint: ${d.severity_hint}
- urgency: ${d.urgency}

Which team should handle this incident, and what should the front desk do first? Return JSON only.${feedback}`;

return [{ json: { ...d, retry_count, prompt_text } }];
