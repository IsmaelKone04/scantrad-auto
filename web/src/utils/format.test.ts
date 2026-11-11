import { describe, expect, it } from "vitest";
import { formatBytes, formatDate, stepLabel } from "./format";

describe("formatBytes", () => {
  it("gère les valeurs nulles et négatives", () => {
    expect(formatBytes(null)).toBe("—");
    expect(formatBytes(-5)).toBe("—");
  });
  it("affiche les octets bruts sous 1 Ko", () => {
    expect(formatBytes(512)).toBe("512 o");
  });
  it("convertit en Ko / Mo avec virgule française", () => {
    expect(formatBytes(1536)).toBe("1,5 Ko");
    expect(formatBytes(1048576)).toBe("1,0 Mo");
  });
});

describe("formatDate", () => {
  it("gère null et les dates invalides", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate("pas-une-date")).toBe("—");
  });
  it("formate une date ISO", () => {
    expect(formatDate("2026-11-10T14:32:00Z")).toMatch(/\d{2}\/\d{2}\/2026/);
  });
});

describe("stepLabel", () => {
  it("traduit les étapes connues", () => {
    expect(stepLabel("translate")).toBe("Traduction");
  });
  it("retourne la clé inconnue telle quelle", () => {
    expect(stepLabel("mystere")).toBe("mystere");
  });
});
