export const FRONTEND_CONFIG = {
  appName: process.env.NEXT_PUBLIC_APP_NAME || "Echo",
  apiBaseUrl:
    process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api/v1",
  demoCatalogUrl:
    process.env.NEXT_PUBLIC_DEMO_CATALOG_URL || "http://localhost:8080",
} as const;
