import { Pool } from "pg";
import { getNeonServerConfig } from "./neon-env";

let poolInstance: Pool | null = null;

export function getPgPool(): Pool {
  if (poolInstance) return poolInstance;
  const { databaseUrl } = getNeonServerConfig();
  if (!databaseUrl) {
    throw new Error("DATABASE_URL is not configured");
  }

  const normalized = databaseUrl.replace(
    "sslmode=require",
    "sslmode=verify-full"
  );
  poolInstance = new Pool({
    connectionString: normalized,
    max: 5,
  });

  // Prevent scale-to-zero idle disconnects from crashing the Node server
  poolInstance.on("error", (err) => {
    console.error("Neon Postgres pool idle error:", err.message);
  });

  return poolInstance;
}
