// Node: Manual Routing Message (Code, run once for all items)
// Reached only after the agent fails checks 3 times (1 attempt + 2 retries).
const d = $input.first().json;
const reasons = (d.check_failures || []).join('; ') || 'unknown';

return [
  {
    json: {
      final_message:
        'This incident needs manual routing by a person. The automated routing check failed after retries.\n' +
        `Reasons: ${reasons}`,
    },
  },
];
