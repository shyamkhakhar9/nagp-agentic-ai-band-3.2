// Node: Redact Sensitive Text (Code, run once for all items)
const d = $input.first().json;

const redact = (t) => {
  if (!t) return t;
  return String(t)
    // Email addresses
    .replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi, '[REDACTED_EMAIL]')
    // Phone numbers (optional +, digits with spaces, dashes, brackets)
    .replace(/\+?\d[\d\s\-()]{8,}\d/g, '[REDACTED_PHONE]')
    // Long token-like strings: 12+ chars that contain at least one digit (card numbers, access keys)
    .replace(/\b(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{12,}\b/g, '[REDACTED_TOKEN]');
};

return [
  {
    json: {
      ...d,
      error_summary: redact(d.error_summary),
      specific_error: redact(d.specific_error),
      redaction_applied: true,
    },
  },
];
