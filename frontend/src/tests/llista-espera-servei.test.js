import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  apuntaLlistaEspera,
  llistaMevaLlistaEspera,
  surtLlistaEspera,
} from "../services/biblioteques.js";

// Serveis de la llista d'espera (US30, docs/api-us5.md).

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), delete: vi.fn() }));

vi.mock("../services/api.js", () => ({ default: api }));

beforeEach(() => {
  vi.resetAllMocks();
});

const errorApi = (status, data) => ({ response: { status, data } });
const SENSE_PERMISOS = { detail: "No té permisos per realitzar aquesta acció." };

describe("apuntaLlistaEspera", () => {
  it("retorna el 200 quan l'usuari ja hi era", async () => {
    const dades = { llibre: 12, data_alta: "2026-12-15T10:00:00Z" };
    api.post.mockResolvedValue({ data: dades, status: 200 });

    await expect(apuntaLlistaEspera(12)).resolves.toEqual({ data: dades, status: 200 });
    expect(api.post).toHaveBeenCalledExactlyOnceWith("/cataleg/llibres/12/llista-espera/");
  });

  it("propaga el 403 d'un compte que no és un usuari", async () => {
    const error = errorApi(403, SENSE_PERMISOS);
    api.post.mockRejectedValue(error);

    await expect(apuntaLlistaEspera(12)).rejects.toBe(error);
  });
});

describe("llistaMevaLlistaEspera", () => {
  it("fa el GET de la meva llista i retorna les entrades tal com són", async () => {
    const entrades = [
      { llibre: { id: 12, titol: "Solitud", autor: "Víctor Català", portada: "" }, data_alta: "2026-12-15T10:00:00Z" },
    ];
    api.get.mockResolvedValue({ data: entrades });

    await expect(llistaMevaLlistaEspera()).resolves.toEqual(entrades);
    expect(api.get).toHaveBeenCalledExactlyOnceWith("/cataleg/llista-espera/");
  });

  it("retorna la llista buida", async () => {
    api.get.mockResolvedValue({ data: [] });

    await expect(llistaMevaLlistaEspera()).resolves.toEqual([]);
  });

  it("propaga l'error", async () => {
    const error = errorApi(401, { detail: "Credencials d'autenticació no disponibles." });
    api.get.mockRejectedValue(error);

    await expect(llistaMevaLlistaEspera()).rejects.toBe(error);
  });
});

describe("surtLlistaEspera", () => {
  it("fa el DELETE del llibre i no retorna res", async () => {
    api.delete.mockResolvedValue({ status: 204, data: "" });

    await expect(surtLlistaEspera(12)).resolves.toBeUndefined();
    expect(api.delete).toHaveBeenCalledExactlyOnceWith("/cataleg/llibres/12/llista-espera/");
  });

  it("propaga el 404 d'un llibre que no existeix", async () => {
    const error = errorApi(404, { detail: "No s'ha trobat." });
    api.delete.mockRejectedValue(error);

    await expect(surtLlistaEspera(999)).rejects.toBe(error);
  });
});
