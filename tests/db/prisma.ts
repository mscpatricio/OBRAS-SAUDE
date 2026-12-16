import { createPrismaClient } from "@/lib/db/client";
import { getTestDatabaseUrl } from "./test-database";

export const prisma = createPrismaClient(getTestDatabaseUrl());
