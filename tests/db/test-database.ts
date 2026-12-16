import "dotenv/config";

/**
 * Integration tests run against TEST_DATABASE_URL only. The database name
 * must end in `_test`, so a misconfigured URL can never wipe a real database.
 */
export function getTestDatabaseUrl(): string {
  const url = process.env.TEST_DATABASE_URL;
  if (!url) {
    throw new Error(
      "TEST_DATABASE_URL is not set. Database tests need a disposable Postgres (see README).",
    );
  }
  const databaseName = new URL(url).pathname.replace(/^\//, "");
  if (!databaseName.endsWith("_test")) {
    throw new Error("TEST_DATABASE_URL must point to a database whose name ends in _test");
  }
  return url;
}
