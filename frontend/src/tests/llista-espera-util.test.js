import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  ERROR_LLISTA_ESPERA,
  MISSATGE_APUNTAT,
  MISSATGE_JA_APUNTAT,
  useLlistaEspera,
} from "../utils/llistaEspera.js";

// Estat dels botons de la llista d'espera de la cistella i la cerca (US30-T5).

const servei = vi.hoisted(() => ({ apuntaLlistaEspera: vi.fn() }));

vi.mock("../services/biblioteques.js", () => servei);

beforeEach(() => {
  vi.resetAllMocks();
});

describe("useLlistaEspera", () => {
  it("abans d'apuntar-se, el botó està actiu i sense missatges", () => {
    const espera = useLlistaEspera();

    expect(espera.textBoto(12)).toBe("Apuntar-me a la llista d'espera");
    expect(espera.desactivat(12)).toBe(false);
    expect(espera.missatges.value).toEqual({});
    expect(espera.errors.value).toEqual({});
  });

  it("amb un 201 queda apuntat amb el missatge de confirmació", async () => {
    servei.apuntaLlistaEspera.mockResolvedValue({ status: 201, data: { llibre: 12 } });
    const espera = useLlistaEspera();

    await espera.apunta(12);

    expect(servei.apuntaLlistaEspera).toHaveBeenCalledExactlyOnceWith(12);
    expect(espera.textBoto(12)).toBe("Apuntat a la llista d'espera");
    expect(espera.desactivat(12)).toBe(true);
    expect(espera.missatges.value[12]).toBe(MISSATGE_APUNTAT);
  });

  it("amb un 200 diu que ja hi era", async () => {
    servei.apuntaLlistaEspera.mockResolvedValue({ status: 200, data: { llibre: 12 } });
    const espera = useLlistaEspera();

    await espera.apunta(12);

    expect(espera.missatges.value[12]).toBe(MISSATGE_JA_APUNTAT);
  });

  it("mentre s'envia diu \"Apuntant...\" i no repeteix la petició", async () => {
    let resol;
    servei.apuntaLlistaEspera.mockReturnValue(new Promise((r) => { resol = r; }));
    const espera = useLlistaEspera();

    const primera = espera.apunta(12);
    expect(espera.textBoto(12)).toBe("Apuntant...");
    expect(espera.desactivat(12)).toBe(true);
    await espera.apunta(12);
    resol({ status: 201 });
    await primera;

    expect(servei.apuntaLlistaEspera).toHaveBeenCalledTimes(1);
  });

  it("un cop apuntat, no torna a cridar l'API", async () => {
    servei.apuntaLlistaEspera.mockResolvedValue({ status: 201 });
    const espera = useLlistaEspera();

    await espera.apunta(12);
    await espera.apunta(12);

    expect(servei.apuntaLlistaEspera).toHaveBeenCalledTimes(1);
  });

  it("amb un error de l'API en mostra el missatge i es pot tornar a provar", async () => {
    servei.apuntaLlistaEspera.mockRejectedValueOnce({
      response: { status: 403, data: { detail: "No té permisos per realitzar aquesta acció." } },
    });
    servei.apuntaLlistaEspera.mockResolvedValueOnce({ status: 201 });
    const espera = useLlistaEspera();

    await espera.apunta(12);
    expect(espera.errors.value[12]).toBe("No té permisos per realitzar aquesta acció.");
    expect(espera.desactivat(12)).toBe(false);
    expect(espera.textBoto(12)).toBe("Apuntar-me a la llista d'espera");

    await espera.apunta(12);
    expect(espera.errors.value[12]).toBe("");
    expect(espera.missatges.value[12]).toBe(MISSATGE_APUNTAT);
  });

  it("si falla la connexió mostra el missatge genèric", async () => {
    servei.apuntaLlistaEspera.mockRejectedValue(new Error("Network Error"));
    const espera = useLlistaEspera();

    await espera.apunta(12);

    expect(espera.errors.value[12]).toBe(ERROR_LLISTA_ESPERA);
  });

  it("cada llibre té el seu estat", async () => {
    servei.apuntaLlistaEspera.mockImplementation(async (id) => {
      if (id === 7) throw new Error("Network Error");
      return { status: 201 };
    });
    const espera = useLlistaEspera();

    await Promise.all([espera.apunta(12), espera.apunta(7)]);

    expect(espera.desactivat(12)).toBe(true);
    expect(espera.desactivat(7)).toBe(false);
    expect(espera.missatges.value).toEqual({ 12: MISSATGE_APUNTAT });
    expect(espera.errors.value).toEqual({ 12: "", 7: ERROR_LLISTA_ESPERA });
  });

  it("dues instàncies no comparteixen l'estat", async () => {
    servei.apuntaLlistaEspera.mockResolvedValue({ status: 201 });
    const cistella = useLlistaEspera();
    const cerca = useLlistaEspera();

    await cistella.apunta(12);

    expect(cerca.desactivat(12)).toBe(false);
  });
});
