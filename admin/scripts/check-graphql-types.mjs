/**
 * Repeatable GraphQL DTO alignment & zero-`any` checker for the Admin panel (ROAD-04).
 *
 * Parses every `@ObjectType` / `@InputType` class in `backend/src/admin/dto/admin.dto.ts`
 * and verifies that `admin/src/types/graphql.ts` declares the matching interface with
 * every backend `@Field` property. Also checks that non-test `.ts`/`.tsx` files under
 * `admin/src/` contain zero `\bany\b` occurrences.
 *
 * Usage: `npm run typecheck:graphql` (inside `admin/`)
 */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const adminRoot = path.resolve(__dirname, '..');
const repoRoot = path.resolve(adminRoot, '..');

const BACKEND_DTO_PATH = path.join(repoRoot, 'backend', 'src', 'admin', 'dto', 'admin.dto.ts');
const ADMIN_TYPES_PATH = path.join(adminRoot, 'src', 'types', 'graphql.ts');
const ADMIN_SRC_DIR = path.join(adminRoot, 'src');

/**
 * Extracts `export class <Name>` DTO blocks and their `@Field`-annotated property names
 * from a NestJS GraphQL DTO TypeScript file.
 */
function parseBackendDtos(source) {
  const dtos = new Map();
  const lines = source.split(/\r?\n/);
  let currentClass = null;
  let braceDepth = 0;
  let pendingField = false;

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!currentClass) {
      const clsMatch = /^export\s+class\s+([A-Za-z0-9_]+)\b/.exec(line);
      if (clsMatch) {
        currentClass = clsMatch[1];
        dtos.set(currentClass, new Set());
        braceDepth = (line.match(/\{/g) || []).length - (line.match(/\}/g) || []).length;
        pendingField = false;
      }
      continue;
    }

    if (line.startsWith('@Field')) {
      pendingField = true;
    } else if (pendingField && !line.startsWith('@') && !line.startsWith('//') && line.length > 0) {
      const propMatch = /^([A-Za-z0-9_]+)[!?]?\s*:/.exec(line);
      if (propMatch) {
        dtos.get(currentClass).add(propMatch[1]);
        pendingField = false;
      }
    }

    braceDepth += (line.match(/\{/g) || []).length - (line.match(/\}/g) || []).length;
    if (braceDepth <= 0) {
      currentClass = null;
      braceDepth = 0;
      pendingField = false;
    }
  }
  return dtos;
}

/**
 * Extracts `export interface <Name>` blocks and their declared property names
 * from `admin/src/types/graphql.ts`.
 */
function parseAdminInterfaces(source) {
  const interfaces = new Map();
  const lines = source.split(/\r?\n/);
  let current = null;
  let braceDepth = 0;

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!current) {
      const ifaceMatch = /^export\s+interface\s+([A-Za-z0-9_]+)\b/.exec(line);
      if (ifaceMatch) {
        current = ifaceMatch[1];
        interfaces.set(current, new Set());
        braceDepth = (line.match(/\{/g) || []).length - (line.match(/\}/g) || []).length;
      }
      continue;
    }

    if (braceDepth === 1 && !line.startsWith('//') && !line.startsWith('/*') && !line.startsWith('*')) {
      const propMatch = /^([A-Za-z0-9_]+)\??\s*:/.exec(line);
      if (propMatch) {
        interfaces.get(current).add(propMatch[1]);
      }
    }

    braceDepth += (line.match(/\{/g) || []).length - (line.match(/\}/g) || []).length;
    if (braceDepth <= 0) {
      current = null;
      braceDepth = 0;
    }
  }
  return interfaces;
}

function collectNonTestTsFiles(dir, out = []) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      collectNonTestTsFiles(full, out);
    } else if (
      entry.isFile() &&
      /\.(ts|tsx)$/.test(entry.name) &&
      !/\.(test|spec)\.(ts|tsx)$/.test(entry.name)
    ) {
      out.push(full);
    }
  }
  return out;
}

function main() {
  const errors = [];

  if (!fs.existsSync(BACKEND_DTO_PATH)) {
    console.error(`Missing backend DTO file: ${BACKEND_DTO_PATH}`);
    process.exit(1);
  }
  if (!fs.existsSync(ADMIN_TYPES_PATH)) {
    console.error(`Missing admin GraphQL types file: ${ADMIN_TYPES_PATH}`);
    process.exit(1);
  }

  const backendDtos = parseBackendDtos(fs.readFileSync(BACKEND_DTO_PATH, 'utf8'));
  const adminInterfaces = parseAdminInterfaces(fs.readFileSync(ADMIN_TYPES_PATH, 'utf8'));

  let checkedFields = 0;
  for (const [dtoName, fields] of backendDtos.entries()) {
    const adminFields = adminInterfaces.get(dtoName);
    if (!adminFields) {
      errors.push(`Missing interface in admin/src/types/graphql.ts for backend DTO: ${dtoName}`);
      continue;
    }
    for (const field of fields) {
      checkedFields++;
      if (!adminFields.has(field)) {
        errors.push(`Missing field ${dtoName}.${field} in admin/src/types/graphql.ts`);
      }
    }
  }

  const anyHits = [];
  for (const file of collectNonTestTsFiles(ADMIN_SRC_DIR)) {
    const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);
    lines.forEach((line, idx) => {
      if (/\bany\b/.test(line)) {
        anyHits.push(`${path.relative(repoRoot, file).replace(/\\/g, '/')}:${idx + 1}: ${line.trim()}`);
      }
    });
  }

  if (errors.length > 0) {
    console.error('GraphQL DTO sync check FAILED:');
    for (const err of errors) console.error(`  - ${err}`);
    process.exit(1);
  }

  if (anyHits.length > 0) {
    console.error(`Non-test \`any\` check FAILED (${anyHits.length} occurrences in admin/src):`);
    for (const hit of anyHits) console.error(`  - ${hit}`);
    process.exit(1);
  }

  console.log(
    `[typecheck:graphql] OK — ${backendDtos.size} backend DTOs (${checkedFields} fields) verified against admin/src/types/graphql.ts; 0 non-test \`any\` hits in admin/src/.`,
  );
}

main();
