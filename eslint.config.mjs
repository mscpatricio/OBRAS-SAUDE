import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
      ],
      "no-console": ["error", { allow: ["warn", "error"] }],
    },
  },
  {
    // Roadmap rule 6 / spec section 9: clinical data only through the
    // context-aware helpers in src/lib/db. Type-only imports are fine.
    files: ["src/**/*.{ts,tsx}"],
    ignores: ["src/lib/db/**"],
    rules: {
      "no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "cn",
              message: "O shadcn gera esse import por engano; use cn de @/lib/utils.",
            },
          ],
          patterns: [
            {
              group: ["@/lib/db/client", "**/lib/db/client", "@/generated/prisma/*", "**/generated/prisma/*", "@prisma/client", "@prisma/adapter-pg"],
              allowTypeImports: true,
              message: "Use os helpers de src/lib/db (com ctx e AuditLog); o Prisma direto é proibido fora de src/lib/db.",
            },
          ],
        },
      ],
    },
  },
  globalIgnores([
    "node_modules/**",
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
    "src/generated/**",
    "playwright-report/**",
    "test-results/**",
  ]),
]);
