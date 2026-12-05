"use client";

import { createAuthClient } from "@neon/auth";
import { BetterAuthReactAdapter } from "@neon/auth/react/adapters";

function resolveBaseUrl(): string {
  if (typeof window !== "undefined") {
    return `${window.location.origin}/api/neon-auth`;
  }
  return "http://127.0.0.1:3000/api/neon-auth";
}

export const neonAuthClient = createAuthClient(resolveBaseUrl(), {
  adapter: BetterAuthReactAdapter(),
});
