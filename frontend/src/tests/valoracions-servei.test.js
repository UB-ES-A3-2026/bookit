import { beforeEach, describe, expect, it, vi } from "vitest";
import { obtenirFitxaLlibre, treuValoracio, valoraLlibre } from "../services/valoracions.js";

// Serveis de la fitxa i les valoracions (US32, docs/api-valoracions.md).

const api = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn(), delete: vi.fn() }));

vi.mock("../services/api.js", () => ({ default: api }));

beforeEach(() => {
  vi.resetAllMocks();
});

const errorApi = (status, data) => ({ response: { status, data } });

describe("obtenirFitxaLlibre", () => {
  it("demana la fitxa del llibre i en retorna les dades", async () => {
    const fitxa = { id: 12, titol: "Solitud", la_meva_valoracio: 4, pot_valorar: true };
    api.get.mockResolvedValue({ data: fitxa });

    await expect(obtenirFitxaLlibre(12)).resolves.toEqual(fitxa);
    expect(api.get).toHaveBeenCalledExactlyOnceWith("/cataleg/llibres/12/");
  });

  it("propaga el 404 d'un llibre que no existeix", async () => {
    const error = errorApi(404, { detail: "No Llibre matches the given query." });
    api.get.mockRejectedValue(error);

    await expect(obtenirFitxaLlibre(999)).rejects.toBe(error);
  });
});

describe("valoraLlibre", () => {
  it.each([201, 200])("envia el PUT amb la puntuació i retorna l'estat %i", async (status) => {
    api.put.mockResolvedValue({ status, data: { llibre: 12, puntuacio: 4 } });

    await expect(valoraLlibre(12, 4)).resolves.toEqual({
      status,
      data: { llibre: 12, puntuacio: 4 },
    });
    expect(api.put).toHaveBeenCalledExactlyOnceWith("/cataleg/llibres/12/valoracio/", {
      puntuacio: 4,
    });
  });

  it("només envia la puntuació", async () => {
    api.put.mockResolvedValue({ status: 201, data: {} });

    await valoraLlibre(7, 1);

    expect(Object.keys(api.put.mock.calls[0][1])).toEqual(["puntuacio"]);
  });

  it.each([
    [403, { detail: "Només pots valorar els llibres que has tingut en préstec i ja has tornat." }],
    [400, { puntuacio: ["La puntuació ha de ser un nombre enter de l'1 al 5."] }],
  ])("propaga l'error %i", async (status, data) => {
    const error = errorApi(status, data);
    api.put.mockRejectedValue(error);

    await expect(valoraLlibre(12, 4)).rejects.toBe(error);
  });
});

describe("treuValoracio", () => {
  it("envia el DELETE sense cos i no retorna res", async () => {
    api.delete.mockResolvedValue({ status: 204, data: "" });

    await expect(treuValoracio(12)).resolves.toBeUndefined();
    expect(api.delete).toHaveBeenCalledExactlyOnceWith("/cataleg/llibres/12/valoracio/");
  });

  it("propaga l'error", async () => {
    const error = errorApi(403, { detail: "No té permisos per realitzar aquesta acció." });
    api.delete.mockRejectedValue(error);

    await expect(treuValoracio(12)).rejects.toBe(error);
  });
});
