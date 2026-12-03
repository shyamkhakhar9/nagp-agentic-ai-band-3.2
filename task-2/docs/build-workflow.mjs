// Builds the importable n8n workflow JSON from docs/nodes/*.
// Run from task-2/:  node docs/build-workflow.mjs
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const read = (f) => fs.readFileSync(path.join(here, 'nodes', f), 'utf8').trim();

const codeNode = (id, name, file, position) => ({
  id,
  name,
  type: 'n8n-nodes-base.code',
  typeVersion: 2,
  position,
  parameters: { jsCode: read(file) },
});

const nodes = [
  {
    id: 'n01', name: 'Manual Trigger', type: 'n8n-nodes-base.manualTrigger', typeVersion: 1,
    position: [0, 300], parameters: {},
  },
  {
    id: 'n02', name: 'Incident Input', type: 'n8n-nodes-base.set', typeVersion: 3.4,
    position: [220, 300],
    parameters: {
      assignments: {
        assignments: [
          {
            id: 'f1', name: 'error_summary', type: 'string',
            value: 'Customers cannot complete checkout. Many reports in the last hour. Contact Jane at jane.doe@example.com or +1 555-018-2233 mentioned card ACCT-000011.',
          },
          { id: 'f2', name: 'specific_error', type: 'string', value: 'Something went wrong at payment' },
          { id: 'f3', name: 'users_affected', type: 'number', value: 250 },
          { id: 'f4', name: 'minutes_since_start', type: 'number', value: 70 },
        ],
      },
      options: {},
    },
  },
  codeNode('n03', 'Redact Sensitive Text', 'redact.js', [440, 300]),
  codeNode('n04', 'Context Enrichment', 'enrich.js', [660, 300]),
  codeNode('n05', 'Agent Prompt Builder', 'prompt-builder.js', [880, 300]),
  {
    id: 'n06', name: 'Incident Routing Agent', type: '@n8n/n8n-nodes-langchain.agent', typeVersion: 3,
    position: [1100, 300],
    parameters: {
      promptType: 'define',
      text: '={{ $json.prompt_text }}',
      options: { systemMessage: read('agent-system.txt') },
    },
  },
  {
    id: 'n07', name: 'OpenAI Chat Model', type: '@n8n/n8n-nodes-langchain.lmChatOpenAi', typeVersion: 1.2,
    position: [1100, 520],
    parameters: { model: { __rl: true, mode: 'list', value: 'gpt-4o-mini' }, options: { temperature: 0 } },
  },
  {
    id: 'n08', name: 'Team Directory Tool', type: 'n8n-nodes-base.googleSheetsTool', typeVersion: 4.7,
    position: [900, 520],
    parameters: {
      descriptionType: 'manual',
      toolDescription:
        'Looks up the Team Directory tab. Use it to find which team owns a problem, its on-call contact, and its escalation channel. Use this for ownership and contacts, not for past incidents.',
      operation: 'read',
      documentId: { __rl: true, mode: 'list', value: '' },
      sheetName: { __rl: true, mode: 'name', value: 'Team Directory' },
      options: {},
    },
  },
  {
    id: 'n09', name: 'Incident History Tool', type: 'n8n-nodes-base.googleSheetsTool', typeVersion: 4.7,
    position: [1300, 520],
    parameters: {
      descriptionType: 'manual',
      toolDescription:
        'Looks up the Incident History tab of past incidents. Use it when the reported symptoms may match something that happened before. It returns incident_id, symptoms, resolving team, root cause, and resolution. Not for finding owners or contacts.',
      operation: 'read',
      documentId: { __rl: true, mode: 'list', value: '' },
      sheetName: { __rl: true, mode: 'name', value: 'Incident History' },
      options: {},
    },
  },
  codeNode('n10', 'Output Checks', 'output-checks.js', [1320, 300]),
  {
    id: 'n11', name: 'Checks Passed?', type: 'n8n-nodes-base.if', typeVersion: 2, position: [1540, 300],
    parameters: {
      conditions: {
        options: { caseSensitive: true, leftValue: '', typeValidation: 'strict', version: 2 },
        conditions: [
          {
            id: 'c1', leftValue: '={{ $json.checks_passed }}', rightValue: '',
            operator: { type: 'boolean', operation: 'true', singleValue: true },
          },
        ],
        combinator: 'and',
      },
      options: {},
    },
  },
  {
    id: 'n12', name: 'Retry Available?', type: 'n8n-nodes-base.if', typeVersion: 2, position: [1540, 520],
    parameters: {
      conditions: {
        options: { caseSensitive: true, leftValue: '', typeValidation: 'strict', version: 2 },
        conditions: [
          {
            id: 'c2', leftValue: '={{ $json.retry_count }}', rightValue: 3,
            operator: { type: 'number', operation: 'lt' },
          },
        ],
        combinator: 'and',
      },
      options: {},
    },
  },
  codeNode('n13', 'Decision Validation', 'decision-validation.js', [1760, 200]),
  codeNode('n14', 'Final Output', 'final-output.js', [1980, 200]),
  codeNode('n15', 'Manual Routing Message', 'manual-routing.js', [1760, 620]),
];

// Connections: main = normal data flow; ai_languageModel / ai_tool = sub-node links into the agent.
const edges = [
  ['Manual Trigger', 'main', 0, 'Incident Input', 'main', 0],
  ['Incident Input', 'main', 0, 'Redact Sensitive Text', 'main', 0],
  ['Redact Sensitive Text', 'main', 0, 'Context Enrichment', 'main', 0],
  ['Context Enrichment', 'main', 0, 'Agent Prompt Builder', 'main', 0],
  ['Agent Prompt Builder', 'main', 0, 'Incident Routing Agent', 'main', 0],
  ['Incident Routing Agent', 'main', 0, 'Output Checks', 'main', 0],
  ['Output Checks', 'main', 0, 'Checks Passed?', 'main', 0],
  ['Checks Passed?', 'main', 0, 'Decision Validation', 'main', 0], // true
  ['Checks Passed?', 'main', 1, 'Retry Available?', 'main', 0], // false
  ['Decision Validation', 'main', 0, 'Final Output', 'main', 0],
  ['Retry Available?', 'main', 0, 'Agent Prompt Builder', 'main', 0], // retry loop
  ['Retry Available?', 'main', 1, 'Manual Routing Message', 'main', 0], // give up
  ['OpenAI Chat Model', 'ai_languageModel', 0, 'Incident Routing Agent', 'ai_languageModel', 0],
  ['Team Directory Tool', 'ai_tool', 0, 'Incident Routing Agent', 'ai_tool', 0],
  ['Incident History Tool', 'ai_tool', 0, 'Incident Routing Agent', 'ai_tool', 0],
];

const connections = {};
for (const [from, type, fromIdx, to, toType, toIdx] of edges) {
  connections[from] ??= {};
  connections[from][type] ??= [];
  const outputs = connections[from][type];
  outputs[fromIdx] ??= [];
  outputs[fromIdx].push({ node: to, type: toType, index: toIdx });
}

const workflow = {
  name: 'ShopNow Incident Routing Agent',
  nodes,
  connections,
  settings: { executionOrder: 'v1' },
  pinData: {},
};

const outPath = path.join(here, '..', 'exports', 'shopnow-incident-routing.json');
fs.writeFileSync(outPath, JSON.stringify(workflow, null, 2) + '\n');
console.log(`Wrote ${outPath} with ${nodes.length} nodes and ${edges.length} connections.`);
