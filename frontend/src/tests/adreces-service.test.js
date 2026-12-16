import { beforeEach, describe, expect, it, vi } from "vitest";
import api from "../services/api.js";
import {
  adrecaPredeterminada,
  afegeixAdreca,
  editaAdreca,
  llistaAdreces,
  marcaAdrecaPredeterminada,
  suprimeixAdreca,
  textAdreca,
} from "../services/adreces.js";

vi.mock("../services/api.js", () => ({
  default: {
    delete: vi.fn(),
    get: vi.fn(),
    patch: vi.fn(),
    post: vi.fn(),
  },
}));

beforeEach(() => {
  vi.clearAllMocks();
});

describe("servei d'adreces", () => {
  it("llista les adreces pròpies", async () => {
    const resposta = [{ id: 1 }];
    api.get.mockResolvedValue({ data: resposta });

    await expect(llistaAdreces()).resolves.toBe(resposta);
    expect(api.get).toHaveBeenCalledWith("/usuaris/adreces/");
  });

  it("afegeix una adreça", async () => {
    const dades = { municipi: "Barcelona" };
    const resposta = { data: { id: 1, ...dades } };
    api.post.mockResolvedValue(resposta);

    await expect(afegeixAdreca(dades)).resolves.toBe(resposta.data);
    expect(api.post).toHaveBeenCalledWith("/usuaris/adreces/", dades);
  });

  it("actualitza una adreça amb PATCH", async () => {
    const dades = { carrer: "Carrer Nou 5" };
    const resposta = { data: { id: 3, ...dades } };
    api.patch.mockResolvedValue(resposta);

    await expect(editaAdreca(3, dades)).resolves.toBe(resposta.data);
    expect(api.patch).toHaveBeenCalledWith("/usuaris/adreces/3/", dades);
  });

  it("marca una adreça com a predeterminada", async () => {
    const resposta = { data: { id: 5, predeterminada: true } };
    api.post.mockResolvedValue(resposta);

    await expect(marcaAdrecaPredeterminada(5)).resolves.toBe(resposta.data);
    expect(api.post).toHaveBeenCalledWith(
      "/usuaris/adreces/5/predeterminada/",
      {},
    );
  });

  it("suprimeix una adreça", async () => {
    await suprimeixAdreca(4);

    expect(api.delete).toHaveBeenCalledWith("/usuaris/adreces/4/");
  });
});

// Adreça predeterminada per a la comanda i la devolució (US33-T2).
describe("adreça predeterminada", () => {
  const sants = {
    id: 1,
    carrer: "C/ de Sants 20",
    pis: "2n 1a",
    codi_postal: "08014",
    municipi: "Barcelona",
    predeterminada: true,
  };
  const gracia = {
    id: 2,
    carrer: "Pg. de Gràcia 5",
    pis: "3r",
    codi_postal: "08007",
    municipi: "Barcelona",
    predeterminada: false,
  };

  it("escriu una adreça com a text amb carrer, pis, codi postal i municipi", () => {
    expect(textAdreca(gracia)).toBe("Pg. de Gràcia 5, 3r, 08007 Barcelona");
  });

  it("retorna la predeterminada com a text", async () => {
    api.get.mockResolvedValue({ data: [gracia, sants] });

    await expect(adrecaPredeterminada()).resolves.toBe("C/ de Sants 20, 2n 1a, 08014 Barcelona");
    expect(api.get).toHaveBeenCalledWith("/usuaris/adreces/");
  });

  it("retorna text buit si cap adreça és la predeterminada", async () => {
    api.get.mockResolvedValue({ data: [gracia] });

    await expect(adrecaPredeterminada()).resolves.toBe("");
  });

  it("retorna text buit si no hi ha cap adreça desada", async () => {
    api.get.mockResolvedValue({ data: [] });

    await expect(adrecaPredeterminada()).resolves.toBe("");
  });

  it("retorna text buit si falla la consulta", async () => {
    api.get.mockRejectedValue(new Error("Error de xarxa"));

    await expect(adrecaPredeterminada()).resolves.toBe("");
  });
});
