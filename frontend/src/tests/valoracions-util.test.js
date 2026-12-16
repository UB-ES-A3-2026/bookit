import { describe, expect, it } from "vitest";
import { textEstrelles, textValoracions } from "../utils/valoracions.js";

// Textos de les valoracions que comparteixen la cerca i la fitxa (US32-T5).

describe("textValoracions", () => {
  it.each([
    [{ mitjana_valoracions: null, nombre_valoracions: 0 }, "Sense valoracions"],
    [{ mitjana_valoracions: 4, nombre_valoracions: 1 }, "4 de 5 · 1 valoració"],
    [{ mitjana_valoracions: 3.5, nombre_valoracions: 2 }, "3,5 de 5 · 2 valoracions"],
    [{ mitjana_valoracions: 3.6667, nombre_valoracions: 3 }, "3,7 de 5 · 3 valoracions"],
    [{ mitjana_valoracions: 5, nombre_valoracions: 12 }, "5 de 5 · 12 valoracions"],
  ])("%o → %s", (llibre, text) => {
    expect(textValoracions(llibre)).toBe(text);
  });

  it("sense dades del llibre diu que no en té", () => {
    expect(textValoracions(null)).toBe("Sense valoracions");
    expect(textValoracions(undefined)).toBe("Sense valoracions");
    expect(textValoracions({})).toBe("Sense valoracions");
  });
});

describe("textEstrelles", () => {
  it.each([
    [1, "1 estrella"],
    [2, "2 estrelles"],
    [5, "5 estrelles"],
  ])("%i → %s", (puntuacio, text) => {
    expect(textEstrelles(puntuacio)).toBe(text);
  });
});
