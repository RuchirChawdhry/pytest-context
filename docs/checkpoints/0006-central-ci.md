# Checkpoint 0006 — Central CI migration

Central workflow implementation: 58f5c56; contracts and documentation: c3b234d; support for project-declared pytest constraints: a416816. Consumer workflows pin a416816959d011d1ba2274dcd93d6402d2197f74. All five entrypoints are reusable calls, with the existing triggers and reporter matrices retained. Native scripts are unchanged. The latest merged pytest 9.2+ configuration takes precedence over the earlier pytest 8/9 matrix. Central and consumer CI verification pending.
