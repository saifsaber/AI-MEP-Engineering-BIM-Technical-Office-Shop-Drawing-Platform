import { mkdir, readdir, rm, writeFile } from 'node:fs/promises'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { compileFromFile } from 'json-schema-to-typescript'

const here = dirname(fileURLToPath(import.meta.url))
const appRoot = resolve(here, '..')
const repoRoot = resolve(appRoot, '../..')
const schemaDir = join(repoRoot, 'schemas/contracts/v1')
const outputDir = join(appRoot, 'src/generated/contracts')

await rm(outputDir, { recursive: true, force: true })
await mkdir(outputDir, { recursive: true })

const files = (await readdir(schemaDir))
  .filter((name) => name.endsWith('.schema.json'))
  .sort()

const exports = []

for (const file of files) {
  const typeName = file.replace('.schema.json', '')
  const source = await compileFromFile(join(schemaDir, file), {
    bannerComment:
      '/* AUTO-GENERATED from schemas/contracts/v1. Do not hand-edit. Run npm run generate:contracts. */',
    style: {
      semi: false,
      singleQuote: true,
      trailingComma: 'all',
    },
  })
  await writeFile(join(outputDir, `${typeName}.ts`), source, 'utf8')
  exports.push(`export type { ${typeName} } from './${typeName}'`)
}

await writeFile(
  join(outputDir, 'index.ts'),
  `/* AUTO-GENERATED barrel. Do not hand-edit. */\n${exports.join('\n')}\n`,
  'utf8',
)

console.log(`generated ${files.length} TypeScript contract files from ${schemaDir}`)
