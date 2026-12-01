import "@testing-library/jest-dom/vitest";
import { vi } from "vitest";

// Mock Next.js App Router navigation hooks
vi.mock("next/navigation", () => ({
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    prefetch: vi.fn(),
    back: vi.fn(),
  }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));

// Global fetch mock to prevent unhandled rejected promises in tests
global.fetch = vi.fn().mockImplementation(() =>
  Promise.resolve({
    status: 401,
    ok: false,
    headers: new Headers({ "content-type": "application/json" }),
    json: () => Promise.resolve({ detail: "Mock unauthorized" }),
  })
);
