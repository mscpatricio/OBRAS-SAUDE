import "dotenv/config";
import { defineConfig } from "prisma/config";

// DIRECT_URL bypasses the Supabase pooler; migrations need a direct connection.
export default defineConfig({
  schema: "prisma/schema.prisma",
  migrations: {
    path: "prisma/migrations",
    seed: "tsx prisma/seed/index.ts",
  },
  datasource: {
    url: process.env.DIRECT_URL ?? process.env.DATABASE_URL ?? "",
  },
});
