---
name: vfx-import
description: Parse an uploaded external VFX knowledge-base archive (image manifest plus index documents) into reviewable project VFX reference entries.
---

# VFX Library Import

Convert one uploaded external VFX knowledge base into structured project VFX reference entries. The archive follows the same paradigm as the built-in library: an index document (usually a README with a catalog table) plus image assets organized in folders.

## Input

- A manifest of every image inside the archive: relative path and size in bytes.
- The accompanying document texts (catalog READMEs, design-principle notes), when present.

## Method

1. Read the documents first. Catalog tables normally state, per asset: the suggested FX family tag, reusable visual properties, and elements to exclude.
2. Map every manifest image to exactly one entry. Use the exact manifest relative path in `file`; never reference a file that is absent from the manifest.
3. Derive fields per entry:
   - `name`: a short human-readable label (effect name, not the raw filename).
   - `description`: the reusable visual properties an artist may take from the image (behavior, silhouette, material, light, particles, scale, occlusion, environment interaction). Keep it self-contained.
   - `fx_family`: the suggested `{FX:type}` tag when the catalog defines one; otherwise an empty string.
   - `category`: the catalog group or asset folder name (for example core, teleport, atmosphere-motion, scale-composition, materialization); use `uncategorized` when unknown.
   - `exclude`: source-specific elements that must not transfer (identity, costume, location, UI, text, composition). Empty string when the catalog states none.
4. For images missing from the catalog, derive conservative values from the file name and folder, and say in the description that the entry is inferred.
5. Preserve catalog wording for source-specific terms; do not translate or normalize effect names.

## Output

- `entries`: one object per manifest image with `file`, `name`, `description`, `fx_family`, `category`, and `exclude`.

## Constraints

- Do not access files, execute commands, or call external services.
- Do not create, overwrite, or publish project resources directly; entries are proposals that a user reviews before they are written.
- Never invent files, duplicate manifest paths, or drop manifest images.
- Descriptions must not copy source narrative identity, characters, costumes, or locations; extract reusable visual properties only.
- Write names and descriptions in the project working language, keeping effect-family tags verbatim.
