import api from "./api.js";

export async function llistaBibliotequesAmbEstoc(llibreId) {
  const resposta = await api.get(
    `/cataleg/llibres/${llibreId}/biblioteques/`,
  );
  return resposta.data;
}

export async function apuntaLlistaEspera(llibreId) {
  const resposta = await api.post(
    `/cataleg/llibres/${llibreId}/llista-espera/`,
  );
  return { data: resposta.data, status: resposta.status };
}

// Llista d'espera de l'usuari (US30-T6). Contracte a docs/api-us5.md.
export async function llistaMevaLlistaEspera() {
  const resposta = await api.get("/cataleg/llista-espera/");
  return resposta.data;
}

export async function surtLlistaEspera(llibreId) {
  await api.delete(`/cataleg/llibres/${llibreId}/llista-espera/`);
}
