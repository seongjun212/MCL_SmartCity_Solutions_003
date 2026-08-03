import { readFileSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';

const root = resolve(import.meta.dirname, '..');
const isType = (v, t) => t === 'null' ? v === null : t === 'integer' ? Number.isInteger(v) : t === 'array' ? Array.isArray(v) : t === 'object' ? v !== null && typeof v === 'object' && !Array.isArray(v) : typeof v === t;
function validate(schema, value, path = '$') {
  const errors = [];
  if (schema.const !== undefined && value !== schema.const) errors.push(`${path}: const`);
  if (schema.enum && !schema.enum.some(x => x === value)) errors.push(`${path}: enum`);
  if (schema.type) { const types = Array.isArray(schema.type) ? schema.type : [schema.type]; if (!types.some(t => isType(value, t))) return [`${path}: type`]; }
  if (typeof value === 'string') { if (schema.minLength && value.length < schema.minLength) errors.push(`${path}: minLength`); if (schema.format === 'date-time' && Number.isNaN(Date.parse(value))) errors.push(`${path}: date-time`); }
  if (typeof value === 'number') { if (schema.minimum !== undefined && value < schema.minimum) errors.push(`${path}: minimum`); if (schema.maximum !== undefined && value > schema.maximum) errors.push(`${path}: maximum`); }
  if (Array.isArray(value)) { if (schema.minItems && value.length < schema.minItems) errors.push(`${path}: minItems`); if (schema.items) value.forEach((v, i) => errors.push(...validate(schema.items, v, `${path}[${i}]`))); }
  if (isType(value, 'object')) { for (const key of schema.required || []) if (!(key in value)) errors.push(`${path}.${key}: required`); for (const [key, val] of Object.entries(value)) { if (schema.properties?.[key]) errors.push(...validate(schema.properties[key], val, `${path}.${key}`)); else if (schema.additionalProperties === false) errors.push(`${path}.${key}: additional`); else if (typeof schema.additionalProperties === 'object') errors.push(...validate(schema.additionalProperties, val, `${path}.${key}`)); } }
  return errors;
}
let total = 0, failures = 0;
for (const file of readdirSync(join(root, 'fixtures')).filter(x => x.endsWith('.json'))) {
  const fixture = JSON.parse(readFileSync(join(root, 'fixtures', file), 'utf8'));
  const schema = JSON.parse(readFileSync(join(root, 'schemas', fixture.schema), 'utf8'));
  for (const test of fixture.cases) { total++; const errors = validate(schema, test.data); const pass = test.valid ? errors.length === 0 : errors.length > 0; if (!pass) { failures++; console.error(`FAIL ${file}/${test.name}: ${errors.join(', ') || 'invalid fixture accepted'}`); } else console.log(`PASS ${file}/${test.name}`); }
}
for (const file of ['openapi.yaml', 'asyncapi.yaml']) { const text = readFileSync(join(root, 'schemas', file), 'utf8'); if (!text.includes('info:') || !text.includes('version:')) { failures++; console.error(`FAIL ${file}: metadata`); } else { total++; console.log(`PASS ${file}/metadata`); } }
console.log(`${total - failures}/${total} checks passed`);
process.exitCode = failures ? 1 : 0;
