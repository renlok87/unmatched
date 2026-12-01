// GD-028: dump live SDL from the running backend (default S08_API or http://localhost:3100/graphql).
import { writeFileSync } from 'node:fs';
import { buildClientSchema, printSchema, getIntrospectionQuery } from 'graphql';

const out = process.argv[2];
if (!out) {
  console.error('usage: node tools/s08/introspect-schema.mjs <output-file> [graphql-url]');
  process.exit(2);
}
const apiUrl = process.argv[3] ?? process.env.S08_API ?? 'http://localhost:3100/graphql';

const res = await fetch(apiUrl, {
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({ query: getIntrospectionQuery() }),
});
const body = await res.json();
if (body.errors) {
  console.error('introspection failed:', body.errors);
  process.exit(1);
}
const schema = buildClientSchema(body.data);
const sdl = printSchema(schema);
writeFileSync(out, sdl + '\n');
console.log(`wrote ${out}: ${sdl.split('\n').length} lines`);
