import { describe, expect, it } from "vitest";
import { API_BASE } from "../src/lib/api";

describe("api client config", () => {
  it("resolves a valid API base URL", () => {
    expect(API_BASE).toContain("http://");
  });
});
