import { getTestDatabaseUrl } from "./test-database";

// Helpers in src/lib/db use the shared client, which reads DATABASE_URL.
process.env.DATABASE_URL = getTestDatabaseUrl();
