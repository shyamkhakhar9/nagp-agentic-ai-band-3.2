// Node: Context Enrichment (Code, run once for all items)
// Thresholds:
//   severity_hint: high if users >= 100 or minutes >= 60; medium if users >= 20 or minutes >= 20; else low
//   urgency: prolonged if minutes >= 60; ongoing if minutes >= 15; else new
const d = $input.first().json;
const users = Number(d.users_affected || 0);
const minutes = Number(d.minutes_since_start || 0);

let severity_hint = 'low';
if (users >= 100 || minutes >= 60) severity_hint = 'high';
else if (users >= 20 || minutes >= 20) severity_hint = 'medium';

let urgency = 'new';
if (minutes >= 60) urgency = 'prolonged';
else if (minutes >= 15) urgency = 'ongoing';

return [
  {
    json: {
      ...d,
      users_affected: users,
      minutes_since_start: minutes,
      severity_hint,
      urgency,
    },
  },
];
